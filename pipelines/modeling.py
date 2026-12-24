"""SparkML pipeline-ovi za modele M1 (changed), M2 (final_truck) i M2b (final_truck za izmenjene ture).

Prediktori su samo ono sto je poznato kad naruciloc posalje turu: sama tura, dodela narucioca i
KONACNE dodele PRETHODNIH dana. Ishodi tekuce ture (final_truck, final_driver, changed) i is_double
se ne koriste kao prediktori.

Dva skupa atributa: v1 (osnovni) i v2 (v1 + atributi iz pravila dodele: paletna mesta, opterecenje
kamiona naruciocu, kraj prethodne ture, kilometraza od pocetka meseca).
"""
import re

from pyspark.ml import Pipeline
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import (Imputer, OneHotEncoder, SQLTransformer, StringIndexer,
                                VectorAssembler)
from pyspark.ml.functions import vector_to_array
from pyspark.sql import Window
from pyspark.sql import functions as F

NUMERIC_FEATURES = ["distance_km", "n_stops", "weight_kg", "pallets", "planned_departure_h",
                    "est_duration_h", "day_of_week", "month", "day_tours"]
CATEGORICAL_FEATURES = ["dest_city", "client_truck", "client_driver"]
FEATURE_COLUMNS = CATEGORICAL_FEATURES + NUMERIC_FEATURES   # skup v1

# Dodatni atributi skupa v2 (add_assignment_features)
ASSIGNMENT_NUMERIC = ["pallet_ratio", "pallet_overflow", "weight_ratio", "client_truck_tours_that_day",
                      "overlaps_other_client_tour", "prev_end_hours", "truck_km_month_to_date",
                      "truck_km_vs_fleet_mean", "driver_km_month_to_date"]
ASSIGNMENT_CATEGORICAL = ["prev_end_city"]
ASSIGNMENT_FEATURES = ASSIGNMENT_NUMERIC + ASSIGNMENT_CATEGORICAL

# skup atributa -> (kategorijski, numericki)
FEATURE_SETS = {
    "v1": (CATEGORICAL_FEATURES, NUMERIC_FEATURES),
    "v2": (CATEGORICAL_FEATURES + ASSIGNMENT_CATEGORICAL, NUMERIC_FEATURES + ASSIGNMENT_NUMERIC),
}
# Atributi kandidata za M3 (rangiranje parova tura x kamion; vidi pipelines/ranking.py)
CANDIDATE_NUMERIC = ["pallet_slack", "candidate_weight_ratio", "is_client_truck", "candidate_client_tours_that_day",
                     "candidate_overlaps_client_tour", "candidate_km_month_to_date", "candidate_km_vs_fleet_mean",
                     "hours_since_candidate_prev_end", "candidate_pallet_rank"]
CANDIDATE_CATEGORICAL = ["candidate_prev_end_city"]
FEATURE_SETS["m3"] = (CANDIDATE_CATEGORICAL, CANDIDATE_NUMERIC)
ALL_FEATURE_COLUMNS = (FEATURE_SETS["v2"][0] + FEATURE_SETS["v2"][1]
                       + CANDIDATE_CATEGORICAL + CANDIDATE_NUMERIC)
# Ishodi i kolona ciju dostupnost u trenutku objave ture nismo potvrdili
FORBIDDEN_FEATURES = ["final_truck", "final_driver", "changed", "is_double"]
SEED = 42


# ---------- priprema podataka ----------

def add_day_tours(df, dedup_df):
    """Dodaje day_tours: broj tura tog dana (iz dedupliciranih tura, pre ostalog ciscenja)."""
    counts = dedup_df.groupBy("date").agg(F.count("*").alias("day_tours"))
    return df.join(counts, "date", "left")


EPOCH = "2000-01-01"


def _day_index(column):
    return F.datediff(column, F.lit(EPOCH))


def _valid_km():
    return F.sum(F.when(F.col("distance_km") > 0, F.col("distance_km")).otherwise(0))


def _month(column):
    return F.date_format(column, "yyyy-MM")


