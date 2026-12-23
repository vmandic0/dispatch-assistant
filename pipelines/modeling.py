"""SparkML pipeline-ovi za modele M1 (changed) i M2 (final_truck) i pomocne metrike.

Prediktori su samo ono sto je poznato kad naruciloc posalje turu. Ishodi (final_truck,
final_driver, changed) i is_double se ne koriste kao prediktori.
"""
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
FEATURE_COLUMNS = CATEGORICAL_FEATURES + NUMERIC_FEATURES
# Ishodi i kolona ciju dostupnost u trenutku objave ture nismo potvrdili
FORBIDDEN_FEATURES = ["final_truck", "final_driver", "changed", "is_double"]
SEED = 42


# ---------- priprema podataka ----------

def add_day_tours(df, dedup_df):
    """Dodaje day_tours: broj tura tog dana (iz dedupliciranih tura, pre ostalog ciscenja)."""
    counts = dedup_df.groupBy("date").agg(F.count("*").alias("day_tours"))
    return df.join(counts, "date", "left")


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

def build_pipeline(classifier):
    """Jedan ml.Pipeline sa svim transformacijama; fituje se samo na treningu.

    Faze: kastovanje u double, StringIndexer (handleInvalid="keep"), OneHotEncoder,
    Imputer (medijana), VectorAssembler i na kraju klasifikator.
    Kolona day_tours se racuna pre pipeline-a (agregat preko vise redova).
    """
    cast = ", ".join(f"CAST(`{c}` AS DOUBLE) AS `{c}_dbl`" for c in NUMERIC_FEATURES)
    idx = [f"{c}_idx" for c in CATEGORICAL_FEATURES]
    ohe = [f"{c}_ohe" for c in CATEGORICAL_FEATURES]
    imp = [f"{c}_imp" for c in NUMERIC_FEATURES]
    return Pipeline(stages=[
        SQLTransformer(statement=f"SELECT *, {cast} FROM __THIS__"),
        StringIndexer(inputCols=CATEGORICAL_FEATURES, outputCols=idx, handleInvalid="keep"),
        OneHotEncoder(inputCols=idx, outputCols=ohe, handleInvalid="keep"),
        Imputer(inputCols=[f"{c}_dbl" for c in NUMERIC_FEATURES], outputCols=imp, strategy="median"),
        VectorAssembler(inputCols=ohe + imp, outputCol="features", handleInvalid="keep"),
        classifier,
    ])


def model_input_columns(pipeline):
    """Izvorne kolone koje pipeline cita (za proveru da u modelu nema ishoda)."""
    produced, used = set(), set()
    for stage in pipeline.getStages()[:-1]:
        if isinstance(stage, SQLTransformer):
            used.update(c for c in FEATURE_COLUMNS + FORBIDDEN_FEATURES if f"`{c}`" in stage.getStatement())
            produced.update(f"{c}_dbl" for c in NUMERIC_FEATURES)
            continue
        stage_in = (stage.getOrDefault("inputCols") if stage.hasParam("inputCols") and stage.isDefined("inputCols")
                    else [stage.getOrDefault("inputCol")])
        stage_out = (stage.getOrDefault("outputCols") if stage.hasParam("outputCols") and stage.isDefined("outputCols")
                     else [stage.getOrDefault("outputCol")])
        used.update(c for c in stage_in if c not in produced)
        produced.update(stage_out)
    return used


def feature_importances(model, transformed, top=10):
    """Vaznost atributa iz random forest-a, sabrana po izvornom atributu (orijentaciono).

    transformed je izlaz model.transform(...), iz kog se citaju nazivi elemenata vektora.
    Vraca listu (atribut, vaznost), opadajuce.
    """
    attrs = transformed.schema["features"].metadata["ml_attr"]["attrs"]
    names = {a["idx"]: a["name"] for group in attrs.values() for a in group}
    totals = {}
    for i, value in enumerate(model.stages[-1].featureImportances.toArray()):
        name = names.get(i, "")
        base = next((c for c in FEATURE_COLUMNS if name.startswith((f"{c}_ohe", f"{c}_imp"))), name)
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


def top_k_accuracy(pred, k=3, label_col="label"):
    """Udeo tura u kojima je pravi kamion medju k najverovatnijih (iz vektora probability)."""
    scored = (pred.select(F.col(label_col).cast("int").alias("y"), vector_to_array("probability").alias("p"))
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
