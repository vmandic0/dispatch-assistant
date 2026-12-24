"""M3: rangiranje kandidata. Jedan red = par (tura, kamion); oznaka: kamion je konacni kamion ture.

Atributi kandidata koriste samo dodelu naruciloca tog dana i KONACNE dodele PRETHODNIH dana.
Ishod tekuce ili buducih tura nikad ne ulazi u atribute (label je jedina kolona izvedena iz ishoda).
"""
from pyspark.ml.functions import vector_to_array
from pyspark.sql import Window
from pyspark.sql import functions as F

from pipelines import modeling as ml

TOUR_COLUMNS = ["shipment_id", "date", "pallets", "weight_kg", "planned_departure_h", "est_duration_h",
                "client_truck", "final_truck", "changed"]


# ---------- parovi i atributi ----------

def candidate_pairs(tours, trucks):
    """Za svaku turu red po kamionu, uz tvrdo pravilo: kandidati sa pallets > pallet_spots se izbacuju.

    Vraca (parovi, izvestaj): ukupno parova, izbaceno i broj tura ciji je konacni kamion izbacen.
    """
    fleet = trucks.select(F.col("truck_id").alias("truck"), "pallet_spots", "capacity_kg")
    everything = tours.select(*TOUR_COLUMNS).crossJoin(F.broadcast(fleet))
    fits = F.coalesce(F.col("pallets") <= F.col("pallet_spots"), F.lit(False))
    pairs = (everything.where(fits)
             .withColumn("label", (F.col("truck") == F.col("final_truck")).cast("double")))
    total, kept = everything.count(), pairs.count()
    report = {"all_pairs": total, "removed": total - kept,
              "removed_final_truck": everything.where(~fits & (F.col("truck") == F.col("final_truck"))).count()}
    return pairs, report


def add_candidate_features(pairs, history, n_trucks):
    """Dodaje atribute kandidata. history su sve ture (deduplicirane), vidi modeling.add_assignment_features."""
    by_tour = Window.partitionBy("shipment_id").orderBy("pallet_spots")
    out = (pairs.withColumn("pallet_slack", F.col("pallet_spots") - F.col("pallets"))
           .withColumn("candidate_weight_ratio", F.col("weight_kg") / F.col("capacity_kg"))
           .withColumn("is_client_truck", (F.col("truck") == F.col("client_truck")).cast("int"))
           .withColumn("candidate_pallet_rank", F.dense_rank().over(by_tour)))   # rang medju izvodljivim

    # dodela naruciloca tog dana
    day = (history.where(F.col("client_truck").isNotNull())
           .groupBy("date", F.col("client_truck").alias("truck"))
           .agg(F.count("*").alias("candidate_client_tours_that_day")))
    out = out.join(day, ["date", "truck"], "left")
    other = (history.select("date", F.col("client_truck").alias("truck"), F.col("shipment_id").alias("other"),
                            F.col("planned_departure_h").alias("s1"),
                            (F.col("planned_departure_h") + F.col("est_duration_h")).alias("e1"))
             .dropna())
    start = F.col("planned_departure_h")
    overlaps = (out.select("shipment_id", "date", "truck", "planned_departure_h", "est_duration_h")
                .join(other, ["date", "truck"])
                .where((F.col("shipment_id") != F.col("other")) & (start < F.col("e1"))
                       & (F.col("s1") < start + F.col("est_duration_h")))
                .select("shipment_id", "truck").distinct()
                .withColumn("candidate_overlaps_client_tour", F.lit(1)))
    out = out.join(overlaps, ["shipment_id", "truck"], "left")

    # konacne dodele prethodnih dana
    previous = ml.previous_tour_end(out.select("truck", "date", "shipment_id", "planned_departure_h"), history)
    previous = (previous.withColumnRenamed("prev_end_city", "candidate_prev_end_city")
                .withColumnRenamed("prev_end_hours", "hours_since_candidate_prev_end"))
    return (out.join(previous, ["shipment_id", "truck"], "left")
            .join(ml._km_before(out, history, "final_truck", "truck", "candidate_km_month_to_date"),
                  ["truck", "date"], "left")
            .join(ml._fleet_km_mean(out, history, n_trucks), "date", "left")
            .withColumn("candidate_km_vs_fleet_mean",
                        F.col("candidate_km_month_to_date") - F.col("fleet_km_mean"))
            .drop("fleet_km_mean")
            .fillna({"candidate_client_tours_that_day": 0, "candidate_overlaps_client_tour": 0}))


def add_pair_weights(train_pairs):
    """class_weight = N / (2 * broj parova klase); pozitivnih parova ima mnogo manje."""
    counts = {r["label"]: r["count"] for r in train_pairs.groupBy("label").count().collect()}
    total = sum(counts.values())
    expr = F.when(F.col("label") == 1.0, total / (2 * counts[1.0])).otherwise(total / (2 * counts[0.0]))
    return train_pairs.withColumn("class_weight", expr)


def score_pairs(model, pairs):
    """Dodaje score = verovatnoca da je kandidat konacni kamion."""
    return (model.transform(pairs).withColumn("score", vector_to_array("probability")[1])
            .select("shipment_id", "truck", "label", "score"))


# ---------- evaluacija po turi ----------

# pravilo -> redosled kandidata: (kolona, rastuce)
RULES = {
    "random": [],                                                          # nasumican izvodljiv kamion
    "fewest_spots": [("pallet_spots", True)],                              # najmanje paletnih mesta
    "least_km": [("candidate_km_month_to_date", True)],                    # najmanje km u mesecu
    "fewest_spots_then_km": [("pallet_spots", True), ("candidate_km_month_to_date", True)],
}


def changed_eval_pairs(pairs):
    """Parovi za evaluaciju: samo izmenjene ture, bez kamiona naruciloca."""
    return pairs.where(F.col("changed") & (F.col("truck") != F.col("client_truck")))


def ranking_metrics(candidates, order, n_tours):
    """top1, top3 i MRR po turi za kandidate rangirane po listi (kolona, rastuce).

    Izjednaceni kandidati dele mesta: metrike su OCEKIVANE vrednosti pri nasumicnom razbijanju
    izjednacenja (pravi kamion je na nekom od mesta b+1..b+t, gde je b broj boljih, a t broj izjednacenih).
    Prazan order znaci da su svi izjednaceni (nasumicno pravilo). Tura bez pravog kamiona medju
    kandidatima doprinosi nulom, jer n_tours broji sve ture.
    """
    tour = Window.partitionBy("shipment_id")
    if order:
        ranked = tour.orderBy(*[F.col(c).asc() if up else F.col(c).desc() for c, up in order])
        better = F.rank().over(ranked) - 1
        ties = F.count("*").over(Window.partitionBy("shipment_id", *[c for c, _ in order]))
    else:
        better, ties = F.lit(0), F.count("*").over(tour)
    truth = (candidates.withColumn("b", better).withColumn("t", ties).where("label = 1.0"))
    share = lambda k: F.least(F.lit(1.0), F.greatest(F.lit(0.0), (F.lit(k) - F.col("b")) / F.col("t")))
    reciprocal = F.aggregate(F.sequence(F.col("b") + 1, F.col("b") + F.col("t")), F.lit(0.0),
                             lambda acc, place: acc + 1.0 / place) / F.col("t")
    row = truth.agg(F.sum(share(1)).alias("top1"), F.sum(share(3)).alias("top3"),
                    F.sum(reciprocal).alias("mrr")).first()
    return {name: float(row[name] or 0.0) / n_tours if n_tours else 0.0 for name in ("top1", "top3", "mrr")}
