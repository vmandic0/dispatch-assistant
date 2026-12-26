"""Dijagnostika praznih odgovora u ToolCallingAgent koracima (ne menja ponasanje agenta).

Hipoteza: istorija poziva alata pocinje sa "Calling tools:", sto je ujedno i stop sekvenca, pa model pocne
isto i bude presecen pre prvog vidljivog znaka.

Skripta hvata zahtev posle kog je stigao prazan odgovor i salje ga ponovo, sa i bez stop sekvenci.

Pokretanje (Ollama mora da radi):
  HISTORY_FORMAT=calling_tools LLM_MODEL=qwen2.5:3b LLM_REASONING_EFFORT=off FINAL_INSTRUCTIONS=0 \
    python agent/diagnose_empty.py
(bez tih promenljivih vaze podrazumevana podesavanja, pa se nalaz ne ponavlja)
"""
import argparse
import copy
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.agent import build_agent

QUESTION = "Koliko košta litar goriva?"
REPEATS = 3
MAX_RUNS = 5   # koliko puta pokrenuti agenta dok se ne pojavi prazan odgovor


class Captured(Exception):
    """Prekida pokretanje agenta cim je prazan odgovor uhvacen."""


def is_empty(response):
    """Prazan: nema ni teksta ni poziva alata."""
    message = response.choices[0].message
    return not (message.content or "").strip() and not message.tool_calls


def describe(response):
    choice = response.choices[0]
    calls = [(c.function.name, c.function.arguments) for c in choice.message.tool_calls or []]
    return (f"finish_reason={choice.finish_reason} completion_tokens={response.usage.completion_tokens} "
            f"prompt_tokens={response.usage.prompt_tokens}\n      content={choice.message.content!r}\n"
            f"      tool_calls={calls}")


def capture(question, max_runs):
    """Vraca (zahtev, odgovor) prvog praznog odgovora u koraku sa alatima, ili None."""
    for run in range(1, max_runs + 1):
        agent = build_agent("tool_calling")
        completions = agent.model.client.chat.completions
        original = completions.create
        found = []

        def spy(original=original, found=found, **kwargs):
            request = copy.deepcopy(kwargs)
            kind = "korak" if "tools" in request else "planiranje"
            started = time.monotonic()
            try:
                response = original(**kwargs)
            except Exception as error:
                print(f"  {kind}: {type(error).__name__} posle {time.monotonic() - started:.0f} s", flush=True)
                raise
            choice = response.choices[0]
            print(f"  {kind}: {time.monotonic() - started:.0f} s, finish={choice.finish_reason}, "
                  f"tokena={response.usage.completion_tokens}, content={(choice.message.content or '')[:60]!r}, "
                  f"alati={[c.function.name for c in choice.message.tool_calls or []]}", flush=True)
            if "tools" in request and is_empty(response):   # planiranje nema alate
                found.append((request, response))
                raise Captured
            return response

        completions.create = spy
        print(f"pokretanje {run}/{max_runs} ...", flush=True)
        try:
            agent.run(question)
        except Exception as error:   # prekid jednog pokretanja (npr. istek vremena) ne prekida dijagnostiku
            if not found:
                print(f"  pokretanje prekinuto: {type(error).__name__}", flush=True)
        if found:
            return found[0]
    return None


def history_text(request):
    """Tekst asistentskih poruka iz istorije (tu se vidi format poziva alata)."""
    for message in request["messages"]:
        if str(message["role"]).endswith("assistant"):
            content = message["content"]
            yield content if isinstance(content, str) else " ".join(p.get("text", "") for p in content)


def main():
    parser = argparse.ArgumentParser(description="Dijagnostika praznih odgovora modela.")
    parser.add_argument("--question", default=QUESTION)
    parser.add_argument("--max-runs", type=int, default=MAX_RUNS)
    args = parser.parse_args()

    captured = capture(args.question, args.max_runs)
    if captured is None:
        sys.exit(f"Prazan odgovor se nije pojavio u {args.max_runs} pokretanja; hipoteza nije proverena.")
    request, response = captured

    print(f"\nPrvi prazan odgovor:\n  {describe(response)}")
    print(f"  stop={request.get('stop')}  poruka u zahtevu: {len(request['messages'])}")
    for text in history_text(request):
        print(f"  asistent u istoriji: {text[:200]!r}")

    client = build_agent("tool_calling").model.client
    empty = {}
    for label, payload in (("sa stop", request),
                           ("bez stop", {k: v for k, v in request.items() if k != "stop"})):
        print(f"\n--- {label} ---")
        empty[label] = 0
        for i in range(1, REPEATS + 1):
            again = client.chat.completions.create(**payload)
            empty[label] += is_empty(again)
            print(f"  {i}. {describe(again)}", flush=True)

    print(f"\nPraznih odgovora: sa stop {empty['sa stop']}/{REPEATS}, bez stop {empty['bez stop']}/{REPEATS}")


if __name__ == "__main__":
    main()
