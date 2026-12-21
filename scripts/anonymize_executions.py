"""
Anonimizacija izvoza sa portala naručioca (Excel "Executions") pre bilo kakve dalje obrade.

Sta radi:
  - zadrzava samo dozvoljene kolone (whitelist); sve ostalo (adrese, postanski brojevi,
    korisnicko ime/sifra, komentar, dokumenta) se BRISE, i kad se pojave nove kolone
  - kamione, prikolice, vozace i tip transporta menja siframa (T01, D01, P01, X01)
  - cuva mapiranje sifara u $PRIVATE_DATA_DIR/mapping_private.json (podrazumevano ~/tura-podaci,
    VAN repozitorijuma; NE postavljati na GitHub) da sifre ostanu iste u svim snimcima
  - upisuje CSV u data/snapshots/ sa kolonom snapshot_ts (iz imena fajla ili parametra)

Preporuceno imenovanje snimaka:  executions_2026-12-21_1830.xlsx  (datum_vreme)

Pokretanje:
  python scripts/anonymize_executions.py ~/tura-podaci/raw/executions_2026-12-21_1830.xlsx
  python scripts/anonymize_executions.py ~/tura-podaci/raw/*.xlsx
"""
import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import datetime

import pandas as pd

OUT_DIR = os.path.join("data", "snapshots")


def _load_dotenv(path: str = ".env") -> None:
    """Minimalno ucitavanje .env (KEY=VALUE), bez dodatnih biblioteka."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def private_dir() -> str:
    """
    Folder za osetljive fajlove (mapiranje sifara, sirovi izvozi). Mora biti VAN repozitorijuma.
    Podesava se promenljivom PRIVATE_DATA_DIR (u .env); podrazumevano ~/tura-podaci.
    """
    _load_dotenv()
    return os.path.expanduser(os.environ.get("PRIVATE_DATA_DIR", "~/tura-podaci"))


def mapping_path() -> str:
    return os.path.join(private_dir(), "mapping_private.json")

# Naziv kolone na portalu (normalizovan) -> naziv u nasoj semi.
# Normalizacija: mala slova, bez dijakritika, samo slova i cifre.
WHITELIST = {
    "shipment": "shipment_id",
    "status": "status",
    "utovardatum": "load_date",
    "vremeutovara": "load_time",
    "krajnjeodredistegrad": "dest_city",
    "distancakm": "distance_km",
    "brojistovarnihmesta": "n_stops",
    "tezinakg": "weight_kg",
    "brojpaletazautovar": "pallets",
    "mixedpal": "mixed_pal",
    "returnedgoodspal": "returned_goods_pal",
    "returnedemptiespal": "returned_empties_pal",
    "povracajpal": "returns_pal",
    "tiputovara": "load_type",
    "razduzenjeudcu": "unload_at_dc",
    "dodajutovar": "add_load",
    "kamion": "truck",
    "prikolica": "trailer",
    "vozac": "driver",
    "tiptransporta": "transport_type",
    # Vremenske oznake i ishodi (NE smeju u prediktore modela; vidi docs/sema_i_pitanja.md)
    "datumprihvatanja": "accepted_date",
    "vremeprihvatanja": "accepted_time",
    "datumkomuniciranja": "communicated_date",
    "vremekomuniciranja": "communicated_time",
    "prijava": "checkin_date",
    "vremeprijave": "checkin_time",
    "prijavakasnjenje": "checkin_delay",
    "polazak": "departure_date",
    "polazakvreme": "departure_time",
    "polazakkasnjenje": "departure_delay",
    "datumzavrsetka": "end_date",
    "vremezavrsetka": "end_time",
    "vremezavrsetkakasnjenje": "end_delay",
    "kompletiranaisporuka": "completed",
}

# Kolone koje se pseudonimizuju: izvorno ime u nasoj semi -> prefiks sifre
PSEUDONYMIZE = {"truck": "T", "trailer": "P", "driver": "D", "transport_type": "X"}


def normalize(name: str) -> str:
    """'Težina (KG)' -> 'tezinakg'."""
    s = unicodedata.normalize("NFKD", str(name))
    s = "".join(c for c in s if not unicodedata.combining(c))
    # dj/đ i slicna slova koja NFKD ne razlaze
    s = s.replace("đ", "d").replace("Đ", "D")
    return re.sub(r"[^a-z0-9]", "", s.lower())


def load_mapping() -> dict:
    path = mapping_path()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_mapping(mapping: dict) -> None:
    path = mapping_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=1)
    os.chmod(path, 0o600)  # samo vlasnik moze da cita


def code_for(mapping: dict, column: str, value) -> str:
    """Vraca stabilnu sifru za vrednost; nove vrednosti dobijaju sledeci redni broj."""
    if pd.isna(value) or str(value).strip() == "":
        return ""
    key = str(value).strip()
    table = mapping.setdefault(column, {})
    if key not in table:
        table[key] = f"{PSEUDONYMIZE[column]}{len(table) + 1:02d}"
    return table[key]


def snapshot_ts(path: str, override: str | None) -> str:
    """Vreme snimka: parametar, ili iz imena fajla (YYYY-MM-DD_HHMM), ili prazno."""
    if override:
        return override
    m = re.search(r"(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})", os.path.basename(path))
    if m:
        return f"{m.group(1)} {m.group(2)}:{m.group(3)}"
    return ""


def anonymize(path: str, override_ts: str | None = None) -> str:
    df = pd.read_excel(path, dtype=object)
    keep, dropped = {}, []
    for col in df.columns:
        target = WHITELIST.get(normalize(col))
        if target and target not in keep.values():
            keep[col] = target
        else:
            dropped.append(str(col))
    out = df[list(keep)].rename(columns=keep)

    mapping = load_mapping()
    for col in PSEUDONYMIZE:
        if col in out.columns:
            out[col] = out[col].map(lambda v, c=col: code_for(mapping, c, v))
    save_mapping(mapping)

    out.insert(0, "snapshot_ts", snapshot_ts(path, override_ts))
    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, "anon_" + os.path.splitext(os.path.basename(path))[0] + ".csv")
    out.to_csv(out_path, index=False)

    print(f"{os.path.basename(path)}: {len(out)} redova, zadrzano {len(keep)} kolona -> {out_path}")
    print(f"  uklonjene kolone ({len(dropped)}): {', '.join(dropped) if dropped else '-'}")
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="Excel fajl(ovi) izvezeni sa portala")
    ap.add_argument("--snapshot-ts", help="npr. '2026-12-21 18:30' (ako nije u imenu fajla)")
    args = ap.parse_args()
    for f in args.files:
        anonymize(f, args.snapshot_ts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
