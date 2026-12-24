"""Testovi atributa skupa v2 (add_assignment_features) na rucno izracunatom primeru.

Primer (kamioni: T01 = 12 mesta / 7000 kg, T02 = 14 mesta / 9000 kg; 2 kamiona u floti):

 id  datum  polazak trajanje  narucilac  konacno  grad    km   paleta  tezina
  1  1.1.      8       4       T01       T01     Nis    100    10     3500
  2  1.1.     10       3       T01       T02     Sabac   50    14     9900   (preklapa se sa turom 1)
  3  2.1.      6       2       T01       T01     Cacak  200    13     8400
  4  2.1.     20       2       T02       T02     Nis     80     8     4000
  5  1.2.      7       2       T01       T01     Nis     30     6     3000   (novi mesec)
Konacni vozaci: D01 za ture 1, 3, 5; D02 za ture 2 i 4 (narucilac: D01 za T01, D02 za T02).
"""
from datetime import date

import pytest
from pyspark.sql import functions as F
from pyspark.sql.types import StructField, StructType

from pipelines import modeling as ml
from pipelines.io import TOUR_TYPES, TRUCK_TYPES

TOUR_COLUMNS = ["shipment_id", "date", "dest_city", "distance_km", "pallets", "weight_kg", "planned_departure_h",
                "est_duration_h", "client_truck", "final_truck", "client_driver", "final_driver"]
JAN1, JAN2, FEB1 = date(2024, 1, 1), date(2024, 1, 2), date(2024, 2, 1)
ROWS = [
    (1, JAN1, "Nis", 100, 10, 3500.0, 8.0, 4.0, "T01", "T01", "D01", "D01"),
    (2, JAN1, "Sabac", 50, 14, 9900.0, 10.0, 3.0, "T01", "T02", "D01", "D02"),
    (3, JAN2, "Cacak", 200, 13, 8400.0, 6.0, 2.0, "T01", "T01", "D01", "D01"),
    (4, JAN2, "Nis", 80, 8, 4000.0, 20.0, 2.0, "T02", "T02", "D02", "D02"),
    (5, FEB1, "Nis", 30, 6, 3000.0, 7.0, 2.0, "T01", "T01", "D01", "D01"),
]
FEATURES = ml.ASSIGNMENT_FEATURES


def tours_df(spark, rows):
    schema = StructType([StructField(c, TOUR_TYPES[c]) for c in TOUR_COLUMNS])
    return spark.createDataFrame(rows, schema)


@pytest.fixture(scope="module")
def trucks(spark):
    rows = [("T01", "FLAT1", 7000.0, 12, "D01", True), ("T02", "FLAT2", 9000.0, 14, "D02", True)]
    schema = StructType([StructField(c, TRUCK_TYPES[c]) for c in ["truck_id", "truck_type", "capacity_kg",
                                                                  "pallet_spots", "driver_id", "active"]])
    return spark.createDataFrame(rows, schema)


def features(df, trucks, history=None):
    out = ml.add_assignment_features(df, trucks, history)
    return {r["shipment_id"]: r.asDict() for r in out.select("shipment_id", *FEATURES).collect()}


@pytest.fixture(scope="module")
def result(spark, trucks):
    return features(tours_df(spark, ROWS), trucks)


def column(result, name):
    return {sid: row[name] for sid, row in sorted(result.items())}


def test_row_count_is_preserved(spark, trucks):
    out = ml.add_assignment_features(tours_df(spark, ROWS), trucks)
    assert out.count() == len(ROWS)


def test_pallet_ratio_and_overflow(result):
    assert column(result, "pallet_ratio") == pytest.approx({1: 10 / 12, 2: 14 / 12, 3: 13 / 12, 4: 8 / 14, 5: 0.5})
    assert column(result, "pallet_overflow") == {1: 0, 2: 1, 3: 1, 4: 0, 5: 0}


def test_weight_ratio_is_soft_signal(result):
    # odnos prema nosivosti kamiona naruciocu; preko 1 je dozvoljeno do tolerancije
    assert column(result, "weight_ratio") == pytest.approx({1: 0.5, 2: 9900 / 7000, 3: 1.2, 4: 4000 / 9000, 5: 3000 / 7000})


def test_client_truck_tours_that_day(result):
    assert column(result, "client_truck_tours_that_day") == {1: 2, 2: 2, 3: 1, 4: 1, 5: 1}


def test_overlaps_other_client_tour(result):
    # ture 1 (8-12) i 2 (10-13) isti kamion naruciocu istog dana se preklapaju
    assert column(result, "overlaps_other_client_tour") == {1: 1, 2: 1, 3: 0, 4: 0, 5: 0}


