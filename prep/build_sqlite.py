"""
Pravi SQLite bazu za agenta od ociscenih tura i izlaza pipeline-ova i modela.

U bazu ulaze SAMO agregati i sifarnik kamiona: nema pojedinacnih tura, vozaca ni mesta stanovanja.

Pokretanje (posle phase1/02_analytics_pipelines.py i phase1/04_models.py za isti --tag):
  python prep/build_sqlite.py
  python prep/build_sqlite.py --input data/synthetic/tours_dirty.csv --tag synthetic_dirty
"""
import argparse
import csv
import importlib.util
import os
import sqlite3
import sys

from pyspark.sql import functions as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pipelines.cleaning import clean_tours, deduplicate
from pipelines.io import load_tours, load_trucks
from pipelines.spark_session import get_spark

SYNTHETIC_NOTE = "SINTETICKI PODACI: ne odnose se na stvarne ture."

# tabela -> (komentar o izvoru, [(kolona, tip)]); redosled kolona je redosled u redovima
TABLES = {
    "tours_daily": ("Izvor: ociscene ture, po danu.",
                    [("date", "TEXT PRIMARY KEY"), ("n_tours", "INTEGER"), ("n_changed", "INTEGER"),
                     ("change_rate", "REAL")]),
    "change_by_period": ("Izvor: CSV izlazi pipeline-a change_rate_by_period (phase1/02).",
                         [("period_type", "TEXT"), ("period", "INTEGER"), ("n_tours", "INTEGER"),
                          ("change_rate", "REAL")]),
    "truck_swaps": ("Izvor: ociscene ture sa changed = True.",
                    [("client_truck", "TEXT"), ("final_truck", "TEXT"), ("n_swaps", "INTEGER")]),
    "route_stability": ("Izvor: CSV izlaz pipeline-a route_truck_stability (phase1/02).",
                        [("dest_city", "TEXT PRIMARY KEY"), ("n_tours", "INTEGER"), ("top_truck", "TEXT"),
                         ("top_truck_share", "REAL")]),
    "truck_load": (("Izvor: ociscene ture; broj, km i tezina po konacnom kamionu, preopterecenje paletama po "
                   "dodeli naruciloca."),
                   [("truck_id", "TEXT"), ("month", "TEXT"), ("n_tours", "INTEGER"), ("total_km", "REAL"),
                    ("avg_weight_kg", "REAL"), ("client_pallet_overflow_share", "REAL")]),
    "truck_km_month": ("Izvor: ociscene ture, km po konacnom kamionu; prosek se racuna preko svih kamiona.",
                       [("truck_id", "TEXT"), ("month", "TEXT"), ("total_km", "REAL"), ("fleet_mean_km", "REAL"),
                        ("km_vs_fleet_mean", "REAL")]),
    "trucks": ("Izvor: trucks.csv (bez vozaca).",
               [("truck_id", "TEXT PRIMARY KEY"), ("truck_type", "TEXT"), ("pallet_spots", "INTEGER"),
                ("capacity_kg", "REAL")]),
    "model_metrics": ("Izvor: <tag>_model_metrics.csv (phase1/04), ukljucujuci M3 i pravila-baseline-ove.",
                      [("model", "TEXT"), ("task", "TEXT"), ("metric", "TEXT"), ("value", "REAL"),
                       ("split", "TEXT")]),
    "statistical_tests": ("Izvor: funkcije iz phase1/03_statistical_tests.py nad istim turama.",
                          [("test", "TEXT"), ("hypothesis", "TEXT"), ("statistic", "TEXT"), ("p_value", "REAL"),
                           ("effect_size", "TEXT"), ("interpretation", "TEXT")]),
}


def read_csv(path, hint):
    if not os.path.isfile(path):
        raise FileNotFoundError(f"nedostaje {path}; prvo pokreni {hint}")
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def collect(df):
    return [tuple(r) for r in df.collect()]


def change_by_period_rows(outputs, tag, n_clean):
    rows = []
    for period in ("month", "day_of_week"):
        path = os.path.join(outputs, f"{tag}_pipeline_change_rate_{period}.csv")
        data = read_csv(path, "phase1/02_analytics_pipelines.py")
        # zastita od zastarelog CSV-a: zbir tura mora odgovarati ulazu
        if sum(int(r["n_tours"]) for r in data) != n_clean:
            raise ValueError(f"{path} ne odgovara ulaznim turama; ponovo pokreni phase1/02_analytics_pipelines.py")
        rows += [(period, int(r[period]), int(r["n_tours"]), float(r["change_rate"])) for r in data]
    return rows


def route_rows(outputs, tag):
    data = read_csv(os.path.join(outputs, f"{tag}_pipeline_route_truck_stability.csv"),
                    "phase1/02_analytics_pipelines.py")
    return [(r["dest_city"], int(r["n_tours"]), r["final_top_truck"], float(r["final_share"])) for r in data]


