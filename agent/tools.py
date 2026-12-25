"""Alati agenta. Bazu citaju samo preko prep.db_readonly i nista ne upisuju.

Alat nikad ne baca izuzetak agentu (greska je kratak tekst), a izlaz je skracen da ne zagusi mali model.
"""
import re

from smolagents import tool

from agent.telemetry import mark_tool_error
from prep import rag_search
from prep.db_readonly import run_select
from prep.rag_eval import NOT_FOUND_DOC

ROOT = rag_search.ROOT
SCHEMA_DOC = ROOT / "docs" / "sqlite_sema.md"
MAX_CHARS = 1500
MAX_SQL_ROWS = 50
MAX_PASSAGES = 3
SEARCH_K = 10        # vise od MAX_PASSAGES, jer se isti fajl moze javiti vise puta
TOP_CANDIDATES = 5
NOT_FOUND = "nije pronađeno"
SYNTHETIC_NOTE = "Napomena: sintetički podaci, ne odnose se na stvarne ture."


def _clip(text, limit=MAX_CHARS):
    marker = " …(skraćeno)"
    return text if len(text) <= limit else text[:limit - len(marker)].rstrip() + marker


def _error(error):
    text = _clip(f"Greška: {error}", 300)
    mark_tool_error(text)
    return text


def _synthetic_note():
    """Baza je sinteticka kad to pise u komentaru tabele (vidi prep/build_sqlite.py)."""
    marked = any("SINTETICKI" in (r["sql"] or "") for r in run_select("SELECT sql FROM sqlite_master"))
    return f"\n{SYNTHETIC_NOTE}" if marked else ""


def _with_note(text):
    """Skracuje tekst tako da napomena o sintetickim podacima uvek stane."""
    note = _synthetic_note()
    return _clip(text, MAX_CHARS - len(note)) + note


def _columns(create_sql):
    """Imena kolona iz CREATE TABLE (PRAGMA nije dozvoljena u bazi samo za citanje)."""
    body = re.sub(r"--[^\n]*", "", create_sql)
    body = body[body.index("(") + 1:body.rindex(")")]
    return [part.split()[0] for part in body.split(",") if part.strip()]


def _schema_notes():
    """Objasnjenja iz docs/sqlite_sema.md bez naslova i tabela kolona (kolone se citaju iz baze)."""
    if not SCHEMA_DOC.is_file():
        return ""
    lines = SCHEMA_DOC.read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if line.strip() and not line.startswith(("|", "# ")))


def _trucks():
    return run_select("SELECT truck_id, truck_type, pallet_spots, capacity_kg FROM trucks ORDER BY truck_id")


def _feasible(pallets, weight_kg):
    """Tvrdi filter po paletnim mestima; za svaki kamion i procenat prekoracenja nosivosti (0 ako ga nema)."""
    pallets, weight_kg = float(pallets), float(weight_kg)
    if pallets <= 0 or weight_kg <= 0:
        raise ValueError("broj paleta i težina moraju biti veći od nule")
    return [{**t, "over_pct": max(0.0, (weight_kg / t["capacity_kg"] - 1) * 100)}
            for t in _trucks() if t["pallet_spots"] >= pallets]


def _weight_text(truck):
    over = truck["over_pct"]
    return f"preko nosivosti {over:.1f}% (meka granica)" if over else "u okviru nosivosti"


@tool
def describe_schema() -> str:
    """Vraća tabele i kolone baze sa objašnjenjima. Pozovi pre pisanja SQL upita."""
    try:
        tables = run_select("SELECT name, sql FROM sqlite_master WHERE type = 'table' ORDER BY name")
        text = "\n".join(f"{t['name']}({', '.join(_columns(t['sql']))})" for t in tables)
        return _with_note(f"{text}\n\n{_schema_notes()}".strip())
    except Exception as error:
        return _error(error)


@tool
def sql_query(sql: str) -> str:
    """Izvršava jedan SELECT upit nad bazom agregata (samo čitanje, najviše 50 redova).

    Args:
        sql: Jedan SELECT upit u SQLite dijalektu, npr. SELECT truck_id, pallet_spots FROM trucks
    """
    try:
        rows = run_select(sql, limit=MAX_SQL_ROWS + 1)
        if not rows:
            return NOT_FOUND
        lines = [" | ".join(rows[0])]
        lines += [" | ".join("" if v is None else str(v) for v in row.values()) for row in rows[:MAX_SQL_ROWS]]
        if len(rows) > MAX_SQL_ROWS:
            lines.append(f"(prikazano prvih {MAX_SQL_ROWS} redova)")
        return _with_note("\n".join(lines))
    except Exception as error:
        return _error(error)


