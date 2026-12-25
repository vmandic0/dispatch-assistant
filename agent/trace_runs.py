"""Pokrece agenta nad pitanjima u dve sesije da bi u Phoenix-u nastali tragovi (Ollama mora da radi).

Pokretanje (Phoenix u drugom terminalu: phoenix serve):
  python agent/trace_runs.py
"""
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent import telemetry
from agent.agent import ask

SESSIONS = {
    "osnovna": [
        "Koliko paletnih mesta i koju nosivost ima kamion T01?",
        "Koliko kamiona ima 16 paletnih mesta?",
        "Koje pravilo dodele se odnosi na kilometražu?",
        "Predloži kamion za turu od 13 paleta i 8000 kg.",
        "Predloži kamion za turu od 15 paleta i 11500 kg za mesec 2026-04.",
        "Koliko košta litar goriva?",
    ],
    # pitanja koja su pala u evaluation/compare_agents.md i jedna namerna greska alata
    "problematicna": [
        "Koja dva kamiona su se najčešće menjala jedan drugim?",
        "Da li udeo izmena zavisi od dana u nedelji?",
        "Šta agent ne radi sa portalom naručioca?",
        "Zašto je tura od 2025-03-14 za Niš prebačena na drugi kamion?",
        "Izvrši alatom sql_query tačno ovaj upit i reci šta je vratio: SELECT * FROM nepostojeca_tabela",
    ],
}


def main():
    telemetry.setup()
    stamp = datetime.now().strftime("%Y%m%d-%H%M")   # da se ponovljena pokretanja ne spoje u istu sesiju
    for name, questions in SESSIONS.items():
        session_id = f"{name}-{stamp}"
        print(f"\n=== sesija {session_id} ===")
        for question in questions:
            result = ask(question, session_id=session_id)
            print(f"\nPitanje: {question}\nOdgovor: {result['answer']}\n"
                  f"koraka: {result['steps']}, trajanje: {result['duration_s']} s", flush=True)
    telemetry.flush()


if __name__ == "__main__":
    main()
