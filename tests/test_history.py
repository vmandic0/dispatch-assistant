"""Zapis istorije poziva alata u oba rezima (bez Ollame).

Lazni model prvo pozove alat, a zatim prepise ono sto u istoriji vidi kao svoj prethodni potez; stop sekvence
se primenjuju na njegov tekst kao kod pravog servera.
"""
import json

import pytest
from smolagents import ActionStep, ChatMessage, MessageRole, Model, ToolCallingAgent
from smolagents.models import ChatMessageToolCall, ChatMessageToolCallFunction, remove_content_after_stop_sequences

from agent import agent, history
from evaluation import run_eval

CALL = {"name": "truck_info", "arguments": {"truck_id": "T99"}}
STOP = ["Observation:", "Calling tools:"]


def reply(content="", call=None):
    calls = [ChatMessageToolCall(id="1", type="function", function=ChatMessageToolCallFunction(**call))] if call else None
    return ChatMessage(role=MessageRole.ASSISTANT, content=content, tool_calls=calls)


class CopyingModel(Model):
    """1. korak: pravi poziv alata; 2: prepisan zapis iz istorije; 3: konacan odgovor."""

    def __init__(self):
        super().__init__(model_id="lazni")
        self.requests, self.copies = [], []

    def generate(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
        if not tools_to_call_from:
            return reply("plan")
        assert stop_sequences == STOP                       # stop sekvence su iste u oba rezima
        self.requests.append(messages)
        step = len(self.requests)
        if step == 1:
            return reply(call={"name": CALL["name"], "arguments": dict(CALL["arguments"])})
        if step == 2:
            past = [m for m in messages if m.role in (MessageRole.ASSISTANT, MessageRole.TOOL_CALL)][-1]
            self.copies.append(past.content[0]["text"].strip())
            return reply(remove_content_after_stop_sequences(self.copies[0], stop_sequences))
        return reply(call={"name": "final_answer", "arguments": {"answer": "gotovo"}})


def run(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("HISTORY_FORMAT", raising=False)
    else:
        monkeypatch.setenv("HISTORY_FORMAT", value)
    model = CopyingModel()
    monkeypatch.setattr(agent, "_build_model", lambda: model)
    built = agent.build_agent()
    assert built.run("pitanje") == "gotovo"
    return built, model


def action_steps(built):
    """Samo koraci akcije (u memoriji su i zadatak i planiranje)."""
    return [s for s in built.memory.steps if isinstance(s, ActionStep)]


def assistant_texts(messages):
    return [m.content[0]["text"] for m in messages if m.role in (MessageRole.ASSISTANT, MessageRole.TOOL_CALL)]


def test_calling_tools_is_smolagents_default(monkeypatch):
    value = "calling_tools"
    built, model = run(monkeypatch, value)
    assert type(built) is ToolCallingAgent
    assert assistant_texts(model.requests[1])[-1].startswith("Calling tools:\n[{'id': '1'")
    # prepisan zapis presece stop sekvenca: prazan odgovor i greska u citanju
    second = action_steps(built)[1]
    assert second.step_number == 2 and second.model_output == "" and type(second.error).__name__ == "AgentParsingError"


@pytest.mark.parametrize("value", [None, "", "json"])
def test_json_history_can_be_copied_by_model(monkeypatch, value):
    built, model = run(monkeypatch, value)
    assert json.loads(model.copies[0]) == CALL
    assert not any(stop in model.copies[0] for stop in STOP)
    # smolagents prepisani tekst cita kao poziv istog alata i izvrsava ga
    second = action_steps(built)[1]
    assert second.step_number == 2 and second.error is None
    assert [(c.name, c.arguments) for c in second.tool_calls] == [(CALL["name"], CALL["arguments"])]
    assert second.observations == "nije pronađeno" or second.observations.startswith("Greška")
    # tekst modela koji je sam poziv ne stoji u istoriji dvaput
    assert assistant_texts(model.requests[2])[-1].count('"truck_info"') == 1
    assert not any("Calling tools:" in text for text in assistant_texts(model.requests[2]))


@pytest.mark.parametrize("value", ["calling_tools", "json"])
def test_only_tool_call_messages_differ(monkeypatch, value):
    built, _ = run(monkeypatch, value)
    messages = built.write_memory_to_messages()
    base = ToolCallingAgent.write_memory_to_messages(built)
    others = [(m.role, m.content) for m in base if m.role not in (MessageRole.ASSISTANT, MessageRole.TOOL_CALL)]
    assert [(m.role, m.content) for m in messages
            if m.role not in (MessageRole.ASSISTANT, MessageRole.TOOL_CALL)] == others


def test_invalid_value(monkeypatch, tmp_path):
    monkeypatch.setenv("HISTORY_FORMAT", "jsno")
    with pytest.raises(ValueError, match="HISTORY_FORMAT"):
        history.history_format()
    with pytest.raises(ValueError, match="HISTORY_FORMAT"):
        run_eval.evaluate("x", 1, tmp_path)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(("value", "expected"), [(None, "json"), ("calling_tools", "calling_tools")])
def test_config_records_history_format(monkeypatch, tmp_path, value, expected):
    if value:
        monkeypatch.setenv("HISTORY_FORMAT", value)
    else:
        monkeypatch.delenv("HISTORY_FORMAT", raising=False)
    monkeypatch.setattr(run_eval, "context_length", lambda: None)
    monkeypatch.setattr(agent, "ask", lambda question, session_id=None: {"answer": "x", "steps": 1, "duration_s": 0})
    item = {"id": "a", "question": "q", "answerable": False, "expected_tools": ["search_docs"]}
    out = run_eval.evaluate("m", 1, tmp_path, [item])
    assert json.loads((out / "results.json").read_text(encoding="utf-8"))["config"]["history_format"] == expected
