"""
Kvalitet podataka i eksplorativna analiza tura (Spark DataFrame API).

Racun radi Spark; u pandas se pretvaraju samo male agregirane tabele za crtanje.
Provere i grafikoni za kolone koje ne postoje u ulazu se preskacu.

Napomena: ovaj i svi sledeci pipeline-ovi citaju ture preko pipelines.io.load_tours,
gde su definisani tipovi kolona.

Pokretanje:
  python phase1/01_quality_eda.py
  python phase1/01_quality_eda.py --input data/synthetic/tours_dirty.csv \\
      --ground-truth data/synthetic/injected_errors.json --tag synthetic_dirty
"""
import argparse
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pipelines.io import load_tours  # noqa: E402
from pipelines.spark_session import get_spark  # noqa: E402

IMAGES = os.path.join(ROOT, "images")
NUMERIC_TYPES = ("tinyint", "smallint", "int", "bigint", "float", "double", "decimal")
ID_COLUMNS = {"shipment_id"}  # identifikatori nisu merljive velicine
DAYS = ["Pon", "Uto", "Sre", "Čet", "Pet", "Sub", "Ned"]


# ---------- pomocne funkcije ----------

def has(df, *cols):
    return all(c in df.columns for c in cols)


def numeric_columns(df):
    return [c for c, t in df.dtypes if t.startswith(NUMERIC_TYPES) and c not in ID_COLUMNS]


def is_missing(column, dtype):
    """Uslov za nedostajucu vrednost: null, NaN ili prazan string."""
    cond = F.col(column).isNull()
    if dtype in ("float", "double"):
        cond = cond | F.isnan(column)
    if dtype == "string":
        cond = cond | (F.trim(F.col(column)) == "")
    return cond


def count_where(cond):
    return F.sum(F.when(cond, 1).otherwise(0))


def share(part, whole):
    return f"{part / whole:.2%}" if whole else "-"


def fmt(value):
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def md_table(header, rows):
    if not rows:
        return "_Nema podataka._\n"
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def pandas_table(pdf):
    return md_table(list(pdf.columns), pdf.astype(object).values.tolist())


# ---------- b) kvalitet ----------

def missing_values(df, n):
    types = dict(df.dtypes)
    row = df.agg(*[count_where(is_missing(c, types[c])).alias(c) for c in df.columns]).first()
    return [(c, row[c], share(row[c], n)) for c in df.columns]


def duplicates(df, n):
    result = {"rows": n - df.distinct().count(), "ids": None, "id_excess": None}
    if has(df, "shipment_id"):
        row = (df.where(F.col("shipment_id").isNotNull())
               .groupBy("shipment_id").count().where("count > 1")
               .agg(F.count("*").alias("ids"), F.sum(F.col("count") - 1).alias("excess"))
               .first())
        result.update(ids=row["ids"], id_excess=row["excess"] or 0)
    return result


def iqr_outliers(df, n):
    """Za svaku numericku kolonu: granice po IQR metodi i broj vrednosti van njih."""
    result = {}
    for c in numeric_columns(df):
        valid = df.where(F.col(c).isNotNull() & ~F.isnan(c))
        quartiles = valid.approxQuantile(c, [0.25, 0.75], 0.001)
        if not quartiles:
            continue
        q1, q3 = quartiles
        low, high = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        row = valid.agg(count_where((F.col(c) < low) | (F.col(c) > high)).alias("out"),
                        F.min(c).alias("min"), F.max(c).alias("max"), F.mean(c).alias("mean")).first()
        result[c] = {"low": low, "high": high, **row.asDict()}
    return result


def domain_rules(df):
    """Pravila domena: (opis, uslov koji oznacava neispravan red)."""
    rules = [(f"{c} <= 0", F.col(c) <= 0)
             for c in ("distance_km", "weight_kg", "pallets", "est_duration_h") if has(df, c)]
    if has(df, "planned_departure_h"):
        col = F.col("planned_departure_h")
        rules.append(("planned_departure_h van [0, 24)", (col < 0) | (col >= 24)))
    if has(df, "weight_kg", "pallets"):
        per_pallet = F.when(F.col("pallets") > 0, F.col("weight_kg") / F.col("pallets"))
        rules.append(("težina po paleti van [100, 1500] kg", (per_pallet < 100) | (per_pallet > 1500)))
    return rules


