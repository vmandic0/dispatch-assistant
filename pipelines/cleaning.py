"""Ciscenje tura.

Pravila domena su definisana samo ovde; phase1/01_quality_eda.py ih uvozi.
"""
from pyspark.sql import functions as F

REQUIRED_COLUMNS = ("weight_kg", "dest_city")

# Granice domena
POSITIVE_COLUMNS = ("distance_km", "weight_kg", "pallets", "est_duration_h")  # moraju biti > 0
DEPARTURE_MIN_H, DEPARTURE_MAX_H = 0, 24                 # dozvoljeno [min, max)
PALLET_WEIGHT_MIN_KG, PALLET_WEIGHT_MAX_KG = 100, 1500   # dozvoljeno [min, max]


def domain_rules(df):
    """Pravila domena: (kljuc, opis, uslov koji oznacava neispravan red).

    Pravilo bez potrebnih kolona se preskace.
    """
    cols = set(df.columns)
    rules = [(f"{c}<=0", f"{c} <= 0", F.col(c) <= 0) for c in POSITIVE_COLUMNS if c in cols]
    if "planned_departure_h" in cols:
        departure = F.col("planned_departure_h")
        rules.append((f"departure_outside_{DEPARTURE_MIN_H}_{DEPARTURE_MAX_H}",
                      f"planned_departure_h van [{DEPARTURE_MIN_H}, {DEPARTURE_MAX_H})",
                      (departure < DEPARTURE_MIN_H) | (departure >= DEPARTURE_MAX_H)))
    if {"weight_kg", "pallets"} <= cols:
        per_pallet = F.when(F.col("pallets") > 0, F.col("weight_kg") / F.col("pallets"))
        rules.append((f"weight_per_pallet_outside_{PALLET_WEIGHT_MIN_KG}_{PALLET_WEIGHT_MAX_KG}",
                      f"težina po paleti van [{PALLET_WEIGHT_MIN_KG}, {PALLET_WEIGHT_MAX_KG}] kg",
                      (per_pallet < PALLET_WEIGHT_MIN_KG) | (per_pallet > PALLET_WEIGHT_MAX_KG)))
    return rules


def removal_rules(df):
    """Pravila za uklanjanje redova: (naziv, uslov)."""
    missing = [(f"missing_{c}", F.col(c).isNull()) for c in REQUIRED_COLUMNS if c in df.columns]
    return missing + [(key, condition) for key, _, condition in domain_rules(df)]


def deduplicate(df):
    """Uklanja duplirane cele redove."""
    return df.distinct()


def clean_tours(df):
    """Vraca (clean_df, report_dict).

    Pravila se primenjuju redom, pa se red koji krsi vise pravila broji samo kod prvog.
    Ekstremne vrednosti po IQR se ne brisu: to su samo kandidati za proveru.
    Uklonjeni redovi se ne cuvaju, samo se broje.
    """
    report = {"input_rows": df.count()}
    clean = deduplicate(df)
    remaining = clean.count()
    report["duplicate_rows"] = report["input_rows"] - remaining

    for name, condition in removal_rules(df):
        # null u uslovu znaci da pravilo ne moze da se proveri, pa red ostaje
        clean = clean.where(~F.coalesce(condition, F.lit(False)))
        left = clean.count()
        report[name] = remaining - left
        remaining = left

    report["output_rows"] = remaining
    return clean, report
