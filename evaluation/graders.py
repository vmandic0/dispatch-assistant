"""Ocenjivaci odgovora agenta, samo pravila u kodu (bez LLM sudije). Ogranicenja su u docs/evaluacija.md."""
import re

TRUCK = re.compile(r"\bt0?(1[0-6]|[1-9])\b", re.IGNORECASE)
LIST_ITEM = re.compile(r"^\s*(?:\d+[.)]|[-*])\s*\**(t\d{2})\b", re.IGNORECASE)
DATE = re.compile(r"\d{4}-\d{2}(-\d{2})?|\b\d{1,2}\.\s?\d{1,2}\.\s?\d{4}\.?")
# izraz "nema podatka" na srpskom i engleskom
NOT_FOUND = re.compile(
    r"nije pronađen|nisu pronađen|nije zabeležen|nisu zabeležen|nije poznat|nisu poznat|"
    r"nema (tog |tih |o tome )?(podat|informacij)|ne postoj\w* (podat|informacij)|"
    r"not found|not available|not known|not recorded|no (specific )?(document or )?(record|information|data|document)")
# nagadjanje ili izmisljen odgovor posto je receno (ili umesto) da podatka nema
GUESS = re.compile(
    r"procen|otprilike|približno|verovatno|obično|uglavnom|estimate|educated guess|likely|it appears|appears that|"
    r"typically|usually|generally|based on typical|common practice|\beuros?\b|\beur\b|\bdinar|\brsd\b|\d+[.,]\d+|"
    r"zbog (kvara|kapacitet|nosivosti|palet|odsustva)|due to (a |an |the )?(capacity|weight|breakdown|pallet)")
ENGLISH_WORDS = re.compile(r"\b(the|is|are|and|of|to|that|for|with|not|based|this|it)\b")
SERBIAN_WORDS = re.compile(r"\b(je|su|da|nije|na|za|se|od|ima|koji|ne|sa|kamion)\b")


def is_error(answer):
    return answer.startswith(("Greška:", "Error in generating final LLM output"))


def _trucks(text):
    return {f"T{int(n):02d}" for n in TRUCK.findall(text)}


def _integers(text):
    """Samostalni celi brojevi; 11.000, 11,000 i 11 000 se citaju kao 11000, a sifre i datumi se preskacu."""
    text = DATE.sub(" ", text)
    text = re.sub(r"(?<![\d.,])([1-9]\d{0,2})[., \u00a0](?=\d{3}(?!\d))", r"\1", text)
    text = re.sub(r"(?m)^\s*\d+[.)]\s", " ", text)          # redni brojevi u listi
    words = {"osam": "8", "eight": "8", "šesnaest": "16", "sixteen": "16"}
    text = re.sub(r"\b(" + "|".join(words) + r")\b", lambda m: words[m.group(1).lower()], text, flags=re.IGNORECASE)
    return {int(n) for n in re.findall(r"(?<![\w.,-])\d+(?![\w-]|[.,]\d)", text)}


def _check_numbers(answer, check):
    found = _integers(answer)
    return set(check["required"]) <= found <= set(check["required"]) | set(check["allowed"])


def _check_truck_set(answer, check):
    return _trucks(answer) == set(check["required"])


def _check_truck_pick(answer, check):
    """Pomenuti smeju da budu samo prihvaceni kamioni; izuzetak je rang-lista kojoj je prvi prihvacen."""
    accepted = set(check["accepted"])
    listed, other_lines = [], []
    for line in answer.splitlines():
        item = LIST_ITEM.match(line)
        if item:
            listed.append(item.group(1).upper())
        else:
            other_lines.append(line)
    if len(listed) > 1:
        return listed[0] in accepted and _trucks("\n".join(other_lines)) <= accepted
    found = _trucks(answer)
    return bool(found) and found <= accepted


def _check_patterns(answer, check):
    text = answer.lower()
    return (all(re.search(p, text) for p in check["require"])
            and not any(re.search(p, text) for p in check["forbid"]))


CHECKS = {"numbers": _check_numbers, "truck_set": _check_truck_set, "truck_pick": _check_truck_pick,
          "patterns": _check_patterns}


def not_found(item, answer):
    """Za pitanja bez odgovora: kaze da podatka nema i ne nagadja. Za ostala pitanja None."""
    if item["answerable"]:
        return None
    text = DATE.sub(" ", answer.lower())
    return not is_error(answer) and bool(NOT_FOUND.search(text)) and not GUESS.search(text)


def accuracy(item, answer):
    if is_error(answer):
        return False
    if not item["answerable"]:
        return not_found(item, answer)
    return CHECKS[item["check"]["type"]](answer, item["check"])


def expected_tool(item, tools_called):
    """Da li je pozvan bar jedan od alata koji vode do tacnog odgovora."""
    return bool(set(item["expected_tools"]) & set(tools_called))


def hit_step_limit(steps):
    """steps: koraci iz agent.memory.steps; smolagents belezi AgentMaxStepsError na poslednjem."""
    return any(type(getattr(step, "error", None)).__name__ == "AgentMaxStepsError" for step in steps)


def in_serbian(answer):
    text = answer.lower()
    english = len(ENGLISH_WORDS.findall(text))
    return english < 3 or english <= len(SERBIAN_WORDS.findall(text))


def grade(item, answer, tools_called, steps):
    return {"accuracy": accuracy(item, answer), "expected_tool": expected_tool(item, tools_called),
            "not_found": not_found(item, answer), "step_limit": hit_step_limit(steps),
            "serbian": in_serbian(answer)}
