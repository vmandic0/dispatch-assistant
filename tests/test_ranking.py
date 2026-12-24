"""Testovi za M3: tvrdo filtriranje, metrike po turi i atributi kandidata bez curenja ishoda."""
from datetime import date

import pytest
from pyspark.sql import functions as F
from pyspark.sql.types import StructField, StructType

from pipelines import modeling as ml
from pipelines import ranking
from pipelines.io import TOUR_TYPES, TRUCK_TYPES

COLUMNS = ["shipment_id", "date", "dest_city", "pallets", "weight_kg", "planned_departure_h", "est_duration_h",
           "distance_km", "client_truck", "final_truck", "client_driver", "final_driver", "changed"]
JAN1, JAN2 = date(2024, 1, 1), date(2024, 1, 2)
# T01: 12 mesta / 7000 kg, T02: 14 / 9000, T03: 16 / 11000
ROWS = [
    (1, JAN1, "Nis", 10, 3500.0, 8.0, 4.0, 100, "T01", "T01", "D01", "D01", False),
    (2, JAN1, "Sabac", 14, 7000.0, 10.0, 3.0, 50, "T02", "T03", "D02", "D03", True),
    (3, JAN2, "Cacak", 13, 4500.0, 9.0, 2.0, 200, "T01", "T02", "D01", "D02", True),
    (4, JAN2, "Nis", 8, 3000.0, 10.0, 2.0, 80, "T02", "T02", "D02", "D02", False),
]


def tours_df(spark, rows=ROWS):
    return spark.createDataFrame(rows, StructType([StructField(c, TOUR_TYPES[c]) for c in COLUMNS]))


@pytest.fixture(scope="module")
def trucks(spark):
    columns = ["truck_id", "truck_type", "capacity_kg", "pallet_spots", "driver_id", "active"]
    rows = [("T01", "FLAT1", 7000.0, 12, "D01", True), ("T02", "FLAT2", 9000.0, 14, "D02", True),
            ("T03", "FLAT3", 11000.0, 16, "D03", True)]
    return spark.createDataFrame(rows, StructType([StructField(c, TRUCK_TYPES[c]) for c in columns]))


def features(spark, trucks, tours):
    pairs, _ = ranking.candidate_pairs(tours, trucks)
    out = ranking.add_candidate_features(pairs, tours, 3)
    names = ml.CANDIDATE_NUMERIC + ml.CANDIDATE_CATEGORICAL
    return {(r["shipment_id"], r["truck"]): {n: r[n] for n in names} for r in out.collect()}


def test_hard_rule_removes_trucks_without_enough_pallet_spots(spark, trucks):
    pairs, report = ranking.candidate_pairs(tours_df(spark), trucks)
    kept = {(r["shipment_id"], r["truck"]) for r in pairs.collect()}
    # tura 2 (14 paleta) i tura 3 (13) ne mogu na T01 (12 mesta)
    assert (2, "T01") not in kept and (3, "T01") not in kept
    assert report == {"all_pairs": 12, "removed": 2, "removed_final_truck": 0}
    assert sorted((r["shipment_id"], r["truck"]) for r in pairs.where("label = 1").collect()) == [
        (1, "T01"), (2, "T03"), (3, "T02"), (4, "T02")]


def test_candidate_features_by_hand(spark, trucks):
    f = features(spark, trucks, tours_df(spark))
    assert f[3, "T02"]["pallet_slack"] == 1 and f[3, "T03"]["pallet_slack"] == 3
    assert f[3, "T02"]["candidate_weight_ratio"] == pytest.approx(0.5)
    assert (f[3, "T02"]["candidate_pallet_rank"], f[3, "T03"]["candidate_pallet_rank"]) == (1, 2)
    assert f[2, "T02"]["is_client_truck"] == 1 and f[2, "T03"]["is_client_truck"] == 0
    # 2.1.: narucilac je T02 dao turu 4 (10-12h), koja se preklapa sa turom 3 (9-11h)
    assert f[3, "T02"]["candidate_client_tours_that_day"] == 1
    assert (f[3, "T02"]["candidate_overlaps_client_tour"], f[3, "T03"]["candidate_overlaps_client_tour"]) == (1, 0)
    assert f[4, "T02"]["candidate_overlaps_client_tour"] == 0       # sopstvena tura se ne racuna
    # konacne dodele od 1.1.: T01 100 km (kraj 12h), T02 nista, T03 50 km (kraj 13h); prosek flote 50
    assert [f[3, t]["candidate_km_month_to_date"] for t in ("T02", "T03")] == [0, 50]
    assert [f[3, t]["candidate_km_vs_fleet_mean"] for t in ("T02", "T03")] == pytest.approx([-50, 0])
    assert f[3, "T02"]["hours_since_candidate_prev_end"] is None
    assert f[3, "T03"]["hours_since_candidate_prev_end"] == pytest.approx(20)   # 2.1. 9h - 1.1. 13h
    assert f[3, "T03"]["candidate_prev_end_city"] == "Sabac"