def domain_checks(df, n):
    rules = domain_rules(df)
    if not rules:
        return []
    row = df.agg(*[count_where(cond).alias(f"r{i}") for i, (_, cond) in enumerate(rules)]).first()
    return [(name, row[f"r{i}"], share(row[f"r{i}"], n)) for i, (name, _) in enumerate(rules)]


def constant_columns(df):
    row = df.agg(*[F.countDistinct(c).alias(c) for c in df.columns]).first()
    return [c for c in df.columns if row[c] == 1]


def class_balance(df, n):
    if not has(df, "changed"):
        return []
    rows = df.groupBy("changed").count().orderBy("changed").collect()
    return [(str(r["changed"]), r["count"], share(r["count"], n)) for r in rows]


# ---------- c) eksplorativna analiza ----------

def change_share():
    return F.round(F.avg(F.col("changed").cast("int")), 4).alias("udeo_izmena")


def aggregates(df, keys):
    """Broj tura po grupi i, ako postoji 'changed', udeo izmena."""
    exprs = [F.count("*").alias("broj_tura")]
    if has(df, "changed"):
        exprs.append(change_share())
    return df.groupBy(*keys).agg(*exprs)


def eda_tables(df, constants):
    tables = {}
    if has(df, "date"):
        tables["per_day"] = (df.where(F.col("date").isNotNull())
                             .groupBy("date").count().orderBy("date").toPandas())
    for name, key in (("by_weekday", "day_of_week"), ("by_month", "month")):
        if has(df, key):
            tables[name] = aggregates(df, [key]).orderBy(key).toPandas()
    if has(df, "dest_city"):
        known = df.where(~is_missing("dest_city", dict(df.dtypes)["dest_city"]))
        tables["top_cities"] = (aggregates(known, ["dest_city"])
                                .orderBy(F.desc("broj_tura"), "dest_city").limit(12).toPandas())
    if has(df, "final_truck"):
        flows = df.groupBy(F.col("final_truck").alias("kamion")).agg(F.count("*").alias("broj_tura"))
        if has(df, "client_truck"):
            swapped = df.where(F.col("client_truck") != F.col("final_truck"))
            out = swapped.groupBy(F.col("client_truck").alias("kamion")).agg(F.count("*").alias("zamenjen"))
            into = swapped.groupBy(F.col("final_truck").alias("kamion")).agg(F.count("*").alias("usao_kao_zamena"))
            flows = flows.join(out, "kamion", "full").join(into, "kamion", "full").fillna(0)
        tables["trucks"] = flows.orderBy("kamion").toPandas()

    cols = [c for c in numeric_columns(df) if c not in constants]
    if len(cols) > 1:
        # F.corr preskace parove u kojima jedna vrednost nedostaje
        row = df.agg(*[F.corr(a, b).alias(f"{a}|{b}")
                       for i, a in enumerate(cols) for b in cols[i + 1:]]).first().asDict()
        matrix = [[1.0 if a == b else row.get(f"{a}|{b}", row.get(f"{b}|{a}")) for b in cols] for a in cols]
        tables["corr"] = (cols, [[float("nan") if v is None else v for v in r] for r in matrix])
    return tables


def weight_histograms(df, outliers, bins=25):
    """Histogrami tezine izmenjenih i neizmenjenih tura sa istim granicama (rdd.histogram).

    Vrednosti <= 0 i van IQR granica se izostavljaju, da ekstremi ne sabiju grafik.
    """
    if not has(df, "weight_kg", "changed") or "weight_kg" not in outliers:
        return None
    info = outliers["weight_kg"]
    valid = df.where((F.col("weight_kg") > 0) & F.col("weight_kg").between(info["low"], info["high"]))
    low, high = valid.agg(F.min("weight_kg"), F.max("weight_kg")).first()
    if low is None or low == high:
        return None
    edges = [low + (high - low) * i / bins for i in range(bins)] + [high]
    result = {"edges": edges}
    for flag in (False, True):
        rdd = valid.where(F.col("changed") == F.lit(flag)).select("weight_kg").rdd.map(lambda r: float(r[0]))
        counts = rdd.histogram(edges)[1]
        total = sum(counts)
        result[flag] = [c / total if total else 0 for c in counts]
    return result


# ---------- d) grafikoni ----------

def save(fig, tag, name, images):
    file_name = f"eda_{tag}_{name}.png"
    fig.tight_layout()
    fig.savefig(os.path.join(IMAGES, file_name), dpi=120, bbox_inches="tight")
    plt.close(fig)
    images.append(file_name)


