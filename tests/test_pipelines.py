"""Testovi za ciscenje i analiticke pipeline-ove na malom, rucno izracunatom skupu."""
import os
import sys
from datetime import date

import pytest
from pyspark.sql.types import StructField, StructType

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)

from pipelines import analytics  # noqa: E402
from pipelines.cleaning import clean_tours, deduplicate  # noqa: E402
from pipelines.io import TOUR_TYPES, load_tours  # noqa: E402
from pipelines.spark_session import get_spark  # noqa: E402

COLUMNS = ["shipment_id", "date", "dest_city", "distance_km", "weight_kg", "pallets",
           "client_truck", "final_truck", "changed", "day_of_week", "month"]
MON, TUE = date(2024, 1, 1), date(2024, 2, 6)


@pytest.fixture(scope="session")
def spark():
    session = get_spark("tura-testovi")
    yield session
    session.stop()


@pytest.fixture(scope="session")
def raw(spark):
    rows = [
        (1, MON, "Nis", 100, 5000.0, 10, "T01", "T01", False, 0, 1),
        (2, MON, "Nis", 100, 5000.0, 10, "T02", "T01", True, 0, 1),
        (3, MON, "Nis", 100, 5000.0, 10, "T02", "T03", True, 0, 1),
        (4, TUE, "Nis", 100, 5000.0, 10, "T01", "T01", False, 1, 1),
        (5, TUE, "Sabac", 80, 5000.0, 10, "T03", "T02", True, 1, 2),
        (6, TUE, "Sabac", 80, 5000.0, 10, "T02", "T02", False, 1, 2),
        (1, MON, "Nis", 100, 5000.0, 10, "T01", "T01", False, 0, 1),    # duplikat
        (7, MON, "Nis", 100, None, 10, "T01", "T01", False, 0, 1),      # prazna tezina
        (8, MON, "Nis", -100, 5000.0, 10, "T01", "T01", False, 0, 1),   # negativna distanca
    ]
    schema = StructType([StructField(c, TOUR_TYPES[c]) for c in COLUMNS])
    return spark.createDataFrame(rows, schema)


@pytest.fixture(scope="session")
def clean(raw):
    return clean_tours(raw)[0]


def test_clean_tours_removes_bad_rows(raw):
    clean_df, report = clean_tours(raw)
    assert report["input_rows"] == 9
    assert report["duplicate_rows"] == 1
    assert report["missing_weight_kg"] == 1
    assert report["distance_km<=0"] == 1
    assert report["output_rows"] == 6
    assert sorted(r["shipment_id"] for r in clean_df.collect()) == [1, 2, 3, 4, 5, 6]


@pytest.mark.parametrize("by, expected", [
    ("day_of_week", [(0, 3, 0.6667), (1, 3, 0.3333)]),
    ("month", [(1, 4, 0.5), (2, 2, 0.5)]),
])
def test_change_rate_by_period(clean, by, expected):
    assert [tuple(r) for r in analytics.change_rate_by_period(clean, by).collect()] == expected


def test_truck_swap_flows(clean):
    # (kamion, dodelio narucilac, zamenjen, usao kao zamena, saldo)
    assert [tuple(r) for r in analytics.truck_swap_flows(clean).collect()] == [
        ("T01", 2, 0, 1, 1),
        ("T02", 3, 2, 1, -1),
        ("T03", 1, 1, 1, 0),
    ]


def test_truck_swap_net_balance_sums_to_zero(clean):
    # svaka zamena je jedan izlaz i jedan ulaz
    assert sum(r["net_balance"] for r in analytics.truck_swap_flows(clean).collect()) == 0


def test_load_vs_change_counts_tours_before_cleaning(spark):
    columns = ["shipment_id", "date", "dest_city", "distance_km", "weight_kg", "pallets",
               "changed", "is_double"]
    # Ponedeljak: 11 ispravnih tura (4 izmenjene, 1 dupla) i 1 tura bez tezine (izmenjena, dupla)
    rows = [(i, MON, "Nis", 100, 5000.0, 10, i <= 4, i == 1) for i in range(1, 12)]
    rows.append((12, MON, "Nis", 100, None, 10, True, True))
    # Utorak: 2 ture bez izmena
    rows += [(i, TUE, "Nis", 100, 5000.0, 10, False, False) for i in (13, 14)]
    rows.append(rows[0])  # duplikat ne sme da poveca broj tura
    raw_df = spark.createDataFrame(rows, StructType([StructField(c, TOUR_TYPES[c]) for c in columns]))

    result = analytics.load_vs_change(deduplicate(raw_df), clean_tours(raw_df)[0]).collect()

    # (kategorija, dana, tura, duplih, udeo izmena 4/11, korelacija dve tacke)
    assert [tuple(r) for r in result] == [
        ("do 11", 1, 2.0, 0.0, 0.0, 1.0),
        ("12-14", 1, 12.0, 2.0, 0.3636, 1.0),
    ]


def test_route_truck_stability(clean):
    # Kod narucioca su u oba grada dva kamiona izjednacena, pa pobedjuje manja sifra
    assert [tuple(r) for r in analytics.route_truck_stability(clean).collect()] == [
        ("Nis", 4, "T01", 0.75, "T01", 0.5, 0.25),
        ("Sabac", 2, "T02", 1.0, "T02", 0.5, 0.5),
    ]


def test_clean_tours_on_dirty_synthetic_data(spark):
    path = os.path.join(ROOT, "data", "synthetic", "tours_dirty.csv")
    if not os.path.isfile(path):
        pytest.skip("nema tours_dirty.csv (python scripts/generate_synthetic.py --dirty)")
    clean_df, _ = clean_tours(load_tours(spark, path))
    assert clean_df.where("weight_kg IS NULL OR dest_city IS NULL").count() == 0
    assert clean_df.count() == clean_df.distinct().count()
