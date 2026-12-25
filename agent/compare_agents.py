"""Poredi ToolCallingAgent i CodeAgent na istim pitanjima (Ollama mora da radi; traje dugo).

Pokretanje:
  python agent/compare_agents.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.agent import AGENT_TYPES, ask

ANSWER_CHARS = 160

# 6 sa odgovorom iz baze ili dokumenata, 2 predloga dodele, 2 bez odgovora
QUESTIONS = [
    "Koliko paletnih mesta i koju nosivost ima kamion T01?",
    "Koliko kamiona ima 16 paletnih mesta?",
    "Koja dva kamiona su se najčešće menjala jedan drugim?",
    "Da li udeo izmena zavisi od dana u nedelji?",
    "Koje pravilo dodele se odnosi na kilometražu?",
    "Šta agent ne radi sa portalom naručioca?",
    "Predloži kamion za turu od 13 paleta i 8000 kg.",
    "Predloži kamion za turu od 15 paleta i 11500 kg za mesec 2026-04.",
    "Koliko košta litar goriva?",
    "Zašto je tura od 2025-03-14 za Niš prebačena na drugi kamion?",
]


def shorten(text, limit=ANSWER_CHARS):
    """Jedan red, bez znaka | koji bi pokvario tabelu."""
    text = " ".join(str(text).split()).replace("|", "/")
    return text if len(text) <= limit else text[:limit - 1] + "…"


def main():
    print("| pitanje | tip agenta | odgovor | koraka | trajanje (s) |")
    print("|---|---|---|---|---|")
    for question in QUESTIONS:
        for agent_type in AGENT_TYPES:
            result = ask(question, agent_type=agent_type)
            print(f"| {question} | {agent_type} | {shorten(result['answer'])} | {result['steps']} "
                  f"| {result['duration_s']} |", flush=True)


if __name__ == "__main__":
    main()