def plot_all(tables, hist, tag):
    images = []
    os.makedirs(IMAGES, exist_ok=True)

    if len(tables.get("per_day", [])):
        counts = tables["per_day"]["count"]
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ax.hist(counts, bins=range(int(counts.min()), int(counts.max()) + 2), align="left", rwidth=0.9)
        ax.set(title="Raspodela broja tura po danu", xlabel="Broj tura u danu", ylabel="Broj dana")
        save(fig, tag, "ture_po_danu", images)

    panels = [(name, key, title) for name, key, title in
              (("by_weekday", "day_of_week", "Dan u nedelji"), ("by_month", "month", "Mesec"))
              if name in tables and "udeo_izmena" in tables[name]]
    if panels:
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True, squeeze=False)
        for ax, (name, key, title) in zip(axes[0], panels):
            data = tables[name].dropna(subset=[key])
            labels = [DAYS[int(v)] if key == "day_of_week" else str(int(v)) for v in data[key]]
            ax.bar(labels, data["udeo_izmena"] * 100)
            ax.set(title=f"Udeo izmena: {title.lower()}", xlabel=title)
        axes[0][0].set_ylabel("Izmenjene ture (%)")
        for ax in axes[0][len(panels):]:
            ax.axis("off")
        save(fig, tag, "izmene_dan_mesec", images)

    if len(tables.get("top_cities", [])):
        data = tables["top_cities"]
        fig, ax = plt.subplots(figsize=(9, 5.5))
        bars = ax.barh(data["dest_city"], data["broj_tura"])
        ax.invert_yaxis()
        if "udeo_izmena" in data:
            ax.bar_label(bars, labels=[f"izmene {v:.0%}" for v in data["udeo_izmena"]], padding=3, fontsize=8)
            ax.margins(x=0.15)
        ax.set(title="Najčešća odredišta", xlabel="Broj tura")
        save(fig, tag, "top_odredista", images)

    if len(tables.get("trucks", [])):
        data = tables["trucks"].dropna(subset=["kamion"])
        series = [(c, label) for c, label in (("broj_tura", "Konačno dodeljene ture"),
                                              ("zamenjen", "Zamenjen drugim"),
                                              ("usao_kao_zamena", "Ušao kao zamena")) if c in data]
        fig, ax = plt.subplots(figsize=(11, 5))
        width = 0.8 / len(series)
        for i, (column, label) in enumerate(series):
            ax.bar([x + i * width for x in range(len(data))], data[column], width, label=label)
        ax.set_xticks([x + width * (len(series) - 1) / 2 for x in range(len(data))], data["kamion"])
        ax.set(title="Ture i tokovi izmena po kamionu", xlabel="Kamion", ylabel="Broj tura")
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=len(series), frameon=False)
        save(fig, tag, "kamioni_tokovi", images)

    if hist:
        edges = hist["edges"]
        widths = [b - a for a, b in zip(edges, edges[1:])]
        fig, ax = plt.subplots(figsize=(9, 4.8))
        for flag, label in ((False, "Neizmenjene"), (True, "Izmenjene")):
            ax.bar(edges[:-1], hist[flag], widths, align="edge", alpha=0.55, label=label)
        ax.set(title="Težina tura prema izmeni (bez ekstremnih vrednosti)",
               xlabel="Težina (kg)", ylabel="Udeo tura u grupi")
        ax.legend()
        save(fig, tag, "tezina_izmene", images)

    if "corr" in tables:
        cols, matrix = tables["corr"]
        fig, ax = plt.subplots(figsize=(9, 8))
        im = ax.imshow(matrix, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right")
        ax.set_yticks(range(len(cols)), cols)
        for i, row in enumerate(matrix):
            for j, v in enumerate(row):
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7,
                        color="white" if abs(v) > 0.6 else "black")
        fig.colorbar(im, ax=ax, shrink=0.8, label="Pirsonova korelacija")
        ax.set_title("Korelacije numeričkih kolona")
        save(fig, tag, "korelacije", images)
    return images


# ---------- poredjenje sa ubacenim greskama ----------

