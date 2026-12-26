"""Merenje agenta nad evaluation/eval_set.json (Ollama mora da radi; traje dugo).

Pokretanje:
  python evaluation/run_eval.py --label osnovna --runs 2
Rezultati: evaluation/results/<label>/results.json i summary.md
"""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent import agent as agent_module
from agent.history import history_format
from evaluation import graders
from prep.rag_search import setting

EVAL_SET = ROOT / "evaluation" / "eval_set.json"
RESULTS_DIR = ROOT / "evaluation" / "results"
GRADES = ("accuracy", "expected_tool", "not_found", "step_limit", "serbian")


def run_question(item, session_id):
    """Jedno pitanje; ne menja agenta, samo zadrzi napravljeni objekat da procita njegove korake."""
    built = []
    original = agent_module.build_agent

    def capture(*args, **kwargs):
        built.append(original(*args, **kwargs))
        return built[-1]

    agent_module.build_agent = capture
    try:
        result = agent_module.ask(item["question"], session_id=session_id)
    except Exception as error:   # jedno pitanje ne sme da prekine merenje
        result = {"answer": f"Greška: {error}", "steps": 0, "duration_s": 0.0}
    finally:
        agent_module.build_agent = original

    steps = built[-1].memory.steps if built else []
    tools = [call.name for step in steps for call in (getattr(step, "tool_calls", None) or [])
             if call.name != "final_answer"]
    errors = [type(step.error).__name__ for step in steps if getattr(step, "error", None) is not None]
    return {**result, "tools": tools, "step_errors": errors, "error": graders.is_error(result["answer"]),
            "grades": graders.grade(item, result["answer"], tools, steps)}


def context_length():
    """Duzina konteksta ucitanog modela (za zapis uz rezultate); None ako se ne moze procitati."""
    try:
        import ollama

        model = setting("LLM_MODEL", agent_module.DEFAULT_MODEL)
        loaded = ollama.Client(host=setting("OLLAMA_HOST"), timeout=5).ps().models
        return next((m.context_length for m in loaded if m.model == model), None)
    except Exception:
        return None


def _share(records, grade):
    values = [r["grades"][grade] for r in records if r["grades"][grade] is not None]
    return f"{sum(values)}/{len(values)}" if values else "-"


def _mean(values):
    return f"{sum(values) / len(values):.1f}" if values else "-"


def summary(data, items):
    """Zbirna tabela u Markdown-u: po pitanju i ukupno."""
    config = data["config"]
    lines = [f"# Merenje: {config['label']}", "",
             ", ".join(f"{key}: {value}" for key, value in config.items() if key != "label"), "",
             "| pitanje | tačno | očekivani alat | nije pronađeno | limit koraka | na srpskom | greške | koraka | s |",
             "|---|---|---|---|---|---|---|---|---|"]
    groups = [(item["id"], [r for r in data["records"] if r["id"] == item["id"]]) for item in items]
    for name, records in [*groups, ("**ukupno**", data["records"])]:
        if not records:
            continue
        cells = [name, *(_share(records, g) for g in GRADES), str(sum(r["error"] for r in records)),
                 _mean([r["steps"] for r in records]), _mean([r["duration_s"] for r in records])]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def evaluate(label, runs, results_dir=RESULTS_DIR, items=None):
    """Izvrsava merenje i posle svakog pitanja upisuje fajlove; postojeci label se ne prepisuje."""
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", label):
        raise ValueError("label sme da sadrži samo slova, cifre, _, - i tačku")
    if runs < 1:
        raise ValueError("broj ponavljanja mora biti bar 1")
    items = items or json.loads(EVAL_SET.read_text(encoding="utf-8"))
    history = history_format()          # pogresna vrednost prekida pre nego sto nastane folder
    final_instructions = agent_module.final_instructions_enabled()
    out = Path(results_dir) / label
    try:
        out.mkdir(parents=True)
    except FileExistsError:
        raise ValueError(f"rezultati za label '{label}' već postoje ({out}); izaberite drugi naziv") from None

    data = {"config": {"label": label, "started": datetime.now().isoformat(timespec="seconds"), "runs": runs,
                       "model": setting("LLM_MODEL", agent_module.DEFAULT_MODEL),
                       "agent": agent_module.DEFAULT_AGENT_TYPE, "max_steps": agent_module.MAX_STEPS,
                       "planning_interval": agent_module.PLANNING_INTERVAL,
                       "temperature": agent_module.TEMPERATURE, "history_format": history,
                       "final_instructions": final_instructions,
                       "reasoning_effort": agent_module.reasoning_effort(),
                       "context_length": None},
            "records": []}
    for run in range(1, runs + 1):
        for item in items:
            record = {"id": item["id"], "run": run, "question": item["question"],
                      **run_question(item, f"eval-{label}-{run}")}
            data["records"].append(record)
            data["config"]["context_length"] = data["config"]["context_length"] or context_length()
            (out / "results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            (out / "summary.md").write_text(summary(data, items), encoding="utf-8")
            print(f"[{run}/{runs}] {item['id']}: tačno={record['grades']['accuracy']} koraka={record['steps']} "
                  f"trajanje={record['duration_s']} s", flush=True)
    return out


def main():
    parser = argparse.ArgumentParser(description="Merenje agenta nad evaluacionim skupom.")
    parser.add_argument("--label", required=True, help="naziv merenja, npr. osnovna")
    parser.add_argument("--runs", type=int, default=2)
    args = parser.parse_args()
    try:
        out = evaluate(args.label, args.runs)
    except ValueError as error:
        sys.exit(str(error))
    print("\n" + (out / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