def _km_before(requests, history, history_key, request_key, out_col):
    """Zbir km po kljucu (kamion ili vozac) od pocetka meseca do PRETHODNOG dana, iz konacnih dodela."""
    km = (history.where(F.col(history_key).isNotNull())
          .groupBy(F.col(history_key).alias("hk"), F.col("date").alias("hd"))
          .agg(_valid_km().alias("km"))
          .withColumn("hm", _month("hd")))
    pairs = (requests.where(F.col(request_key).isNotNull() & F.col("date").isNotNull())
             .select(F.col(request_key).alias("rk"), F.col("date").alias("rd")).distinct()
             .withColumn("rm", _month("rd")))
    joined = pairs.join(km, (F.col("rk") == F.col("hk")) & (F.col("rm") == F.col("hm")) & (F.col("hd") < F.col("rd")),
                        "left")
    return (joined.groupBy("rk", "rd").agg(F.coalesce(F.sum("km"), F.lit(0)).cast("double").alias(out_col))
            .withColumnRenamed("rk", request_key).withColumnRenamed("rd", "date"))


def _fleet_km_mean(requests, history, n_trucks):
    """Prosek km po kamionu cele flote od pocetka meseca do prethodnog dana."""
    km = (history.groupBy(F.col("date").alias("hd")).agg(_valid_km().alias("km"))
          .withColumn("hm", _month("hd")))
    days = requests.select(F.col("date").alias("rd")).distinct().withColumn("rm", _month("rd"))
    joined = days.join(km, (F.col("rm") == F.col("hm")) & (F.col("hd") < F.col("rd")), "left")
    return (joined.groupBy("rd").agg((F.coalesce(F.sum("km"), F.lit(0)) / n_trucks).alias("fleet_km_mean"))
            .withColumnRenamed("rd", "date"))


def previous_tour_end(requests, history):
    """Za svaki (truck, shipment_id): grad i sati od kraja poslednje ture koju je taj kamion konacno
    odvezao PRE dana te ture.

    requests ima kolone truck, date, shipment_id, planned_departure_h.
    Vraca shipment_id, truck, prev_end_city, prev_end_hours (null ako takve ture nema).
    """
    # kraj ture je vidljiv tek od sledeceg dana (key = dan + 1)
    ends = (history.dropna(subset=["final_truck", "date", "planned_departure_h", "est_duration_h"])
            .select(F.col("final_truck").alias("truck"), (_day_index("date") + 1).alias("key"),
                    F.lit(0).alias("kind"),
                    (_day_index("date") * 24 + F.col("planned_departure_h") + F.col("est_duration_h")).alias("end_abs"),
                    F.col("dest_city").alias("city"),
                    F.lit(None).cast("long").alias("sid"), F.lit(None).cast("double").alias("start_abs")))
    wanted = (requests.dropna(subset=["truck", "date", "planned_departure_h"])
              .select("truck", _day_index("date").alias("key"), F.lit(1).alias("kind"),
                      F.lit(None).cast("double").alias("end_abs"), F.lit(None).cast("string").alias("city"),
                      F.col("shipment_id").alias("sid"),
                      (_day_index("date") * 24 + F.col("planned_departure_h")).alias("start_abs")))
    w = Window.partitionBy("truck").orderBy("key", "kind", "end_abs").rowsBetween(Window.unboundedPreceding, 0)
    return (ends.unionByName(wanted)
            .withColumn("last_end", F.last("end_abs", ignorenulls=True).over(w))
            .withColumn("prev_end_city", F.last("city", ignorenulls=True).over(w))
            .where("kind = 1")
            .select(F.col("sid").alias("shipment_id"), "truck", "prev_end_city",
                    (F.col("start_abs") - F.col("last_end")).alias("prev_end_hours")))


def replacement_km_gap(tours, history, n_trucks):
    """H5: za izmenjene ture, km zamenskog (konacnog) kamiona od pocetka meseca minus prosek flote.

    Obe velicine racunaju se iz konacnih dodela do prethodnog dana. Dani kada flota jos nema nijedan km u
    mesecu (prvi dan meseca) se izostavljaju, jer ne nose informaciju. Vraca shipment_id, km_gap.
    """
    changed = tours.where("changed").select("shipment_id", "date", "final_truck")
    km = _km_before(changed, history, "final_truck", "final_truck", "truck_km")
    fleet = _fleet_km_mean(changed, history, n_trucks)
    return (changed.join(km, ["final_truck", "date"]).join(fleet, "date").where("fleet_km_mean > 0")
            .select("shipment_id", (F.col("truck_km") - F.col("fleet_km_mean")).alias("km_gap")))