def compare_with_truth(df, truth, outliers, dups):
    """Redovi tabele: greska, ubaceno, pronadjeno, otkriveno od ubacenih, poklapanje."""
    types = dict(df.dtypes)

    def missing(c):
        return is_missing(c, types[c]) if has(df, c) else None

    def condition(column, build):
        return build(F.col(column)) if has(df, column) else None

    conditions = {
        "missing_weight_kg": missing("weight_kg"),
        "missing_dest_city": missing("dest_city"),
        "extreme_weight_kg": (F.col("weight_kg") > outliers["weight_kg"]["high"]
                              if "weight_kg" in outliers else None),
        "negative_distance_km": condition("distance_km", lambda c: c <= 0),
        "departure_over_24h": condition("planned_departure_h", lambda c: (c < 0) | (c >= 24)),
    }
    rows = []
    for name, info in truth["errors"].items():
        injected, ids = info["count"], set(info["shipment_ids"])
        found, hit = None, None
        if name == "duplicate_rows":
            found = dups["rows"]
            if has(df, "shipment_id"):
                repeated = df.groupBy(df.columns).count().where("count > 1").select("shipment_id")
                hit = len(ids & {r[0] for r in repeated.collect()})
        elif conditions.get(name) is not None:
            bad = df.where(conditions[name])
            found = bad.count()
            if has(df, "shipment_id"):
                hit = len(ids & {r[0] for r in bad.select("shipment_id").collect()})

        if found is None:
            status = "nije provereno"
        elif found == injected and hit in (None, injected):
            status = "DA"
        elif hit == injected:
            status = f"DA, uz {found - injected} dodatnih"
        else:
            status = "NE"
        rows.append((name, injected, found, hit, status))
    return rows


# ---------- e) izvestaj ----------

def limitations(n, missing, balance, constants, dups, synthetic):
    notes = [f"`{c}`: nedostaje {p} vrednosti; analize koje koriste ovu kolonu rade sa manje redova."
             for c, count, p in missing if count]
    if balance:
        smallest = min(count for _, count, _ in balance) / n
        if len(balance) < 2:
            notes.append("`changed` ima samo jednu klasu; klasifikacija nije moguća.")
        elif smallest < 0.35:
            notes.append(f"Klase u `changed` su neuravnotežene (manja klasa: {smallest:.1%}); "
                         "sama tačnost (accuracy) nije dovoljna metrika.")
    if constants:
        notes.append("Konstantne kolone ne nose informaciju: " + ", ".join(f"`{c}`" for c in constants) + ".")
    if dups["rows"]:
        notes.append(f"Skup sadrži {dups['rows']} duplih redova koji ulaze u sve zbirove.")
    notes.append("EDA je rađena nad neočišćenim podacima, pa ekstremne i neispravne vrednosti utiču na "
                 "korelacije (izuzetak je histogram težine, gde su ekstremi izostavljeni).")
    notes.append("Korelacije i razlike u udelima ne znače uzročnost.")
    if synthetic:
        notes.append("Skup je sintetički: obrasci potiču iz pravila generatora, a ne iz stvarnog rada.")
    return "\n".join(f"- {note}" for note in notes) + "\n"


