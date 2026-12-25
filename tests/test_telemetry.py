"""Testovi telemetrije bez Ollame i bez Phoenix servera: spanovi se hvataju u memoriji."""
import pytest
from openinference.instrumentation.smolagents import SmolagentsInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode
from smolagents import ChatMessage, MessageRole, Model
from smolagents.models import ChatMessageToolCall, ChatMessageToolCallFunction

from agent import agent, telemetry, tools, trace_runs


@pytest.fixture
def spans():
    """Prava instrumentacija, ali sa izvozom u memoriju."""
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    instrumentor = SmolagentsInstrumentor()
    instrumentor.instrument(tracer_provider=provider)
    yield exporter.get_finished_spans
    instrumentor.uninstrument()


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    import sqlite3
    path = tmp_path / "t.sqlite"
    with sqlite3.connect(path) as con:
        con.execute("CREATE TABLE trucks (truck_id TEXT)")
    monkeypatch.setenv("AGENT_DB_PATH", str(path))


class ScriptedModel(Model):
    """Prvo zove sql_query nad nepostojecom tabelom, zatim daje odgovor."""

    calls = 0

    def generate(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
        if not tools_to_call_from:   # planiranje
            return ChatMessage(role=MessageRole.ASSISTANT, content="plan")
        self.calls += 1
        name, arguments = (("sql_query", {"sql": "SELECT * FROM nepostojeca_tabela"}) if self.calls == 1
                           else ("final_answer", {"answer": "gotovo"}))
        function = ChatMessageToolCallFunction(name=name, arguments=arguments)
        return ChatMessage(role=MessageRole.ASSISTANT, content="",
                           tool_calls=[ChatMessageToolCall(id=str(self.calls), type="function", function=function)])


def tool_span(spans, name):
    return next(s for s in spans if s.attributes.get("tool.name") == name)


def test_session_id_and_error_status(spans, monkeypatch):
    monkeypatch.setattr(agent, "_build_model", lambda: ScriptedModel(model_id="lazni"))
    assert agent.ask("pitanje", session_id="sesija-1")["answer"] == "gotovo"

    finished = spans()
    assert {s.attributes["openinference.span.kind"] for s in finished} >= {"AGENT", "CHAIN", "TOOL"}
    assert all(s.attributes.get("session.id") == "sesija-1" for s in finished)
    failed = tool_span(finished, "sql_query")
    assert failed.status.status_code is StatusCode.ERROR
    assert failed.status.description.startswith("Greška")
    assert failed.attributes["output.value"].startswith("Greška")   # ponasanje alata je isto
    assert tool_span(finished, "final_answer").status.status_code is StatusCode.OK


def test_successful_and_not_found_tools_stay_ok(spans):
    tools.sql_query("SELECT * FROM trucks")   # prazna tabela: "nije pronađeno" nije greska
    assert [s.status.status_code for s in spans()] == [StatusCode.OK]


def test_without_session_id(spans, monkeypatch):
    monkeypatch.setattr(agent, "_build_model", lambda: ScriptedModel(model_id="lazni"))
    agent.ask("pitanje")
    assert not any("session.id" in s.attributes for s in spans())


def test_tool_error_without_instrumentation_is_plain_text():
    assert tools.sql_query("DROP TABLE trucks").startswith("Greška")


def test_setup_without_phoenix(monkeypatch, capsys):
    monkeypatch.setattr(telemetry, "_provider", None)
    for endpoint in ("http://127.0.0.1:1", "http://localhost:PORT"):
        monkeypatch.setenv("PHOENIX_COLLECTOR_ENDPOINT", endpoint)
        assert telemetry.setup() is False
    assert "Phoenix ne radi" in capsys.readouterr().err
    telemetry.flush()


def test_setup_failure_does_not_stop_agent(monkeypatch, capsys):
    import phoenix.otel

    def broken(**kwargs):
        raise RuntimeError("kvar")

    monkeypatch.setattr(telemetry, "_provider", None)
    monkeypatch.setattr(telemetry, "_reachable", lambda base: True)
    monkeypatch.setattr(phoenix.otel, "register", broken)
    assert telemetry.setup() is False
    assert "kvar" in capsys.readouterr().err


def test_trace_questions():
    questions = [q for group in trace_runs.SESSIONS.values() for q in group]
    assert len(trace_runs.SESSIONS) == 2 and len(questions) >= 10
    assert any("nepostojeca_tabela" in q for q in questions)
