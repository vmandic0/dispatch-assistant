"""
Ciscenje tura i pet analitickih pipeline-ova (istrazivacka pitanja 1-5).

Pokretanje:
  python phase1/02_analytics_pipelines.py
  python phase1/02_analytics_pipelines.py --input data/synthetic/tours_dirty.csv --tag synthetic_dirty
"""
import argparse
import os
import sys

from pyspark.sql import functions as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pipelines import analytics  # noqa: E402
from pipelines.cleaning import clean_tours, deduplicate  # noqa: E402
from pipelines.io import load_tours  # noqa: E402
from pipelines.spark_session import get_spark  # noqa: E402

# Svaka funkcija prima (dedup, clean); vecini treba samo ocisceni skup
PIPELINES = {
    "change_rate_day_of_week": lambda dedup, clean: analytics.change_rate_by_period(clean, "day_of_week"),
    "change_rate_month": lambda dedup, clean: analytics.change_rate_by_period(clean, "month"),
    "change_profile": lambda dedup, clean: analytics.change_profile_by_features(clean),
    "truck_swap_flows": lambda dedup, clean: analytics.truck_swap_flows(clean),
    "load_vs_change": analytics.load_vs_change,
    "route_truck_stability": lambda dedup, clean: analytics.route_truck_stability(clean),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=os.path.join(ROOT, "data", "synthetic", "tours.csv"))
    ap.add_argument("--tag", help="oznaka skupa u nazivima izlaza (podrazumevano ime fajla)")
    ap.add_argument("--out", default=os.path.join(ROOT, "phase1", "output"))
    args = ap.parse_args()
    if not os.path.isfile(args.input):
        ap.error(f"ulazni fajl ne postoji: {args.input}")
    tag = args.tag or os.path.splitext(os.path.basename(args.input))[0]

    spark = get_spark()
    raw = load_tours(spark, args.input)
    clean, report = clean_tours(raw)
    clean = clean.cache()
    dedup = deduplicate(raw).cache()

    if "synthetic" in clean.columns and not clean.where(F.col("synthetic")).isEmpty():
        print("SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture")
    print("Čišćenje:", report)

    os.makedirs(args.out, exist_ok=True)
    for name, pipeline in PIPELINES.items():
        result = pipeline(dedup, clean).cache()
        print(f"\n== {name} ==")
        result.show(analytics.MAX_ROWS, truncate=False)
        result.toPandas().to_csv(os.path.join(args.out, f"{tag}_pipeline_{name}.csv"), index=False)
    spark.stop()


if __name__ == "__main__":
    main()