def build_report(info):
    out = [f"# Kvalitet podataka i EDA: {info['tag']}\n"]
    if info["synthetic"]:
        out.append("> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**\n")
    out += [f"Izvor: `{info['source']}`  ", f"Broj redova: {info['rows']}  ",
            f"Broj kolona: {len(info['dtypes'])}\n",
            "## Šema\n", md_table(["kolona", "tip"], info["dtypes"]),
            "## Kvalitet podataka\n",
            "### Nedostajuće vrednosti (null, NaN, prazan string)\n",
            md_table(["kolona", "broj", "udeo"], info["missing"]),
            "### Duplikati\n"]
    dups = info["dups"]
    rows = [("duplirani celi redovi (višak)", dups["rows"])]
    if dups["ids"] is not None:
        rows += [("shipment_id koji se ponavlja", dups["ids"]),
                 ("redovi viška po shipment_id", dups["id_excess"])]
    out += [md_table(["provera", "broj"], rows),
            "### Ekstremne vrednosti (IQR, granice Q1-1.5·IQR i Q3+1.5·IQR)\n",
            md_table(["kolona", "donja", "gornja", "van granica", "udeo", "min", "max", "mean"],
                     [(c, o["low"], o["high"], o["out"], share(o["out"], info["rows"]),
                       o["min"], o["max"], o["mean"]) for c, o in info["outliers"].items()]),
            "### Provere domena\n",
            md_table(["pravilo (neispravno)", "broj", "udeo"], info["domain"]),
            "### Konstantne kolone\n",
            (", ".join(f"`{c}`" for c in info["constants"]) or "Nema.") + "\n",
            "### Uravnoteženost klase `changed`\n",
            md_table(["changed", "broj", "udeo"], info["balance"]),
            "## Glavni nalazi eksplorativne analize\n"]

    tables = info["tables"]
    if len(tables.get("per_day", [])):
        counts = tables["per_day"]["count"]
        out.append(f"Dana sa turama: {len(counts)}. Tura po danu: prosek {counts.mean():.1f}, "
                   f"najmanje {counts.min()}, najviše {counts.max()}.\n")
    for key, title in (("by_weekday", "Po danu u nedelji (0 = ponedeljak)"), ("by_month", "Po mesecu"),
                       ("top_cities", "Top 12 odredišta"), ("trucks", "Po kamionu")):
        if key in tables:
            out += [f"### {title}\n", pandas_table(tables[key])]
    if "corr" in tables:
        cols, matrix = tables["corr"]
        pairs = [(a, b, matrix[i][j]) for i, a in enumerate(cols)
                 for j, b in enumerate(cols) if j > i and matrix[i][j] == matrix[i][j]]
        out += ["### Najjače korelacije\n",
                md_table(["kolona 1", "kolona 2", "r"], sorted(pairs, key=lambda p: -abs(p[2]))[:10])]

    if info["images"]:
        out.append("## Grafikoni\n")
        out += [f"![{name}]({os.path.relpath(os.path.join(IMAGES, name), info['out_dir'])})\n"
                for name in info["images"]]
    out += ["## Ograničenja i oprez pri tumačenju\n",
            limitations(info["rows"], info["missing"], info["balance"], info["constants"],
                        dups, info["synthetic"])]
    if info["truth"] is not None:
        out += ["## Ubačeno vs. pronađeno\n",
                md_table(["greška", "ubačeno", "pronađeno", "otkriveno od ubačenih", "poklapanje"],
                         info["truth"])]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=os.path.join(ROOT, "data", "synthetic", "tours.csv"))
    ap.add_argument("--tag", help="oznaka skupa u nazivima izlaza (podrazumevano ime fajla)")
    ap.add_argument("--ground-truth", help="putanja do injected_errors.json")
    ap.add_argument("--out", default=os.path.join(ROOT, "phase1", "output"))
    args = ap.parse_args()
    if not os.path.isfile(args.input):
        ap.error(f"ulazni fajl ne postoji: {args.input}")
    tag = args.tag or os.path.splitext(os.path.basename(args.input))[0]

    spark = get_spark()
    df = load_tours(spark, args.input).cache()

    # a) osnovno
    n = df.count()
    if n == 0:
        sys.exit("Ulazni skup je prazan.")
    print(f"Redova: {n}, kolona: {len(df.columns)}")
    df.printSchema()

    # b) kvalitet
    missing = missing_values(df, n)
    dups = duplicates(df, n)
    outliers = iqr_outliers(df, n)
    constants = constant_columns(df)

    # c) i d) analiza i grafikoni
    tables = eda_tables(df, constants)
    images = plot_all(tables, weight_histograms(df, outliers), tag)

    truth_rows = None
    if args.ground_truth:
        with open(args.ground_truth, encoding="utf-8") as f:
            truth_rows = compare_with_truth(df, json.load(f), outliers, dups)

    # e) izvestaj
    source = os.path.abspath(args.input)
    if source.startswith(ROOT + os.sep):
        source = os.path.relpath(source, ROOT)
    else:
        source = os.path.basename(source)  # putanje van projekta mogu da otkriju licne podatke
    os.makedirs(args.out, exist_ok=True)
    report_path = os.path.join(args.out, f"{tag}_quality_eda_report.md")
    report = build_report({
        "tag": tag, "source": source, "rows": n, "dtypes": df.dtypes, "out_dir": os.path.abspath(args.out),
        "synthetic": has(df, "synthetic") and not df.where(F.col("synthetic").cast("string") == "true").isEmpty(),
        "missing": missing, "dups": dups, "outliers": outliers, "domain": domain_checks(df, n),
        "constants": constants, "balance": class_balance(df, n), "tables": tables,
        "images": images, "truth": truth_rows,
    })
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"Izveštaj: {report_path}")
    if truth_rows is not None:
        print(md_table(["greška", "ubačeno", "pronađeno", "otkriveno od ubačenih", "poklapanje"], truth_rows))
    spark.stop()


if __name__ == "__main__":
    main()
