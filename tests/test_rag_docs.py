"""Provera RAG dokumenata u prep/docs/."""
import re
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "prep" / "docs"
DB_PATH = ROOT / "data" / "prep" / "synthetic.sqlite"
DOCS = sorted(p for p in DOCS_DIR.glob("*.md") if p.name != "README.md")

# Zabranjene reci se sastavljaju iz delova da ih ni ovaj fajl ne bi sadrzao.
# Licno ime nije poznato testu; proveravaju se naziv firme i oblici reci za roditelja.
FORBIDDEN = re.compile("|".join([
    "co" + "ca", "co" + "la" + r"\b", r"\bkoka\b", r"\bh" + r"bc\b",
    r"\bot" + r"(ac|ca|cu|cem)\b", r"\boč" + r"(ev\w*|e)\b", r"\bta" + r"(ta|te|ti|tu)\b",
    "fat" + "her",
]), re.IGNORECASE)

# Konstante pravila koje nisu u izvestajima: tolerancija nosivosti u generatoru.
RULE_CONSTANTS = {"10%"}

# Decimalni brojevi, procenti i celi brojevi od tri i vise cifara; datumi se proveravaju odvojeno.
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
NUMBER = re.compile(r"(?<![\w.])-?(?:\d+\.\d+%?|\d+%|\d{3,})(?![\w]|\.\d)")


def split_doc(path):
    match = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), re.DOTALL)
    assert match, f"{path.name}: nema frontmatter"
    meta = dict(line.split(":", 1) for line in match.group(1).splitlines())
    return {k: v.strip().strip('"') for k, v in meta.items()}, match.group(2)


def numbers(text):
    return set(NUMBER.findall(DATE.sub(" ", text)))


def db_values():
    """Sve numericke vrednosti iz baze, ako je napravljena (nije u repozitorijumu)."""
    if not DB_PATH.exists():
        return []
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    values = []
    for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        for row in con.execute(f"SELECT * FROM {table}"):
            values += [v for v in row if isinstance(v, (int, float))]
    con.close()
    return values


@pytest.fixture(scope="module")
def known():
    reports = " ".join(p.read_text(encoding="utf-8")
                       for p in (ROOT / "phase1" / "output").glob("synthetic_*.md"))
    return numbers(reports), db_values()


def is_known(number, known):
    report_numbers, values = known
    if number in report_numbers or number in RULE_CONSTANTS:
        return True
    percent = number.endswith("%")
    digits = number.rstrip("%")
    decimals = len(digits.split(".")[1]) if "." in digits else 0
    scale = 100 if percent else 1
    return any(f"{value * scale:.{decimals}f}" == digits for value in values)


def test_at_least_15_docs():
    assert len(DOCS) >= 15


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.stem)
def test_frontmatter_and_length(path):
    meta, body = split_doc(path)
    assert all(meta.get(key) for key in ("title", "topic", "source"))
    words = [w for w in body.split() if re.search(r"\w", w)]
    assert 100 <= len(words) <= 500, f"{len(words)} reči"


@pytest.mark.parametrize("path", [*DOCS, DOCS_DIR / "README.md"], ids=lambda p: p.stem)
def test_no_forbidden_words(path):
    assert not FORBIDDEN.search(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.stem)
def test_synthetic_numbers_are_traceable(path, known):
    _, body = split_doc(path)
    if "sintetičkim podacima" not in body:
        # Bez oznake nije dozvoljen nijedan rezultat (procenat ili decimalan broj).
        results = {n for n in numbers(body) if "." in n or n.endswith("%")}
        assert not results - RULE_CONSTANTS, f"brojevi bez oznake: {results}"
        return
    unknown = sorted(n for n in numbers(body) if not is_known(n, known))
    assert not unknown, f"brojevi kojih nema u izveštajima ni bazi: {unknown}"


@pytest.mark.skipif(not DB_PATH.exists(), reason="baza nije napravljena")
def test_dates_match_database():
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    limits = set(con.execute("SELECT MIN(date), MAX(date) FROM tours_daily").fetchone())
    con.close()
    for path in DOCS:
        assert set(DATE.findall(split_doc(path)[1])) <= limits, path.name