def test_prev_end_city_and_hours_use_final_assignments_of_previous_days(result):
    assert column(result, "prev_end_city") == {1: None, 2: None, 3: "Nis", 4: "Sabac", 5: "Cacak"}
    # 3: 2.1. u 6h - kraj ture 1 (1.1. u 12h) = 18; 4: 2.1. u 20h - kraj ture 2 (1.1. u 13h) = 31
    # 5: 1.2. u 7h - kraj ture 3 (2.1. u 8h) = 30 * 24 - 1 = 719
    assert column(result, "prev_end_hours") == pytest.approx({1: None, 2: None, 3: 18.0, 4: 31.0, 5: 719.0})


def test_truck_km_month_to_date_and_fleet_difference(result):
    # km konacno odvezenih tura do prethodnog dana, u istom mesecu
    assert column(result, "truck_km_month_to_date") == pytest.approx({1: 0, 2: 0, 3: 100, 4: 50, 5: 0})
    # prosek flote (2 kamiona): 2.1. = (100 + 50) / 2 = 75; nov mesec = 0
    assert column(result, "truck_km_vs_fleet_mean") == pytest.approx({1: 0, 2: 0, 3: 25, 4: -25, 5: 0})


def test_driver_km_month_to_date(result):
    assert column(result, "driver_km_month_to_date") == pytest.approx({1: 0, 2: 0, 3: 100, 4: 50, 5: 0})


def test_history_includes_tours_removed_by_cleaning(spark, trucks):
    # tura 6 je vozana (T01, 1.1., -5 km) ali bi bila uklonjena ciscenjem; ulazi u istoriju, ne u df
    extra = tours_df(spark, [(6, JAN1, "Nis", -5, 10, None, 9.0, 1.0, "T01", "T01", "D01", "D01")])
    df = tours_df(spark, ROWS)
    result = features(df, trucks, history=df.unionByName(extra))
    assert len(result) == 5
    assert result[1]["client_truck_tours_that_day"] == 3     # tura 6 se broji u opterecenje dana
    assert result[3]["truck_km_month_to_date"] == pytest.approx(100)   # negativna distanca daje 0 km


def test_attributes_ignore_current_and_future_outcomes(spark, trucks):
    """Menjanje ishoda ture i svih tura od njenog dana nadalje ne sme da promeni atribute tog dana."""
    swap = {"T01": "T02", "T02": "T01", "D01": "D02", "D02": "D01"}
    mapping = F.create_map(*[x for kv in swap.items() for x in (F.lit(kv[0]), F.lit(kv[1]))])
    base = tours_df(spark, ROWS)
    expected = features(base, trucks)

    for first_changed_day in (JAN1, JAN2, FEB1):
        later = F.col("date") >= F.lit(first_changed_day)
        changed = (base.withColumn("final_truck", F.when(later, mapping[F.col("final_truck")]).otherwise(F.col("final_truck")))
                   .withColumn("final_driver", F.when(later, mapping[F.col("final_driver")]).otherwise(F.col("final_driver"))))
        # i dodatne buduce ture sa drugim ishodima
        future = tours_df(spark, [(9, date(2024, 3, 5), "Nis", 999, 10, 3000.0, 8.0, 2.0, "T01", "T02", "D01", "D02")])
        actual = features(changed.unionByName(future), trucks)
        for sid, row in expected.items():
            if ROWS[sid - 1][1] == first_changed_day:
                assert actual[sid] == pytest.approx(row, nan_ok=True) or actual[sid] == row, (first_changed_day, sid)

    # kontrola: promena ishoda PRETHODNOG dana jeste menja atribute (test nije prazan)
    before = base.withColumn("final_truck", F.when(F.col("date") == F.lit(JAN1), F.lit("T02")).otherwise(F.col("final_truck")))
    assert features(before, trucks)[3]["truck_km_month_to_date"] != expected[3]["truck_km_month_to_date"]


def test_replacement_km_gap_for_changed_tours(spark):
    # izmenjena je tura 2 (1.1., prvi dan meseca: izostavlja se) i dodata tura 6 (2.1., zamena T02)
    base = tours_df(spark, ROWS)
    extra = tours_df(spark, [(6, JAN2, "Nis", 10, 5, 2000.0, 12.0, 1.0, "T01", "T02", "D01", "D02")])
    data = base.unionByName(extra).withColumn("changed", F.col("client_truck") != F.col("final_truck"))
    gap = {r["shipment_id"]: r["km_gap"] for r in ml.replacement_km_gap(data, data, 2).collect()}
    # T02 pre 2.1.: 50 km; prosek flote (100 + 50) / 2 = 75
    assert gap == pytest.approx({6: -25.0})
