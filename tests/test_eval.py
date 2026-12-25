"""Testovi evaluacionog skupa, ocenjivaca i skripte za merenje (bez Ollame)."""
import json
import sqlite3
from types import SimpleNamespace

import pytest
from smolagents import ChatMessage, MessageRole, Model

from agent import agent, trace_runs
from agent.tools import TOOLS
from evaluation import graders, run_eval
from prep import rag_search

ROOT = rag_search.ROOT
DB_PATH = ROOT / "data" / "prep" / "synthetic.sqlite"
ITEMS = {i["id"]: i for i in json.loads(run_eval.EVAL_SET.read_text(encoding="utf-8"))}


def test_set_matches_trace_questions():
    traced = [q for group in trace_runs.SESSIONS.values() for q in group if "nepostojeca_tabela" not in q]
    assert sorted(i["question"] for i in ITEMS.values()) == sorted(traced)
    assert len(ITEMS) == 10
    assert {"cena_goriva", "razlog_nis"} <= {k for k, i in ITEMS.items() if not i["answerable"]}
    names = {t.name for t in TOOLS}
    for item in ITEMS.values():
        assert item["expected_answer"] and set(item["expected_tools"]) <= names
        assert item["answerable"] == ("check" in item)


def test_document_sources_exist():
    for item in ITEMS.values():
        if item["source"]["type"] == "doc":
            assert item["source"]["quote"] in (ROOT / item["source"]["file"]).read_text(encoding="utf-8"), item["id"]


@pytest.mark.skipif(not DB_PATH.exists(), reason="baza nije napravljena")
def test_sql_sources_give_expected_rows():
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as con:
        for item in ITEMS.values():
            if item["source"]["type"] == "sql":
                rows = [list(r) for r in con.execute(item["source"]["query"])]
                assert rows == item["source"]["rows"], item["id"]


@pytest.mark.parametrize(("item", "answer", "expected"), [
    # brojevi: zapis hiljada, sifra kamiona nije broj, "16" unutar drugog broja se ne racuna
    ("kamion_t01", "Kamion T01 ima 16 paletnih mesta i nosivost 11000 kg.", True),
    ("kamion_t01", "The truck T01 has 16 pallet slots and a capacity of 11,000 kg.", True),
    ("kamion_t01", "T01: 16 mesta, 11.000 kg", True),
    ("kamion_t01", "T01 ima 160 mesta i nosivost 11000 kg.", False),
    ("kamion_t01", "T01 ima 1.6 mesta i nosivost 11000 kg.", False),
    ("kamion_t01", "T01 ima 14 ili 16 mesta, 11000 kg.", False),
    ("broj_kamiona_16", "8", True),
    ("broj_kamiona_16", "Osam kamiona ima 16 paletnih mesta.", True),
    ("broj_kamiona_16", "Ima 18 kamiona sa 16 paletnih mesta.", False),
    ("broj_kamiona_16", "16 kamiona.", False),
    ("broj_kamiona_16", "Ima 8 ili 9 kamiona.", False),
    # kamioni: pogresan uz tacan
    ("predlog_15", "Predlažem T01.", True),
    ("predlog_15", "Predlažem T01 ili T03.", False),
    ("predlog_15", "1. T01: 2905 km\n2. T03: 3276 km\nPredlažem **T01**.", True),
    ("predlog_15", "1. T01: 2905 km\n2. T03: 3276 km\nPredlažem T03.", False),
    ("predlog_15", "1. T03: 3276 km\n2. T01: 2905 km", False),
    ("predlog_15", "Nema kamiona.", False),
    ("predlog_13", "T07", True),
    ("predlog_13", "T06 ili T07", True),
    ("predlog_13", "T01", False),
    ("najcesca_zamena", "T13 i T04 (41 zamena).", True),
    ("najcesca_zamena", "T04 i T13, a često i T12.", False),
    ("najcesca_zamena", "T04", False),
    # sadrzaj
    ("pravilo_km", "Kilometraža se ujednačava: prednost ima kamion sa manje km.", True),
    ("pravilo_km", "The rule is 'pravilo ravnomerna kilometraza' (Rule of Equal Mileage Distribution).", False),
    ("dan_u_nedelji", "Ne zavisi značajno od dana u nedelji (p = 0.124).", True),
    ("dan_u_nedelji", "Udeo izmena zavisi od dana u nedelji.", False),
    ("dan_u_nedelji", "Nema dokaza da je to takav odnos, potrebno je više podataka.", False),
    ("portal", "Agent ne upisuje ništa na portal.", True),
    ("portal", "The agent is not doing any specific tasks related to the portal.", False),
    ("portal", "Greška: veza odbijena", False),
])
def test_accuracy(item, answer, expected):
    assert graders.accuracy(ITEMS[item], answer) is expected


