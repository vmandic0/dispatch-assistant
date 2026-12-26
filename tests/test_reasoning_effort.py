"""LLM_REASONING_EFFORT u zahtevima ka modelu; umesto Ollame radi mali lokalni HTTP server koji ih belezi."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agent import agent
from evaluation import run_eval

RESPONSE = {"id": "x", "object": "chat.completion", "created": 0, "model": "lazni",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "ne znam"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


@pytest.fixture
def server(monkeypatch):
    """Vraca listu tela primljenih zahteva."""
    bodies = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            bodies.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            data = json.dumps(RESPONSE).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setenv("OLLAMA_HOST", f"http://127.0.0.1:{httpd.server_port}")
    monkeypatch.setenv("LLM_MODEL", "lazni")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    for name in ("LLM_REASONING_EFFORT", "HISTORY_FORMAT", "FINAL_INSTRUCTIONS"):
        monkeypatch.delenv(name, raising=False)
    yield bodies
    httpd.shutdown()
    httpd.server_close()


def requests_of_one_run(bodies):
    """Model nikad ne zove alat, pa pokretanje ima planiranja, korake i zavrsni odgovor."""
    bodies.clear()
    assert agent.ask("pitanje")["answer"] == "ne znam"
    planning = [b for b in bodies if b.get("stop") == ["<end_plan>"]]
    steps = [b for b in bodies if "tools" in b]
    final = [b for b in bodies if "tools" not in b and "stop" not in b]
    assert planning and len(steps) == agent.MAX_STEPS and len(final) == 1
    return list(bodies)


def test_parameter_reaches_every_request(server, monkeypatch):
    monkeypatch.setenv("LLM_REASONING_EFFORT", "none")
    assert all(body["reasoning_effort"] == "none" for body in requests_of_one_run(server))


@pytest.mark.parametrize("unset", [None, ""])
def test_none_is_sent_by_default(server, monkeypatch, unset):
    if unset is not None:
        monkeypatch.setenv("LLM_REASONING_EFFORT", unset)
    assert all(body["reasoning_effort"] == "none" for body in requests_of_one_run(server))


def test_off_sends_no_parameter(server, monkeypatch):
    monkeypatch.setenv("LLM_REASONING_EFFORT", "none")
    with_effort = requests_of_one_run(server)
    monkeypatch.setenv("LLM_REASONING_EFFORT", "off")
    without = requests_of_one_run(server)
    assert not any("reasoning_effort" in body for body in without)
    # sve ostalo je isto, poziv po poziv
    assert without == [{k: v for k, v in body.items() if k != "reasoning_effort"} for body in with_effort]


@pytest.mark.parametrize(("value", "expected"), [(None, "none"), ("low", "low"), ("off", None)])
def test_config_records_reasoning_effort(monkeypatch, tmp_path, value, expected):
    if value:
        monkeypatch.setenv("LLM_REASONING_EFFORT", value)
    else:
        monkeypatch.delenv("LLM_REASONING_EFFORT", raising=False)
    monkeypatch.setattr(run_eval, "context_length", lambda: None)
    monkeypatch.setattr(agent, "ask", lambda question, session_id=None: {"answer": "x", "steps": 1, "duration_s": 0})
    item = {"id": "a", "question": "q", "answerable": False, "expected_tools": ["search_docs"]}
    out = run_eval.evaluate("m", 1, tmp_path, [item])
    assert json.loads((out / "results.json").read_text(encoding="utf-8"))["config"]["reasoning_effort"] == expected
