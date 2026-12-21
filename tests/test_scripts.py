"""Osnovni testovi za generator i anonimizaciju (pokretanje: pytest)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import anonymize_executions as anon  # noqa: E402
import generate_synthetic as gen  # noqa: E402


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
    assert (m["weight_kg"] <= m["capacity_kg"]).all()
    assert (m["pallets"] <= m["capacity_pal"]).all()
    for _, g in tours.groupby("date"):
        for _, h in g.groupby("final_truck"):
            h = h.sort_values("planned_departure_h")
            start = h["planned_departure_h"].values
            end = (h["planned_departure_h"] + h["est_duration_h"]).values
            assert all(start[i] >= end[i - 1] - 1e-6 for i in range(1, len(h)))


def test_changed_flag_consistent():
    _, _, tours = gen.generate(days=20, seed=2)
    assert (tours["changed"] == (tours["client_truck"] != tours["final_truck"])).all()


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
