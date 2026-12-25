"""Testovi alata i povezivanja agenta, bez Ollame: privremena baza, lazni RAG i lazni model."""
import sqlite3
from datetime import date

import pytest
from pyspark.sql import functions as F
from pyspark.sql.types import StructField, StructType
from smolagents import ChatMessage, MessageRole, Model
from smolagents.models import ChatMessageToolCall, ChatMessageToolCallFunction

from agent import agent, tools
from pipelines import ranking
from pipelines.io import TOUR_TYPES, TRUCK_TYPES

TRUCKS = [("T01", "FLAT1", 12, 7000.0), ("T02", "FLAT2", 14, 9000.0), ("T03", "FLAT3", 16, 11000.0),
          ("T04", "FLAT1", 12, 7000.0), ("T05", "FLAT2", 14, 9000.0), ("T06", "FLAT3", 16, 11000.0)]
KM = {"T01": 900.0, "T02": 100.0, "T03": 50.0, "T04": 200.0, "T05": 700.0, "T06": 800.0}


def make_db(path, km=KM, synthetic=True):
    note = "-- SINTETICKI PODACI" if synthetic else "-- podaci"
    con = sqlite3.connect(path)
    con.execute(f"CREATE TABLE trucks (\n {note}\n truck_id TEXT PRIMARY KEY, truck_type TEXT,"
                " pallet_spots INTEGER, capacity_kg REAL)")
    con.execute("CREATE TABLE truck_km_month (truck_id TEXT, month TEXT, total_km REAL)")
    con.execute("CREATE TABLE tours_daily (date TEXT, n_tours INTEGER)")
    con.executemany("INSERT INTO trucks VALUES (?, ?, ?, ?)", TRUCKS)
    con.executemany("INSERT INTO truck_km_month VALUES (?, ?, ?)",
                    [(t, "2024-01", v) for t, v in km.items()] + [(t, "2023-12", 1.0) for t in km])
    con.executemany("INSERT INTO tours_daily VALUES (?, ?)", [("2024-01-02", 3), ("2024-01-03", 4)])
    con.commit()
    con.close()
    return path


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    path = make_db(tmp_path / "agent.sqlite")
    monkeypatch.setenv("AGENT_DB_PATH", str(path))
    return path


def ranked(output):
    """Sifre kamiona redom iz izlaza rank_candidates."""
    return [line.split()[1].rstrip(":") for line in output.splitlines() if line[:1].isdigit()]


def test_tools_are_described_for_the_model():
    assert [t.name for t in tools.TOOLS] == ["describe_schema", "sql_query", "search_docs", "truck_info",
                                             "feasible_trucks", "rank_candidates"]
    assert all(t.description and all(i["description"] for i in t.inputs.values()) for t in tools.TOOLS)


def test_describe_schema():
    out = tools.describe_schema()
    assert "trucks(truck_id, truck_type, pallet_spots, capacity_kg)" in out
    assert "tours_daily(date, n_tours)" in out
    assert len(out) <= tools.MAX_CHARS and tools.SYNTHETIC_NOTE in out


def test_sql_query_table_and_limit():
    out = tools.sql_query("SELECT truck_id, pallet_spots FROM trucks ORDER BY truck_id LIMIT 2")
    assert out.splitlines()[:3] == ["truck_id | pallet_spots", "T01 | 12", "T02 | 14"]
    many = tools.sql_query("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 80) "
                           "SELECT i FROM n")
    assert "prvih 50 redova" in many and "\n50\n" in many and "\n51\n" not in many
    assert tools.sql_query("SELECT * FROM trucks WHERE truck_id = 'X'") == tools.NOT_FOUND
    assert len(tools.sql_query("SELECT printf('%5000s', 'x') AS a")) <= tools.MAX_CHARS


