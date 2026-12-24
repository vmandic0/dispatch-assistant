"""Osnovni testovi za generator i anonimizaciju (pokretanje: pytest)."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import anonymize_executions as anon
import generate_synthetic as gen


def test_normalize_headers():
    assert anon.normalize("Težina (KG)") == "tezinakg"
    assert anon.normalize("Razduženje u DC-u") == "razduzenjeudcu"
    assert anon.normalize("Vozač") == "vozac"


def test_whitelist_drops_sensitive_columns():
    for sensitive in ["Utovar - adresa", "Korisničko ime", "Komentar", "Poštanski broj"]:
        assert anon.normalize(sensitive) not in anon.WHITELIST


def test_generator_no_overload_and_no_overlap():
    trucks, drivers, tours = gen.generate(days=40, seed=1)
    m = tours.merge(trucks, left_on="final_truck", right_on="truck_id")
    assert (m["pallets"] <= m["pallet_spots"]).all()                                # strogo ogranicenje
    assert (m["weight_kg"] <= gen.WEIGHT_TOLERANCE * m["capacity_kg"]).all()        # meka granica
    for _, g in tours.groupby("date"):
        for _, h in g.groupby("final_truck"):
            h = h.sort_values("planned_departure_h")
            start = h["planned_departure_h"].values
            end = (h["planned_departure_h"] + h["est_duration_h"]).values
            assert all(start[i] >= end[i - 1] - 1e-6 for i in range(1, len(h)))


def test_truck_and_driver_tables():
    trucks, drivers, _ = gen.generate(days=5, seed=1)
    types = {"FLAT1": 12, "FLAT2": 14, "FLAT3": 16}
    assert set(trucks["truck_type"]) <= set(types)
    assert (trucks["pallet_spots"] == trucks["truck_type"].map(types)).all()
    assert len(trucks) == len(drivers) == 16
    assert drivers["can_stay_home"].sum() == 2
    assert drivers["home_city"].notna().all()


def test_soft_weight_limit_is_used():
    # tezina do 10% preko nosivosti se tolerise: u podacima postoje ture preko nosivosti, ali ne preko granice
    trucks, _, tours = gen.generate(days=200, seed=4)
    m = tours.merge(trucks, left_on="final_truck", right_on="truck_id")
    assert (m["weight_kg"] > m["capacity_kg"]).any()
    assert (m["weight_kg"] <= 1.1 * m["capacity_kg"]).all()


def test_changed_share_is_about_twenty_percent():
    _, _, tours = gen.generate(days=200, seed=5)
    assert 0.15 < tours["changed"].mean() < 0.26


def test_replacement_prefers_trucks_with_fewer_km():
    options = ["T01", "T02"]
    spots = {"T01": 14, "T02": 14}           # isti tip, pa odlucuje kilometraza
    km = {"T01": 0.0, "T02": 3000.0}
    rng = np.random.default_rng(0)
    picks = [gen.pick_replacement(options, km, spots, rng) for _ in range(400)]
    assert picks.count("T01") / len(picks) > 0.85


def test_replacement_prefers_smaller_sufficient_truck_when_km_equal():
    spots = {"T01": 16, "T02": 12}
    km = {"T01": 0.0, "T02": 0.0}
    rng = np.random.default_rng(0)
    picks = [gen.pick_replacement(["T01", "T02"], km, spots, rng) for _ in range(400)]
    assert picks.count("T02") > picks.count("T01")


def test_changed_flag_consistent():
    _, _, tours = gen.generate(days=20, seed=2)
    assert (tours["changed"] == (tours["client_truck"] != tours["final_truck"])).all()


def test_dirty_option_injects_expected_errors(tmp_path, monkeypatch):
    argv = ["generate_synthetic.py", "--days", "40", "--seed", "3", "--dirty", "--out", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", argv)
    gen.main()

    clean = pd.read_csv(tmp_path / "tours.csv")
    dirty = pd.read_csv(tmp_path / "tours_dirty.csv")
    errors = json.loads((tmp_path / "injected_errors.json").read_text())["errors"]
    unique = dirty.drop_duplicates()

    expected = {
        "missing_weight_kg": round(0.02 * len(clean)),
        "missing_dest_city": round(0.01 * len(clean)),
        "duplicate_rows": 30,
        "extreme_weight_kg": 10,
        "negative_distance_km": 5,
        "departure_over_24h": 5,
    }
    assert {name: e["count"] for name, e in errors.items()} == expected
    assert unique["weight_kg"].isna().sum() == expected["missing_weight_kg"]
    assert unique["dest_city"].isna().sum() == expected["missing_dest_city"]
    assert len(dirty) - len(unique) == 30
    assert len(dirty) == len(clean) + 30
    assert (unique["distance_km"] < 0).sum() == 5
    assert (unique["planned_departure_h"] > 24).sum() == 5
    extreme = unique[unique["shipment_id"].isin(errors["extreme_weight_kg"]["shipment_ids"])]
    original = clean.set_index("shipment_id").loc[extreme["shipment_id"], "weight_kg"]
    assert np.allclose(extreme["weight_kg"].values, original.values * 10)


def test_mapping_is_outside_repo_and_stable(tmp_path, monkeypatch):
    monkeypatch.setenv("PRIVATE_DATA_DIR", str(tmp_path))
    assert anon.mapping_path() == str(tmp_path / "mapping_private.json")
    mapping = {}
    a = anon.code_for(mapping, "truck", "BG123AA")
    b = anon.code_for(mapping, "truck", "BG456BB")
    assert (a, b) == ("T01", "T02")
    assert anon.code_for(mapping, "truck", "BG123AA") == "T01"   # ista vrednost, ista sifra
    anon.save_mapping(mapping)
    assert anon.load_mapping() == mapping