def add_assignment_features(df, trucks, history=None):
    """Dodaje atribute skupa v2. Koriste se samo dodela naruciloca i konacne dodele PRETHODNIH dana.

    - pallet_ratio, pallet_overflow, weight_ratio: tura prema paletnim mestima i nosivosti kamiona
      naruciocu (tezina je meki signal);
    - client_truck_tours_that_day, overlaps_other_client_tour: koliko tura naruciloc je dao istom
      kamionu tog dana i da li se neka vremenski preklapa sa ovom;
    - prev_end_city, prev_end_hours: grad i sati od kraja poslednje ture koju je kamion naruciocu
      konacno odvezao PRE tekuceg dana;
    - truck_km_month_to_date, truck_km_vs_fleet_mean, driver_km_month_to_date: kilometraza od pocetka
      meseca do prethodnog dana (konacne dodele), razlika od proseka flote.

    history su sve ture (npr. deduplicirane, pre ostalog ciscenja), jer su i ture sa neispravnim poljima
    stvarno vozene; ako nije dat, koristi se df. Ishod tekuce i buducih tura nikad ne ulazi u atribute.
    """
    hist = df if history is None else history
    n_trucks = trucks.count()

    limits = F.broadcast(trucks.select(F.col("truck_id").alias("client_truck"), "pallet_spots", "capacity_kg"))
    out = (df.join(limits, "client_truck", "left")
           .withColumn("pallet_ratio", F.col("pallets") / F.col("pallet_spots"))
           .withColumn("pallet_overflow", (F.col("pallets") > F.col("pallet_spots")).cast("int"))
           .withColumn("weight_ratio", F.col("weight_kg") / F.col("capacity_kg"))
           .drop("pallet_spots", "capacity_kg"))

    # dodela naruciloca tog dana: broj tura po kamionu i vremenska preklapanja
    out = out.join(hist.where(F.col("client_truck").isNotNull()).groupBy("date", "client_truck")
                   .agg(F.count("*").alias("client_truck_tours_that_day")), ["date", "client_truck"], "left")
    a = (hist.select("date", "client_truck", F.col("shipment_id").alias("sid"), F.col("planned_departure_h").alias("s0"),
                     (F.col("planned_departure_h") + F.col("est_duration_h")).alias("e0"))
         .dropna())
    b = a.select("date", "client_truck", F.col("sid").alias("other"), F.col("s0").alias("s1"), F.col("e0").alias("e1"))
    overlaps = (a.join(b, ["date", "client_truck"])
                .where((F.col("sid") != F.col("other")) & (F.col("s0") < F.col("e1")) & (F.col("s1") < F.col("e0")))
                .select(F.col("sid").alias("shipment_id")).distinct()
                .withColumn("overlaps_other_client_tour", F.lit(1)))
    out = out.join(overlaps, "shipment_id", "left").fillna({"overlaps_other_client_tour": 0})

    previous = previous_tour_end(df.select(F.col("client_truck").alias("truck"), "date", "shipment_id",
                                           "planned_departure_h"), hist).drop("truck")
    out = out.join(previous, "shipment_id", "left")

    # kilometraza od pocetka meseca (konacne dodele do prethodnog dana)
    out = (out.join(_km_before(df, hist, "final_truck", "client_truck", "truck_km_month_to_date"),
                    ["client_truck", "date"], "left")
           .join(_km_before(df, hist, "final_driver", "client_driver", "driver_km_month_to_date"),
                 ["client_driver", "date"], "left")
           .join(_fleet_km_mean(df, hist, n_trucks), "date", "left")
           .withColumn("truck_km_vs_fleet_mean", F.col("truck_km_month_to_date") - F.col("fleet_km_mean"))
           .drop("fleet_km_mean"))
    return out


