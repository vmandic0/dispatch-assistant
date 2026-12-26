"""Eksperiment 2: uputstva u zavrsnom odgovoru posle limita koraka (bez Ollame)."""
import json

import pytest
from smolagents import ChatMessage, MessageRole, Model

from agent import agent
from evaluation import run_eval


class NoToolModel(Model):
    """Nikad ne pozove alat; pamti poruke zavrsnog odgovora i ostalih poziva."""

    def __init__(self):
        super().__init__(model_id="lazni")
        self.final, self.other = [], []

    def generate(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
        # zavrsni odgovor je jedini poziv bez alata i bez stop sekvenci
        (self.final if tools_to_call_from is None and stop_sequences is None else self.other).append(messages)
        return ChatMessage(role=MessageRole.ASSISTANT, content="ne znam")


def text(message):
    return "".join(part["text"] for part in message.content)


def run(monkeypatch, value, history=None):
    for name, setting in (("FINAL_INSTRUCTIONS", value), ("HISTORY_FORMAT", history)):
        if setting is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, setting)
    model = NoToolModel()
    monkeypatch.setattr(agent, "_build_model", lambda: model)
    built = agent.build_agent()
    assert built.run("pitanje") == "ne znam"
    assert len(model.final) == 1
    return built, model


def test_zero_leaves_final_answer_without_instructions(monkeypatch):
    built, model = run(monkeypatch, "0")
    first = text(model.final[0][0])
    assert first.startswith("An agent tried to answer") and agent.INSTRUCTIONS not in first


@pytest.mark.parametrize("value", [None, "", "1"])
@pytest.mark.parametrize("history", ["calling_tools", "json"])
def test_final_answer_gets_instructions(monkeypatch, history, value):
    _, base = run(monkeypatch, "0", history)
    built, model = run(monkeypatch, value, history)
    first, original = text(model.final[0][0]), text(base.final[0][0])
    assert first == f"{agent.INSTRUCTIONS}\n\n{original}"
    # ostale poruke zavrsnog odgovora i svi pozivi pre njega su isti
    assert [text(m) for m in model.final[0][1:]] == [text(m) for m in base.final[0][1:]]
    assert [text(call[0]) for call in model.other] == [text(call[0]) for call in base.other]


def test_shared_templates_are_not_changed(monkeypatch):
    run(monkeypatch, "1")
    built, model = run(monkeypatch, "0")
    assert agent.INSTRUCTIONS not in text(model.final[0][0])


def test_invalid_value(monkeypatch, tmp_path):
    monkeypatch.setenv("FINAL_INSTRUCTIONS", "da")
    with pytest.raises(ValueError, match="FINAL_INSTRUCTIONS"):
        run_eval.evaluate("x", 1, tmp_path)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(("value", "expected"), [(None, True), ("0", False)])
def test_config_records_final_instructions(monkeypatch, tmp_path, value, expected):
    if value:
        monkeypatch.setenv("FINAL_INSTRUCTIONS", value)
    else:
        monkeypatch.delenv("FINAL_INSTRUCTIONS", raising=False)
    monkeypatch.setattr(run_eval, "context_length", lambda: None)
    monkeypatch.setattr(agent, "ask", lambda question, session_id=None: {"answer": "x", "steps": 1, "duration_s": 0})
    item = {"id": "a", "question": "q", "answerable": False, "expected_tools": ["search_docs"]}
    out = run_eval.evaluate("m", 1, tmp_path, [item])
    assert json.loads((out / "results.json").read_text(encoding="utf-8"))["config"]["final_instructions"] is expected