def tour_aggregates(clean, trucks):
    """Agregati iz ociscenih tura: tours_daily, truck_swaps, truck_load i truck_km_month."""
    changed = F.col("changed").cast("int")
    daily = (clean.groupBy(F.col("date").cast("string").alias("date"))
             .agg(F.count("*"), F.sum(changed), F.round(F.avg(changed), 4))
             .orderBy("date"))
    swaps = (clean.where("changed").groupBy("client_truck", "final_truck").count()
             .orderBy(F.desc("count"), "client_truck", "final_truck"))

    with_month = clean.withColumn("month", F.date_format("date", "yyyy-MM"))
    # svi kamioni za svaki mesec, i kad kamion nije imao nijednu turu
    grid = with_month.select("month").distinct().crossJoin(trucks.select("truck_id"))
    driven = (with_month.groupBy(F.col("final_truck").alias("truck_id"), "month")
              .agg(F.count("*").alias("n_tours"), F.sum("distance_km").cast("double").alias("total_km"),
                   F.round(F.avg("weight_kg"), 1).alias("avg_weight_kg")))
    overflow = (with_month.join(F.broadcast(trucks.select(F.col("truck_id").alias("client_truck"), "pallet_spots")),
                                "client_truck")
                .groupBy(F.col("client_truck").alias("truck_id"), "month")
                .agg(F.round(F.avg((F.col("pallets") > F.col("pallet_spots")).cast("int")), 4)
                     .alias("client_pallet_overflow_share")))
    load = (grid.join(driven, ["truck_id", "month"], "left").join(overflow, ["truck_id", "month"], "left")
            .fillna({"n_tours": 0, "total_km": 0.0})
            .select("truck_id", "month", "n_tours", "total_km", "avg_weight_kg", "client_pallet_overflow_share")
            .orderBy("month", "truck_id").cache())

    n_trucks = trucks.count()
    fleet = load.groupBy("month").agg((F.sum("total_km") / n_trucks).alias("fleet_mean_km"))
    km = (load.join(fleet, "month")
          .select("truck_id", "month", "total_km", F.round("fleet_mean_km", 1),
                  F.round(F.col("total_km") - F.col("fleet_mean_km"), 1))
          .orderBy("month", "truck_id"))
    result = {"tours_daily": collect(daily), "truck_swaps": collect(swaps),
              "truck_load": collect(load), "truck_km_month": collect(km)}
    load.unpersist()
    return result


def statistical_rows(clean, dedup, trucks):
    """Redovi iz istih funkcija koje pisu statisticki izvestaj."""
    spec = importlib.util.spec_from_file_location(
        "statistical_tests_script", os.path.join(ROOT, "phase1", "03_statistical_tests.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return [(test, hypothesis, statistic, float(p), effect, verdict)
            for test, hypothesis, statistic, p, effect, verdict in module.run_tests(clean, dedup, trucks)]


def write_database(db_path, rows, synthetic):
    """Pise sve tabele u novu bazu; stara se zamenjuje tek kad je nova cela napisana."""
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    tmp = db_path + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    connection = sqlite3.connect(tmp)
    try:
        for table, (source, columns) in TABLES.items():
            comment = f"{source} {SYNTHETIC_NOTE}" if synthetic else source
            body = ",\n  ".join(f"{name} {kind}" for name, kind in columns)
            # komentar unutar CREATE TABLE ostaje sacuvan u sqlite_master
            connection.execute(f"CREATE TABLE {table} (\n  -- {comment}\n  {body}\n)")
            marks = ", ".join("?" * len(columns))
            connection.executemany(f"INSERT INTO {table} VALUES ({marks})", rows[table])
        connection.commit()
    finally:
        connection.close()
    os.replace(tmp, db_path)


def build(spark, input_path, trucks_path, outputs, tag, db_path):
    raw = load_tours(spark, input_path)
    clean, _ = clean_tours(raw)
    clean, dedup = clean.cache(), deduplicate(raw).cache()
    trucks = load_trucks(spark, trucks_path)
    synthetic = tag.startswith("synthetic") or (
        "synthetic" in clean.columns and not clean.where(F.col("synthetic")).isEmpty())

    rows = tour_aggregates(clean, trucks)
    rows["change_by_period"] = change_by_period_rows(outputs, tag, clean.count())
    rows["route_stability"] = route_rows(outputs, tag)
    rows["trucks"] = collect(trucks.select("truck_id", "truck_type", "pallet_spots", "capacity_kg")
                             .orderBy("truck_id"))
    metrics = read_csv(os.path.join(outputs, f"{tag}_model_metrics.csv"), "phase1/04_models.py")
    rows["model_metrics"] = [(r["model"], r["task"], r["metric"], float(r["value"]), r["split"]) for r in metrics]
    rows["statistical_tests"] = statistical_rows(clean, dedup, trucks)

    write_database(db_path, rows, synthetic)
    clean.unpersist()
    dedup.unpersist()
    return {table: len(rows[table]) for table in TABLES}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=os.path.join(ROOT, "data", "synthetic", "tours.csv"))
    ap.add_argument("--trucks", help="sifarnik kamiona (podrazumevano trucks.csv pored ulaza)")
    ap.add_argument("--tag", default="synthetic", help="oznaka skupa u nazivima izlaza (default synthetic)")
    ap.add_argument("--outputs", default=os.path.join(ROOT, "phase1", "output"))
    ap.add_argument("--db", help="putanja baze (podrazumevano data/prep/<tag>.sqlite)")
    args = ap.parse_args()
    trucks_path = args.trucks or os.path.join(os.path.dirname(os.path.abspath(args.input)), "trucks.csv")
    for path in (args.input, trucks_path):
        if not os.path.isfile(path):
            ap.error(f"fajl ne postoji: {path}")
    db_path = args.db or os.path.join(ROOT, "data", "prep", f"{args.tag}.sqlite")

    spark = get_spark()
    counts = build(spark, args.input, trucks_path, args.outputs, args.tag, db_path)
    spark.stop()
    print(f"Baza: {db_path}")
    for table, n in counts.items():
        print(f"  {table}: {n} redova")


if __name__ == "__main__":
    main()
