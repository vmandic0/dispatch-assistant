"""Testovi modela: nema curenja ishoda, vremenska podela, pipeline i baseline-ovi."""
from datetime import date, timedelta

import pytest
from pyspark.ml.classification import LogisticRegression, RandomForestClassifier
from pyspark.ml.feature import StringIndexer
from pyspark.ml.linalg import Vectors
from pyspark.sql.types import IntegerType, StructField, StructType

from pipelines import modeling as ml
from pipelines.io import TOUR_TYPES

COLUMNS = ["date", "dest_city", "client_truck", "client_driver", "distance_km", "n_stops", "weight_kg",
           "pallets", "planned_departure_h", "est_duration_h", "day_of_week", "month", "day_tours",
           "final_truck", "changed"]


def make_tours(spark, n=40):
    """n tura, po 4 dana; svaka peta tura je izmenjena (konacni kamion je drugi)."""
    rows = []
    for i in range(n):
        day = date(2024, 1, 1) + timedelta(days=i // 4)
        client = i % 3 + 1
        changed = i % 5 == 0
        final = (client % 3) + 1 if changed else client
        rows.append((day, "ABC"[i % 3], f"T0{client}", f"D0{client}", 50 + i, 1 + i % 4, 1000.0 + 37 * i,
                     5 + i % 7, 8.0 + i % 5, 4.0 + i % 3, day.weekday(), 1, 4, f"T0{final}", changed))
    schema = StructType([StructField(c, IntegerType() if c == "day_tours" else TOUR_TYPES[c]) for c in COLUMNS])
    return spark.createDataFrame(rows, schema)


def test_no_outcomes_in_model_features(spark):
    assert not set(ml.FEATURE_COLUMNS) & set(ml.FORBIDDEN_FEATURES)
    pipeline = ml.build_pipeline(LogisticRegression())
    assert ml.model_input_columns(pipeline) <= set(ml.FEATURE_COLUMNS)

    df = make_tours(spark).withColumn("label", ml.F.col("changed").cast("double"))
    model = pipeline.fit(df)
    attrs = model.transform(df).schema["features"].metadata["ml_attr"]["attrs"]
    names = [a["name"] for group in attrs.values() for a in group]
    assert names
    assert not any(bad in name for name in names for bad in ml.FORBIDDEN_FEATURES)


def test_time_split_has_no_date_overlap(spark):
    df = make_tours(spark, n=40)  # 10 datuma
    train, test, last_train = ml.time_split(df, 0.8)
    train_dates = {r["date"] for r in train.select("date").distinct().collect()}
    test_dates = {r["date"] for r in test.select("date").distinct().collect()}
    assert (len(train_dates), len(test_dates)) == (8, 2)
    assert not train_dates & test_dates
    assert max(train_dates) < min(test_dates)
    assert last_train == max(train_dates)
    assert train.count() + test.count() == 40


@pytest.mark.parametrize("make_classifier", [lambda: LogisticRegression(maxIter=5),
                                             lambda: RandomForestClassifier(numTrees=3, maxDepth=3)])
def test_pipeline_fits_and_predicts_with_unseen_category(spark, make_classifier):
    train, test, _ = ml.time_split(make_tours(spark))
    fit_df = train.withColumn("label", ml.F.col("changed").cast("double"))
    model = ml.build_pipeline(make_classifier()).fit(fit_df)

    unseen = test.limit(1).withColumn("dest_city", ml.F.lit("Nepoznat grad"))
    predictions = model.transform(test.unionByName(unseen).withColumn("label", ml.F.col("changed").cast("double")))
    assert predictions.count() == test.count() + 1
    assert {r["prediction"] for r in predictions.collect()} <= {0.0, 1.0}


def test_multiclass_pipeline_predicts_trucks(spark):
    train, test, _ = ml.time_split(make_tours(spark))
    indexer = StringIndexer(inputCol="final_truck", outputCol="label", handleInvalid="keep").fit(train)
    model = ml.build_pipeline(RandomForestClassifier(numTrees=3, maxDepth=3)).fit(indexer.transform(train))
    predictions = model.transform(indexer.transform(test))
    assert predictions.count() == test.count()
    # handleInvalid="keep" dodaje jednu klasu za nepoznate kamione
    assert len(predictions.first()["probability"]) == len(indexer.labels) + 1


def test_never_changed_baseline(spark):
    df = spark.createDataFrame([(False,), (False,), (False,), (True,)], ["changed"])
    m = ml.binary_metrics(ml.never_changed_baseline(df))
    assert m["accuracy"] == pytest.approx(0.75)   # deluje visoko
    assert m["recall"] == 0.0                      # a nijedna izmena nije pronadjena
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (0, 0, 1, 3)


def test_binary_metrics_hand_example(spark):
    # tp = 2, fp = 1, fn = 1, tn = 2
    rows = [(1.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 1.0), (0.0, 0.0), (0.0, 0.0)]
    m = ml.binary_metrics(spark.createDataFrame(rows, ["label", "prediction"]))
    assert m["precision"] == pytest.approx(2 / 3)
    assert m["recall"] == pytest.approx(2 / 3)
    assert m["f1"] == pytest.approx(2 / 3)
    assert m["accuracy"] == pytest.approx(4 / 6)


def test_client_truck_baseline_metrics(spark):
    # (kamion naruciocu, konacni kamion): predvidjanje "isti kamion" pogadja 2 od 4
    rows = [("T1", "T1"), ("T1", "T2"), ("T2", "T2"), ("T3", "T1")]
    df = spark.createDataFrame(rows, ["client_truck", "final_truck"]).withColumn("pred", ml.F.col("client_truck"))
    m = ml.multiclass_metrics(df, "final_truck", "pred")
    # F1 po klasi: T1 = 0.5 (podrska 2), T2 = 2/3 (podrska 2), T3 nema podrsku
    assert m["accuracy"] == pytest.approx(0.5)
    assert m["weighted_f1"] == pytest.approx((2 * 0.5 + 2 * 2 / 3) / 4)


def test_destination_mode_baseline(spark):
    train = spark.createDataFrame([("A", "T1"), ("A", "T1"), ("A", "T2"), ("B", "T3"), ("B", "T3"), ("B", "T1")],
                                  ["dest_city", "final_truck"])
    mapping, fallback = ml.destination_mode(train)
    assert fallback == "T1"  # T1 i T3 su izjednaceni (po 3); manja sifra pobedjuje
    test = spark.createDataFrame([("A",), ("B",), ("C",)], ["dest_city"])
    result = {r["dest_city"]: r["baseline_truck"]
              for r in ml.apply_destination_baseline(test, mapping, fallback).collect()}
    assert result == {"A": "T1", "B": "T3", "C": "T1"}  # nepoznata destinacija dobija rezervni kamion


def test_top_k_accuracy(spark):
    rows = [(2.0, Vectors.dense([0.1, 0.4, 0.3, 0.2])),   # pravi kamion je 2. po verovatnoci
            (0.0, Vectors.dense([0.1, 0.4, 0.3, 0.2])),   # pravi kamion je 4. po verovatnoci
            (1.0, Vectors.dense([0.1, 0.4, 0.3, 0.2]))]   # pravi kamion je 1. po verovatnoci
    df = spark.createDataFrame(rows, ["label", "probability"])
    assert ml.top_k_accuracy(df, 1) == pytest.approx(1 / 3)
    assert ml.top_k_accuracy(df, 2) == pytest.approx(2 / 3)
    assert ml.top_k_accuracy(df, 3) == pytest.approx(2 / 3)
    assert ml.top_k_accuracy(df, 4) == pytest.approx(1.0)


def test_exclude_client_truck_for_changed_tours(spark):
    # najverovatniji je kamion narucioca (T01), pa se bira sledeci (T02)
    rows = [("T01", Vectors.dense([0.6, 0.3, 0.1, 0.0])), ("T02", Vectors.dense([0.6, 0.3, 0.1, 0.0]))]
    df = spark.createDataFrame(rows, ["client_truck", "probability"])
    result = ml.exclude_client_truck(df, ["T01", "T02", "T03"]).orderBy("client_truck").collect()
    assert [r["prediction"] for r in result] == [1.0, 0.0]
    assert result[0]["p_masked"] == pytest.approx([0.0, 0.3, 0.1, 0.0])


def test_class_weights_balance_classes(spark):
    train = spark.createDataFrame([(True,), (False,), (False,), (False,)], ["changed"])
    weighted, weights = ml.add_class_weights(train)
    assert weights[True] == pytest.approx(2.0)      # 4 / (2 * 1)
    assert weights[False] == pytest.approx(2 / 3)   # 4 / (2 * 3)
    assert weighted.agg(ml.F.sum("class_weight")).first()[0] == pytest.approx(4.0)
