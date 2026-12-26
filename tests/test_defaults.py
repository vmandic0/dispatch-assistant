"""Podrazumevana konfiguracija i komande iz docs/evaluacija.md koje ponavljaju ranija merenja (bez Ollame)."""
import json
import re

import pytest

from agent import agent
from evaluation import run_eval
from prep import rag_search

NAMES = ("LLM_MODEL", "LLM_REASONING_EFFORT", "HISTORY_FORMAT", "FINAL_INSTRUCTIONS")
# merenja nastala pre neke promenljive nemaju to polje u config-u; tada je vazila stara vrednost
BEFORE = {"history_format": "calling_tools", "final_instructions": False, "reasoning_effort": None}
KEYS = ("model", *BEFORE)
DOC = (rag_search.ROOT / "docs" / "evaluacija.md").read_text(encoding="utf-8")
COMMANDS = {label: dict(pair.split("=", 1) for pair in env.split())
            for env, label in re.findall(r"^((?:[A-Z_]+=\S+ )+)python evaluation/run_eval\.py --label (\S+)", DOC, re.M)}


def stored_config(label):
    path = run_eval.RESULTS_DIR / label / "results.json"
    return {**BEFORE, **json.loads(path.read_text(encoding="utf-8"))["config"]}


def measured_config(monkeypatch, tmp_path, env, dotenv):
    for name in NAMES:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(rag_search, "_dotenv", lambda: dotenv)
    monkeypatch.setattr(run_eval, "context_length", lambda: None)
    monkeypatch.setattr(agent, "ask", lambda question, session_id=None: {"answer": "x", "steps": 1, "duration_s": 0})
    item = {"id": "a", "question": "q", "answerable": False, "expected_tools": ["search_docs"]}
    out = run_eval.evaluate("m", 1, tmp_path, [item])
    return json.loads((out / "results.json").read_text(encoding="utf-8"))["config"]


def test_defaults_match_model_qwen35(monkeypatch, tmp_path):
    config = measured_config(monkeypatch, tmp_path, {}, {})
    stored = stored_config("model_qwen35")
    for key in (*KEYS, "agent", "max_steps", "planning_interval", "temperature"):
        assert config[key] == stored[key], key


def test_every_measurement_has_a_command():
    assert set(COMMANDS) == {p.name for p in run_eval.RESULTS_DIR.iterdir() if p.is_dir()}


@pytest.mark.parametrize("label", sorted(COMMANDS))
def test_documented_command_repeats_measurement(monkeypatch, tmp_path, label):
    assert set(COMMANDS[label]) == set(NAMES)
    # .env sa drugim modelom ne sme da promeni rezultat komande
    config = measured_config(monkeypatch, tmp_path, COMMANDS[label], {"LLM_MODEL": "drugi"})
    stored = stored_config(label)
    assert {key: config[key] for key in KEYS} == {key: stored[key] for key in KEYS}