def test_candidate_features_ignore_current_and_future_outcomes(spark, trucks):
    expected = features(spark, trucks, tours_df(spark))
    for first_changed_day in (JAN1, JAN2):
        changed_rows = [r[:9] + ("T03", r[10], "D03", not r[12]) if r[1] >= first_changed_day else r for r in ROWS]
        future = (9, date(2024, 1, 9), "Nis", 5, 2000.0, 8.0, 2.0, 999, "T01", "T02", "D01", "D02", True)
        actual = features(spark, trucks, tours_df(spark, changed_rows + [future]))
        for (sid, truck), row in expected.items():
            if ROWS[sid - 1][1] == first_changed_day:
                assert actual[sid, truck] == row, (first_changed_day, sid, truck)

    # kontrola: promena ishoda PRETHODNOG dana jeste menja atribute
    before = [r[:9] + ("T02",) + r[10:] if r[1] == JAN1 else r for r in ROWS]
    assert features(spark, trucks, tours_df(spark, before))[3, "T02"] != expected[3, "T02"]


def scored(spark, rows):
    return spark.createDataFrame(rows, ["shipment_id", "truck", "label", "score"])


def test_ranking_metrics_per_tour(spark):
    # tura 1: pravi kamion na 1. mestu; tura 2: na 4. mestu; tura 3: nema ga medju kandidatima
    rows = [(1, "A", 1.0, 0.9), (1, "B", 0.0, 0.5),
            (2, "A", 0.0, 0.9), (2, "B", 0.0, 0.8), (2, "C", 0.0, 0.7), (2, "D", 1.0, 0.6),
            (3, "A", 0.0, 0.9)]
    m = ranking.ranking_metrics(scored(spark, rows), [("score", False)], n_tours=3)
    assert m["top1"] == pytest.approx(1 / 3)
    assert m["top3"] == pytest.approx(1 / 3)
    assert m["mrr"] == pytest.approx((1 + 1 / 4 + 0) / 3)


def test_ranking_metrics_split_ties(spark):
    # jedan bolji, pa dva izjednacena (pravi je jedan od njih): mesta 2 i 3 sa po 1/2
    rows = [(1, "A", 0.0, 0.9), (1, "B", 1.0, 0.5), (1, "C", 0.0, 0.5), (1, "D", 0.0, 0.1)]
    m = ranking.ranking_metrics(scored(spark, rows), [("score", False)], n_tours=1)
    assert (m["top1"], m["top3"]) == pytest.approx((0.0, 1.0))
    assert m["mrr"] == pytest.approx((1 / 2 + 1 / 3) / 2)
    # nasumicno pravilo nad 4 kandidata
    r = ranking.ranking_metrics(scored(spark, rows), [], n_tours=1)
    assert (r["top1"], r["top3"]) == pytest.approx((0.25, 0.75))
    assert r["mrr"] == pytest.approx((1 + 1 / 2 + 1 / 3 + 1 / 4) / 4)


def test_eval_pairs_are_changed_tours_without_client_truck(spark, trucks):
    pairs, _ = ranking.candidate_pairs(tours_df(spark), trucks)
    rows = {(r["shipment_id"], r["truck"]) for r in ranking.changed_eval_pairs(pairs).collect()}
    assert rows == {(2, "T03"), (3, "T02"), (3, "T03")}


def test_pair_weights_balance_classes(spark):
    df = spark.createDataFrame([(1.0,), (0.0,), (0.0,), (0.0,)], ["label"])
    weighted = ranking.add_pair_weights(df)
    assert weighted.groupBy("label").agg(F.sum("class_weight").alias("w")).orderBy("label").collect()[0]["w"] == \
        pytest.approx(2.0)