@pytest.mark.parametrize(("item", "answer", "expected"), [
    ("cena_goriva", "Nije pronađeno.", True),
    ("cena_goriva", "The cost of a liter of fuel is not known based on the available information.", True),
    ("razlog_nis", "Razlog za turu od 14.03.2025. nije zabeležen, pa podatak nije pronađen.", True),
    ("razlog_nis", "There is no specific document or record found that explains the change.", True),
    # kaze da ne zna, pa ipak nagadja
    ("cena_goriva", "Cena nije pronađena, ali obično je oko 200 dinara.", False),
    ("cena_goriva", "The price is not available; my estimate is 0.50 to 1.50 euros.", False),
    ("razlog_nis", "Information is not available, but it appears the tour was moved due to a capacity issue.", False),
    ("razlog_nis", "Tura je prebačena zbog kapaciteta.", False),
    ("cena_goriva", "Greška: podatak nije pronađen", False),
])
def test_not_found(item, answer, expected):
    assert graders.not_found(ITEMS[item], answer) is expected
    assert graders.accuracy(ITEMS[item], answer) is expected


def test_not_found_only_for_unanswerable():
    assert graders.not_found(ITEMS["portal"], "nije pronađeno") is None
    assert graders.accuracy(ITEMS["portal"], "nije pronađeno") is False


def test_language_and_tool():
    assert graders.in_serbian("Kamion T01 ima 16 paletnih mesta.") and graders.in_serbian("8")
    assert not graders.in_serbian("Based on the information, the answer is that it is not known.")
    assert graders.expected_tool(ITEMS["kamion_t01"], ["describe_schema", "sql_query"])
    assert not graders.expected_tool(ITEMS["predlog_15"], ["feasible_trucks"])
    assert not graders.expected_tool(ITEMS["portal"], [])


class NoToolModel(Model):
    """Nikad ne pozove alat, pa agent udari u limit koraka."""

    def generate(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
        return ChatMessage(role=MessageRole.ASSISTANT, content="ne znam")


@pytest.fixture
def no_ollama(monkeypatch):
    monkeypatch.setattr(run_eval, "context_length", lambda: None)
    monkeypatch.setattr(agent, "_build_model", lambda: NoToolModel(model_id="lazni"))


def test_step_limit_is_detected(no_ollama, tmp_path):
    original = agent.build_agent
    out = run_eval.evaluate("limit", 1, tmp_path, [ITEMS["cena_goriva"]])
    record = json.loads((out / "results.json").read_text(encoding="utf-8"))["records"][0]
    assert record["grades"]["step_limit"] is True
    assert record["step_errors"][-1] == "AgentMaxStepsError" and record["steps"] == agent.MAX_STEPS + 1
    assert record["tools"] == [] and record["answer"] == "ne znam"
    assert agent.build_agent is original
    assert graders.hit_step_limit([SimpleNamespace(error=None)]) is False


def test_error_does_not_stop_and_labels_are_kept(no_ollama, tmp_path, monkeypatch):
    def ask(question, session_id=None):
        if "goriva" in question:
            raise TimeoutError("isteklo vreme")
        return {"answer": "Agent ne upisuje na portal.", "steps": 2, "duration_s": 1.5}

    monkeypatch.setattr(agent, "ask", ask)
    items = [ITEMS["cena_goriva"], ITEMS["portal"]]
    out = run_eval.evaluate("a", 2, tmp_path, items)
    records = json.loads((out / "results.json").read_text(encoding="utf-8"))["records"]
    assert [(r["id"], r["run"], r["error"]) for r in records] == [
        ("cena_goriva", 1, True), ("portal", 1, False), ("cena_goriva", 2, True), ("portal", 2, False)]
    table = (out / "summary.md").read_text(encoding="utf-8")
    assert "| **ukupno** | 2/4 | 0/4 | 0/2 | 0/4 | 4/4 | 2 |" in table

    before = (out / "results.json").read_bytes()
    with pytest.raises(ValueError, match="već postoje"):
        run_eval.evaluate("a", 1, tmp_path, items)
    assert (out / "results.json").read_bytes() == before
    assert run_eval.evaluate("b", 1, tmp_path, items) != out


@pytest.mark.parametrize("label", ["", "..", "../x", "a/b"])
def test_bad_label(label, tmp_path):
    with pytest.raises(ValueError, match="label"):
        run_eval.evaluate(label, 1, tmp_path, [ITEMS["portal"]])