def time_split(df, train_fraction=0.8):
    """Vremenska podela: prvih train_fraction datuma je trening, ostali su test.

    Ceo dan ide u jedan skup, pa se datumi ne preklapaju.
    Vraca (train, test, poslednji_datum_treninga).
    """
    dates = [r["date"] for r in df.select("date").distinct().orderBy("date").collect()]
    if len(dates) < 2:
        raise ValueError("za podelu treba bar dva datuma")
    n_train = max(1, min(len(dates) - 1, int(len(dates) * train_fraction)))
    last_train = dates[n_train - 1]
    return df.where(F.col("date") <= F.lit(last_train)), df.where(F.col("date") > F.lit(last_train)), last_train


def add_class_weights(train):
    """Dodaje class_weight = N / (2 * broj_tura_klase) da se ublazi debalans klasa u M1."""
    counts = {r["changed"]: r["count"] for r in train.groupBy("changed").count().collect()}
    total = sum(counts.values())
    weights = {k: total / (2 * v) for k, v in counts.items()}
    expr = F.when(F.col("changed"), weights.get(True, 1.0)).otherwise(weights.get(False, 1.0))
    return train.withColumn("class_weight", expr), weights


# ---------- pipeline ----------

def build_pipeline(classifier, feature_set="v1"):
    """Jedan ml.Pipeline sa svim transformacijama; fituje se samo na treningu.

    feature_set: "v1", "v2" ili "m3" (vidi FEATURE_SETS).

    Faze: kastovanje u double, StringIndexer (handleInvalid="keep"), OneHotEncoder,
    Imputer (medijana), VectorAssembler i na kraju klasifikator.
    Kolona day_tours se racuna pre pipeline-a (agregat preko vise redova).
    """
    categorical, numeric = FEATURE_SETS[feature_set]
    cast = ", ".join(f"CAST(`{c}` AS DOUBLE) AS `{c}_dbl`" for c in numeric)
    idx = [f"{c}_idx" for c in categorical]
    ohe = [f"{c}_ohe" for c in categorical]
    imp = [f"{c}_imp" for c in numeric]
    return Pipeline(stages=[
        SQLTransformer(statement=f"SELECT *, {cast} FROM __THIS__"),
        StringIndexer(inputCols=categorical, outputCols=idx, handleInvalid="keep"),
        OneHotEncoder(inputCols=idx, outputCols=ohe, handleInvalid="keep"),
        Imputer(inputCols=[f"{c}_dbl" for c in numeric], outputCols=imp, strategy="median"),
        VectorAssembler(inputCols=ohe + imp, outputCol="features", handleInvalid="keep"),
        classifier,
    ])


def model_input_columns(pipeline):
    """Izvorne kolone koje pipeline cita (za proveru da u modelu nema ishoda)."""
    produced, used = set(), set()
    for stage in pipeline.getStages()[:-1]:
        if isinstance(stage, SQLTransformer):
            statement = stage.getStatement()
            used.update(c for c in ALL_FEATURE_COLUMNS + FORBIDDEN_FEATURES if f"`{c}`" in statement)
            produced.update(re.findall(r"AS `(\w+)`", statement))
            continue
        stage_in = (stage.getOrDefault("inputCols") if stage.hasParam("inputCols") and stage.isDefined("inputCols")
                    else [stage.getOrDefault("inputCol")])
        stage_out = (stage.getOrDefault("outputCols") if stage.hasParam("outputCols") and stage.isDefined("outputCols")
                     else [stage.getOrDefault("outputCol")])
        used.update(c for c in stage_in if c not in produced)
        produced.update(stage_out)
    return used


def feature_importances(model, transformed, top=10, columns=None):
    """Vaznost atributa iz random forest-a, sabrana po izvornom atributu (orijentaciono).

    transformed je izlaz model.transform(...), iz kog se citaju nazivi elemenata vektora.
    Vraca listu (atribut, vaznost), opadajuce.
    """
    attrs = transformed.schema["features"].metadata["ml_attr"]["attrs"]
    names = {a["idx"]: a["name"] for group in attrs.values() for a in group}
    totals = {}
    for i, value in enumerate(model.stages[-1].featureImportances.toArray()):
        name = names.get(i, "")
        base = next((c for c in columns or ALL_FEATURE_COLUMNS if name.startswith((f"{c}_ohe", f"{c}_imp"))), name)
        totals[base] = totals.get(base, 0.0) + float(value)
    return sorted(totals.items(), key=lambda kv: -kv[1])[:top]


