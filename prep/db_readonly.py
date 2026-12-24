"""Pristup SQLite bazi samo za citanje; koristi ga alat agenta.

Zastita je viseslojna: fajl se otvara sa mode=ro, ukljucen je PRAGMA query_only, a autorizator SQLite-a
dozvoljava samo citanje (nema upisa, ATTACH-a ni PRAGMA-e, ni kad bi SQL to pokusao).
"""
import os
import re
import sqlite3
import time
from pathlib import Path

DEFAULT_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "data", "prep", "synthetic.sqlite")
MAX_ROWS = 1000
TIMEOUT_S = 5.0
_ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


class QueryRejected(ValueError):
    """Upit nije dozvoljen ili ne moze da se izvrsi."""


def _authorize(action, *_):
    return sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


def open_readonly(path):
    """Otvara bazu samo za citanje. Ako fajl ne postoji, baca gresku (ne pravi praznu bazu)."""
    connection = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    connection.execute("PRAGMA query_only = ON")
    connection.set_authorizer(_authorize)   # posle PRAGMA-e, jer autorizator zabranjuje i nju
    return connection


def _first_word(sql):
    without_comments = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.DOTALL)
    match = re.match(r"\s*([A-Za-z]+)", without_comments)
    return match.group(1).lower() if match else ""


def run_select(sql, limit=200, path=None):
    """Izvrsava jedan SELECT (moze i sa WITH) i vraca najvise limit redova kao listu recnika.

    path: baza; ako nije data, koristi se promenljiva AGENT_DB_PATH ili data/prep/synthetic.sqlite.
    Baca QueryRejected za sve sto nije jedan SELECT, za greske u upitu i za upit duzi od TIMEOUT_S.
    """
    if _first_word(sql) not in ("select", "with"):
        raise QueryRejected("dozvoljen je samo SELECT upit")
    limit = max(1, min(int(limit), MAX_ROWS))
    connection = open_readonly(path or os.environ.get("AGENT_DB_PATH") or DEFAULT_DB)
    deadline = time.monotonic() + TIMEOUT_S
    connection.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
    try:
        cursor = connection.execute(sql)   # execute prihvata samo jedan iskaz
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchmany(limit)]
    except (sqlite3.Error, sqlite3.Warning) as error:
        raise QueryRejected(f"upit je odbijen: {error}") from error
    finally:
        connection.close()