@tool
def search_docs(query: str) -> str:
    """Pretražuje dokumente o pravilima dodele, toku rada, modelima, testovima i ograničenjima.

    Args:
        query: Pitanje ili ključne reči na srpskom.
    """
    try:
        results = rag_search.search(query, k=SEARCH_K)
        if not results:
            return NOT_FOUND
        if results[0]["file"] == NOT_FOUND_DOC:
            # najslicniji odlomak tog dokumenta objasnjava zasto odgovora nema
            return _clip(f"{NOT_FOUND}\n{results[0]['text']}")
        best = {}
        for result in results:          # rezultati su vec od najslicnijeg
            best.setdefault(result["file"], result)
        picked = list(best.values())[:MAX_PASSAGES]
        limit = MAX_CHARS // len(picked) - 2
        return _clip("\n\n".join(_clip(f"[{r['file']}, sličnost {r['score']:.2f}]\n{r['text']}", limit)
                                 for r in picked))
    except Exception as error:
        return _error(error)


@tool
def truck_info(truck_id: str) -> str:
    """Tip, broj paletnih mesta i nosivost jednog kamiona.

    Args:
        truck_id: Šifra kamiona, npr. T01.
    """
    try:
        wanted = str(truck_id).strip().upper()
        truck = next((t for t in _trucks() if t["truck_id"] == wanted), None)
        if truck is None:
            return NOT_FOUND
        return _with_note(f"{truck['truck_id']}: tip {truck['truck_type']}, {truck['pallet_spots']} paletnih mesta, "
                          f"nosivost {truck['capacity_kg']:.0f} kg")
    except Exception as error:
        return _error(error)


@tool
def feasible_trucks(pallets: int, weight_kg: float) -> str:
    """Kamioni na koje tura staje po paletnim mestima (tvrdo pravilo), uz informaciju o nosivosti.

    Args:
        pallets: Broj paleta ture.
        weight_kg: Težina ture u kilogramima.
    """
    try:
        trucks = _feasible(pallets, weight_kg)
        if not trucks:
            return _with_note(f"Nijedan kamion ne prima {pallets} paleta.")
        lines = [f"Kamioni sa bar {pallets} paletnih mesta ({len(trucks)}):"]
        lines += [f"{t['truck_id']}: {t['pallet_spots']} mesta, {t['capacity_kg']:.0f} kg, {_weight_text(t)}"
                  for t in trucks]
        return _with_note("\n".join(lines))
    except Exception as error:
        return _error(error)


@tool
def rank_candidates(pallets: int, weight_kg: float, month: str = "") -> str:
    """Predlog kamiona za turu: prvo najmanje paletnih mesta, pa najmanje kilometara u mesecu.

    Args:
        pallets: Broj paleta ture.
        weight_kg: Težina ture u kilogramima.
        month: Mesec u obliku YYYY-MM; prazno znači poslednji mesec u bazi.
    """
    try:
        month = (month or "").strip()
        if month and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            return _error("mesec mora biti u obliku YYYY-MM")
        month = month or run_select("SELECT MAX(month) AS m FROM truck_km_month")[0]["m"]
        # month je proveren izrazom iznad ili dolazi iz baze, pa sme u upit
        km = {r["truck_id"]: r["total_km"] for r in
              run_select(f"SELECT truck_id, total_km FROM truck_km_month WHERE month = '{month}'")}
        if not km:
            return f"{NOT_FOUND}: nema kilometraže za mesec {month}"
        candidates = _feasible(pallets, weight_kg)
        if not candidates:
            return _with_note(f"Nijedan kamion ne prima {pallets} paleta.")
        candidates.sort(key=lambda t: (t["pallet_spots"], km.get(t["truck_id"], 0.0), t["truck_id"]))
        days = run_select(f"SELECT COUNT(*) AS n FROM tours_daily WHERE date LIKE '{month}-%'")[0]["n"]

        lines = [f"Predlog za {pallets} paleta, {float(weight_kg):.0f} kg:"]
        lines += [f"{i}. {t['truck_id']}: {t['pallet_spots']} mesta, {km.get(t['truck_id'], 0.0):.0f} km u {month}, "
                  f"{_weight_text(t)}" for i, t in enumerate(candidates[:TOP_CANDIDATES], 1)]
        lines += ["Ovo je samo predlog koji dispečer potvrđuje.",
                  f"Km su mesečni zbirovi iz baze, ne stanje do tog dana ({month}: dana sa turama {days}).",
                  "Zauzetost kamiona i ostanak vozača kod kuće nisu provereni."]
        return _with_note("\n".join(lines))
    except Exception as error:
        return _error(error)


TOOLS = [describe_schema, sql_query, search_docs, truck_info, feasible_trucks, rank_candidates]