@pytest.mark.parametrize("sql", [
    "INSERT INTO trucks VALUES ('T99', 'FLAT1', 12, 1)",
    "DROP TABLE trucks",
    "ATTACH DATABASE 'x.sqlite' AS x",
    "WITH a AS (SELECT 1) DELETE FROM trucks",
    "SELECT 1; DROP TABLE trucks",
    "SELECT * FROM nema_tabele",
])
def test_sql_query_rejects(sql, db):
    assert tools.sql_query(sql).startswith("Greška")
    assert len(sqlite3.connect(db).execute("SELECT * FROM trucks").fetchall()) == len(TRUCKS)


def test_missing_database_is_an_error_text(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_DB_PATH", str(tmp_path / "nema.sqlite"))
    for out in (tools.describe_schema(), tools.sql_query("SELECT 1"), tools.truck_info("T01"),
                tools.feasible_trucks(10, 100), tools.rank_candidates(10, 100)):
        assert out.startswith("Greška")
    assert not (tmp_path / "nema.sqlite").exists()


def hit(file, score, text):
    return {"file": file, "title": file, "score": score, "text": text}


def fake_rag(monkeypatch, results):
    monkeypatch.setattr(tools.rag_search, "search", lambda query, k=4, **kwargs: results[:k])


def test_search_docs_empty(monkeypatch):
    fake_rag(monkeypatch, [])
    assert tools.search_docs("nešto") == "nije pronađeno"


def test_search_docs_not_found_document_first(monkeypatch):
    fake_rag(monkeypatch, [hit(tools.NOT_FOUND_DOC, 0.8, "Cena goriva ne postoji."), hit("a.md", 0.7, "drugo")])
    assert tools.search_docs("gorivo") == "nije pronađeno\nCena goriva ne postoji."


def test_search_docs_deduplicates_by_file(monkeypatch):
    fake_rag(monkeypatch, [hit("a.md", 0.9, "prvi a"), hit("a.md", 0.85, "drugi a"), hit("b.md", 0.8, "b"),
                           hit(tools.NOT_FOUND_DOC, 0.75, "n"), hit("d.md", 0.7, "d")])
    out = tools.search_docs("upit")
    assert out.count("[a.md") == 1 and "prvi a" in out and "drugi a" not in out
    assert out.count("sličnost") == 3 and "d.md" not in out


def test_search_docs_long_texts_and_errors(monkeypatch):
    fake_rag(monkeypatch, [hit(f"{i}.md", 0.9, "reč " * 600) for i in range(3)])
    out = tools.search_docs("upit")
    assert len(out) <= tools.MAX_CHARS and all(f"[{i}.md" in out for i in range(3))

    def fail(*args, **kwargs):
        raise tools.rag_search.RagError("Ollama nije dostupna")

    monkeypatch.setattr(tools.rag_search, "search", fail)
    assert tools.search_docs("upit") == "Greška: Ollama nije dostupna"


def test_truck_info():
    assert "T02: tip FLAT2, 14 paletnih mesta, nosivost 9000 kg" in tools.truck_info(" t02 ")
    for unknown in ("T99", "", "x' OR 1=1 --"):
        assert tools.truck_info(unknown) == tools.NOT_FOUND


def test_feasible_trucks():
    out = tools.feasible_trucks(13, 9900)
    assert "T01" not in out and "T04" not in out
    assert "T02: 14 mesta, 9000 kg, preko nosivosti 10.0% (meka granica)" in out
    assert "T03: 16 mesta, 11000 kg, u okviru nosivosti" in out
    assert "Nijedan kamion ne prima 17 paleta" in tools.feasible_trucks(17, 100)
    assert tools.feasible_trucks(0, 100).startswith("Greška")


def test_rank_candidates_output():
    out = tools.rank_candidates(10, 5000)
    assert ranked(out) == ["T04", "T01", "T02", "T05", "T03"]
    assert "200 km u 2024-01" in out and "dana sa turama 2" in out
    assert "dispečer potvrđuje" in out and "mesečni zbirovi" in out and tools.SYNTHETIC_NOTE in out
    assert "2023-12" in tools.rank_candidates(10, 5000, month="2023-12")
    assert tools.rank_candidates(10, 5000, month="2020-01").startswith(tools.NOT_FOUND)
    assert tools.rank_candidates(10, 5000, month="1' OR 1=1").startswith("Greška")
    assert "Nijedan kamion" in tools.rank_candidates(20, 5000)


def test_rank_candidates_matches_pipeline_rule(spark, tmp_path, monkeypatch):
    """Isti redosled kao m3_rule_fewest_spots_then_km nad istim kilometrima."""
    columns = ["shipment_id", "date", "dest_city", "pallets", "weight_kg", "planned_departure_h",
               "est_duration_h", "distance_km", "client_truck", "final_truck", "client_driver", "final_driver",
               "changed"]
    # prethodni dan: svaki kamion prelazi razlicit broj km; sledeceg dana stize tura sa 10 paleta
    km = {"T01": 300, "T02": 20, "T03": 10, "T04": 120, "T05": 400, "T06": 5}
    rows = [(i, date(2024, 1, 1), "Nis", 8, 3000.0, 8.0, 2.0, v, t, t, "D01", "D01", False)
            for i, (t, v) in enumerate(km.items(), 1)]
    rows.append((100, date(2024, 1, 2), "Nis", 10, 5000.0, 8.0, 2.0, 50, "T01", "T01", "D01", "D01", False))
    history = spark.createDataFrame(rows, StructType([StructField(c, TOUR_TYPES[c]) for c in columns]))
    fleet_columns = ["truck_id", "truck_type", "pallet_spots", "capacity_kg"]
    trucks = spark.createDataFrame(TRUCKS, StructType([StructField(c, TRUCK_TYPES[c]) for c in fleet_columns]))

    pairs, _ = ranking.candidate_pairs(history, trucks)
    candidates = ranking.add_candidate_features(pairs, history, len(TRUCKS)).where("shipment_id = 100")
    order = [F.col(c).asc() if up else F.col(c).desc() for c, up in ranking.RULES["fewest_spots_then_km"]]
    expected = [r["truck"] for r in candidates.orderBy(*order).collect()]

    path = make_db(tmp_path / "rule.sqlite", km={t: float(v) for t, v in km.items()})
    monkeypatch.setenv("AGENT_DB_PATH", str(path))
    assert ranked(tools.rank_candidates(10, 5000, month="2024-01")) == expected[:tools.TOP_CANDIDATES]


class FakeModel(Model):
    """Odmah vraca konacan odgovor; planiranje dobija isti tekst."""

    def generate(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
        call = ChatMessageToolCall(id="1", type="function",
                                   function=ChatMessageToolCallFunction(name="final_answer",
                                                                        arguments={"answer": "gotovo"}))
        return ChatMessage(role=MessageRole.ASSISTANT, content="<code>\nfinal_answer('gotovo')\n</code>",
                           tool_calls=[call] if tools_to_call_from else None)


@pytest.mark.parametrize("agent_type", agent.AGENT_TYPES)
def test_ask_with_fake_model(agent_type, monkeypatch):
    monkeypatch.setattr(agent, "_build_model", lambda: FakeModel(model_id="lazni"))
    built = agent.build_agent(agent_type)
    assert set(built.tools) == {t.name for t in tools.TOOLS} | {"final_answer"}
    assert (built.max_steps, built.planning_interval) == (agent.MAX_STEPS, agent.PLANNING_INTERVAL)
    result = agent.ask("pitanje", session_id="s1", agent_type=agent_type)
    assert (result["answer"], result["steps"]) == ("gotovo", 1)
    assert result["duration_s"] >= 0


def test_ask_reports_model_error(monkeypatch):
    class Broken(Model):
        def generate(self, *args, **kwargs):
            raise ConnectionError("veza odbijena")

    monkeypatch.setattr(agent, "_build_model", lambda: Broken(model_id="lazni"))
    assert agent.ask("pitanje")["answer"].startswith("Greška")


def test_model_uses_local_ollama_endpoint(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://localhost:11434/")
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:3b")
    model = agent._build_model()
    assert str(model.client.base_url) == "http://localhost:11434/v1/"
    assert model.model_id == "qwen2.5:3b"