# ---------- metrike: M1 ----------

def binary_metrics(pred, label_col="label", prediction_col="prediction"):
    """Metrike za klasu 1 ("izmenjeno") i matrica konfuzije.

    AUC se racuna samo ako postoji rawPrediction (baseline ga nema).
    """
    counts = {(r[label_col], r[prediction_col]): r["count"]
              for r in pred.groupBy(label_col, prediction_col).count().collect()}
    tp, fp = counts.get((1.0, 1.0), 0), counts.get((0.0, 1.0), 0)
    fn, tn = counts.get((1.0, 0.0), 0), counts.get((0.0, 0.0), 0)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    metrics = {"accuracy": (tp + tn) / max(tp + fp + fn + tn, 1), "precision": precision,
               "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn, "tn": tn}
    if "rawPrediction" in pred.columns:
        for name, metric in (("roc_auc", "areaUnderROC"), ("pr_auc", "areaUnderPR")):
            metrics[name] = BinaryClassificationEvaluator(
                labelCol=label_col, metricName=metric).evaluate(pred)
    return metrics


def never_changed_baseline(df):
    """Baseline za M1: uvek predvidja "nije izmenjeno"."""
    return df.withColumn("label", F.col("changed").cast("double")).withColumn("prediction", F.lit(0.0))


def false_negative_profile(pred):
    """Propustene izmene (label=1, prediction=0) po tezini, distanci, broju tura u danu i danu u nedelji.

    Vraca pandas tabelu: feature, category, positives, false_negatives, miss_rate.
    """
    q1, q2, q3 = pred.approxQuantile("weight_kg", [0.25, 0.5, 0.75], 0.001)
    w, d, t = F.col("weight_kg"), F.col("distance_km"), F.col("day_tours")
    groups = [
        ("weight_kg", F.when(w <= q1, f"1: <= {q1:.0f}").when(w <= q2, f"2: <= {q2:.0f}")
         .when(w <= q3, f"3: <= {q3:.0f}").otherwise(f"4: > {q3:.0f}")),
        ("distance_km", F.when(d < 50, "1: <50").when(d <= 150, "2: 50-150")
         .when(d <= 250, "3: 150-250").otherwise("4: >250")),
        ("day_tours", F.when(t <= 11, "1: do 11").when(t <= 14, "2: 12-14").otherwise("3: 15+")),
        ("day_of_week", F.col("day_of_week").cast("string")),
    ]
    positives = pred.where(F.col("label") == 1.0)
    parts = [positives.groupBy(F.lit(name).alias("feature"), expr.alias("category"))
             .agg(F.count("*").alias("positives"),
                  F.sum((F.col("prediction") == 0.0).cast("int")).alias("false_negatives"))
             for name, expr in groups]
    result = parts[0]
    for part in parts[1:]:
        result = result.unionByName(part)
    table = result.orderBy("feature", "category").toPandas()
    table["miss_rate"] = (table["false_negatives"] / table["positives"]).round(4)
    return table


# ---------- metrike: M2 ----------

def multiclass_metrics(df, label_col, prediction_col):
    """accuracy i weighted F1 za string kolone (klase iz oba stupca; tezina = broj tura klase)."""
    n = df.count()
    support = df.groupBy(F.col(label_col).alias("cls")).agg(F.count("*").alias("support"))
    predicted = df.groupBy(F.col(prediction_col).alias("cls")).agg(F.count("*").alias("predicted"))
    correct = (df.where(F.col(label_col) == F.col(prediction_col))
               .groupBy(F.col(label_col).alias("cls")).agg(F.count("*").alias("tp")))
    table = (support.join(predicted, "cls", "full").join(correct, "cls", "left").fillna(0).toPandas())
    precision = (table["tp"] / table["predicted"]).where(table["predicted"] > 0, 0.0)
    recall = (table["tp"] / table["support"]).where(table["support"] > 0, 0.0)
    f1 = (2 * precision * recall / (precision + recall)).where(precision + recall > 0, 0.0)
    return {"accuracy": float(table["tp"].sum() / n) if n else 0.0,
            "weighted_f1": float((f1 * table["support"]).sum() / n) if n else 0.0}


def exclude_client_truck(pred, labels):
    """Za M2b: konacni kamion je sigurno razlicit od kamiona naruciocu, pa se njegova verovatnoca ponistava.

    Dodaje kolonu p_masked (niz verovatnoca) i menja prediction u najverovatniji preostali kamion.
    labels su nazivi kamiona po indeksu klase (bez dodatne klase za nepoznate).
    """
    client_idx = F.array_position(F.array(*[F.lit(label) for label in labels]), F.col("client_truck")).cast("int") - 1
    masked = F.transform(vector_to_array("probability"),
                         lambda x, i: F.when(i == client_idx, F.lit(0.0)).otherwise(x))
    return (pred.withColumn("p_masked", masked)
            .withColumn("prediction", (F.array_position("p_masked", F.array_max("p_masked")) - 1).cast("double")))


def top_k_accuracy(pred, k=3, label_col="label", array_col=None):
    """Udeo tura u kojima je pravi kamion medju k najverovatnijih.

    Verovatnoce se citaju iz vektora probability ili iz kolone niza array_col (npr. p_masked).
    """
    probabilities = F.col(array_col) if array_col else vector_to_array("probability")
    scored = (pred.select(F.col(label_col).cast("int").alias("y"), probabilities.alias("p"))
              .withColumn("cls", F.sequence(F.lit(0), F.size("p") - 1))
              .withColumn("ranked", F.slice(F.reverse(F.array_sort(F.arrays_zip("p", "cls"))), 1, k)))
    hit = F.exists("ranked", lambda s: s["cls"] == F.col("y"))
    row = scored.agg(F.avg(hit.cast("int")).alias("acc")).first()
    return float(row["acc"]) if row["acc"] is not None else 0.0


def destination_mode(train):
    """Baseline 2: najcesci final_truck po destinaciji (iz treninga) i opsti najcesci kamion.

    Kod istog broja tura bira se manja sifra kamiona. Vraca (mapiranje DataFrame, rezervni kamion).
    """
    counts = train.groupBy("dest_city", "final_truck").count()
    ranked = Window.partitionBy("dest_city").orderBy(F.desc("count"), F.asc("final_truck"))
    mapping = (counts.withColumn("rank", F.row_number().over(ranked)).where("rank = 1")
               .select("dest_city", F.col("final_truck").alias("baseline_truck")))
    overall = (train.groupBy("final_truck").count().orderBy(F.desc("count"), F.asc("final_truck"))
               .first()["final_truck"])
    return mapping, overall


def apply_destination_baseline(df, mapping, fallback):
    """Dodaje baseline_truck; za destinaciju koje nema u treningu koristi se rezervni kamion."""
    joined = df.join(F.broadcast(mapping), "dest_city", "left")
    return joined.withColumn("baseline_truck", F.coalesce("baseline_truck", F.lit(fallback)))


def top_confusions(pred, truth_col="final_truck", prediction_col="pred_truck", top=10):
    """Najcesci parovi (client_truck -> pogresno predvidjen kamion)."""
    return (pred.where(F.col(truth_col) != F.col(prediction_col))
            .groupBy("client_truck", prediction_col).count()
            .orderBy(F.desc("count"), "client_truck", prediction_col).limit(top).toPandas())


def accuracy_by_destination(pred, truth_col="final_truck", prediction_col="pred_truck"):
    """Tacnost po destinaciji (opadajuce po broju tura)."""
    return (pred.groupBy("dest_city")
            .agg(F.count("*").alias("n_tours"),
                 F.round(F.avg((F.col(truth_col) == F.col(prediction_col)).cast("int")), 4).alias("accuracy"))
            .orderBy(F.desc("n_tours"), "dest_city").limit(100).toPandas())
