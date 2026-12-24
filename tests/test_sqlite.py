"""Testovi baze za agenta: pravljenje na malom skupu i pristup samo za citanje."""
import os
import re
import sqlite3
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import generate_synthetic as gen

from pipelines import analytics
from pipelines.cleaning import clean_tours
from pipelines.io import load_tours
from prep import build_sqlite, db_readonly


@pytest.fixture(scope="module")
def database(spark, tmp_path_factory):
    """Mali sinteticki skup (40 radnih dana), izlazi pipeline-ova u tmp folderu i baza od njih."""
    folder = tmp_path_factory.mktemp("sqlite")
    trucks, _, tours = gen.generate(days=40, seed=1)
    tours.to_csv(folder / "tours.csv", index=False)
    trucks.to_csv(folder / "trucks.csv", index=False)

    clean, _ = clean_tours(load_tours(spark, str(folder / "tours.csv")))
    for name, result in (("change_rate_month", analytics.change_rate_by_period(clean, "month")),
                         ("change_rate_day_of_week", analytics.change_rate_by_period(clean, "day_of_week")),
                         ("route_truck_stability", analytics.route_truck_stability(clean))):
        result.toPandas().to_csv(folder / f"synthetic_pipeline_{name}.csv", index=False)
    pd.DataFrame([("m3_rule_random", "M3", "mrr", 0.25, "test")],
                 columns=["model", "task", "metric", "value", "split"]).to_csv(
        folder / "synthetic_model_metrics.csv", index=False)

    path = str(folder / "baza.sqlite")
    build_sqlite.build(spark, str(folder / "tours.csv"), str(folder / "trucks.csv"), str(folder), "synthetic", path)
    return {"path": path, "tours": len(tours), "changed": int(tours["changed"].sum()),
            "km": float(tours["distance_km"].sum()), "folder": folder}


def query(database, sql):
    return db_readonly.run_select(sql, path=database["path"])


def test_every_table_has_rows_and_a_synthetic_note(database):
    schema = {r["name"]: r["sql"] for r in query(database, "SELECT name, sql FROM sqlite_master WHERE type='table'")}
    assert set(schema) == set(build_sqlite.TABLES)
    for table, sql in schema.items():
        assert query(database, f"SELECT COUNT(*) AS n FROM {table}")[0]["n"] > 0, table
        assert "Izvor:" in sql and build_sqlite.SYNTHETIC_NOTE in sql, table


def test_aggregates_match_the_input(database):
    daily = query(database, "SELECT SUM(n_tours) AS n, SUM(n_changed) AS c FROM tours_daily")[0]
    assert (daily["n"], daily["c"]) == (database["tours"], database["changed"])
    assert query(database, "SELECT SUM(n_swaps) AS n FROM truck_swaps")[0]["n"] == database["changed"]
    assert query(database, "SELECT SUM(total_km) AS km FROM truck_km_month")[0]["km"] == pytest.approx(database["km"])
    # razlike od proseka flote se u svakom mesecu sabiraju na nulu (do zaokruzivanja)
    for row in query(database, "SELECT SUM(km_vs_fleet_mean) AS s FROM truck_km_month GROUP BY month"):
        assert row["s"] == pytest.approx(0, abs=1.0)
    assert query(database, "SELECT COUNT(*) AS n FROM truck_load")[0]["n"] == \
        16 * query(database, "SELECT COUNT(DISTINCT month) AS n FROM truck_load")[0]["n"]


def test_database_has_no_individual_tours_or_driver_data(database):
    connection = db_readonly.open_readonly(database["path"])
    dump = "\n".join(str(row) for table in build_sqlite.TABLES
                     for row in connection.execute(f"SELECT * FROM {table}"))
    columns = {name for _, kinds in build_sqlite.TABLES.values() for name, _ in kinds}
    connection.close()
    assert not columns & {"shipment_id", "driver_id", "client_driver", "final_driver", "home_city", "address"}
    assert not re.search(r"'D\d\d'", dump)


def test_stale_pipeline_output_is_rejected(database, spark):
    folder = database["folder"]
    with pytest.raises(ValueError, match="ne odgovara"):
        build_sqlite.change_by_period_rows(str(folder), "synthetic", database["tours"] + 1)


@pytest.mark.parametrize("sql", [
    "INSERT INTO trucks VALUES ('T99', 'FLAT1', 12, 1)",
    "UPDATE trucks SET pallet_spots = 99",
    "DELETE FROM trucks",
    "DROP TABLE trucks",
    "ATTACH DATABASE 'x.sqlite' AS x",
    "PRAGMA query_only = OFF",
    "SELECT 1; DROP TABLE trucks",
    "SELECT 1; SELECT 2",
    "WITH a AS (SELECT 1) DELETE FROM trucks",
    "/* SELECT */ DELETE FROM trucks",
    "",
])
def test_run_select_rejects_writes_and_multiple_statements(database, sql):
    with pytest.raises(db_readonly.QueryRejected):
        query(database, sql)
    assert query(database, "SELECT COUNT(*) AS n FROM trucks")[0]["n"] == 16


def test_run_select_returns_rows_and_respects_limit(database):
    rows = db_readonly.run_select("-- komentar\nWITH t AS (SELECT truck_id FROM trucks) SELECT * FROM t ORDER BY 1;",
                                  limit=3, path=database["path"])
    assert rows == [{"truck_id": "T01"}, {"truck_id": "T02"}, {"truck_id": "T03"}]


def test_run_select_stops_runaway_query(database, monkeypatch):
    monkeypatch.setattr(db_readonly, "TIMEOUT_S", 0.2)
    endless = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT COUNT(*) FROM n"
    with pytest.raises(db_readonly.QueryRejected):
        query(database, endless)


@pytest.mark.parametrize("sql", ["DELETE FROM trucks", "CREATE TABLE x (a)", "ATTACH DATABASE ':memory:' AS m"])
def test_writing_through_open_readonly_fails(database, sql):
    connection = db_readonly.open_readonly(database["path"])
    with pytest.raises(sqlite3.Error):
        connection.execute(sql)
    connection.close()


def test_open_readonly_does_not_create_missing_database(tmp_path):
    with pytest.raises(sqlite3.OperationalError):
        db_readonly.open_readonly(tmp_path / "nema.sqlite")
    assert not (tmp_path / "nema.sqlite").exists()
