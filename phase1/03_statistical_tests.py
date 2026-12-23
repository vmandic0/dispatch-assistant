"""
Statisticki testovi za hipoteze H1, H2 i H4 iz docs/sema_i_pitanja.md.

Pokretanje (jednom po skupu):
  python phase1/03_statistical_tests.py
  python phase1/03_statistical_tests.py --input data/synthetic/tours_dirty.csv --tag synthetic_dirty
Izlaz: phase1/output/<tag>_statistical_tests.md
"""
import argparse
import os
import sys

from pyspark.sql import functions as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pipelines import stats_tests
from pipelines.cleaning import clean_tours, deduplicate
from pipelines.io import load_tours
from pipelines.spark_session import get_spark

ALPHA = 0.05
DAYS_NOTE = "dan u nedelji"


def p_text(p):
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def p_clause(p):
    """'p < 0.001' ili 'p = 0.339'."""
    return f"p {p_text(p)}" if p < 0.001 else f"p = {p_text(p)}"


def size_label(value):
    """Opisna oznaka velicine efekta (orijentacione granice 0.1 / 0.3 / 0.5)."""
    value = abs(value)
    for limit, label in ((0.1, "zanemarljiv"), (0.3, "mali"), (0.5, "srednji")):
        if value < limit:
            return label
    return "veliki"


def verdict(p, effect, direction=""):
    """Jedna recenica tumacenja: odluka o H0 i oznaka velicine efekta."""
    if p >= ALPHA:
        return f"Ne odbacujemo H0 na nivou {ALPHA} ({p_clause(p)})."
    return (f"Odbacujemo H0 na nivou {ALPHA} ({p_clause(p)}); efekat je {size_label(effect)}"
            f"{', ' + direction if direction else ''}.")


def run_tests(clean, dedup):
    """Vraca redove tabele: (test, hipoteza, statistika, p, velicina efekta, tumacenje)."""
    rows = []
    for col, label, hypothesis in (("day_of_week", DAYS_NOTE, "H2: udeo izmena zavisi od dana u nedelji"),
                                   ("month", "mesec", "dodatno: udeo izmena zavisi od meseca")):
        r = stats_tests.chi2_changed_by_group(clean, col)
        rows.append((f"hi-kvadrat, changed x {label}", hypothesis,
                     f"chi2({r['dof']}) = {r['chi2']:.2f}", r["p"],
                     f"Cramerov V = {r['cramers_v']:.3f}", verdict(r["p"], r["cramers_v"])))

    for col, hypothesis in (("weight_kg", "H1: izmena je češća kod težih tura"),
                            ("distance_km", "dodatno: izmenjene ture se razlikuju po distanci"),
                            ("n_stops", "dodatno: izmenjene ture se razlikuju po broju istovara")):
        r = stats_tests.mannwhitney_by_changed(clean, col)
        direction = ("izmenjene ture imaju veće vrednosti" if r["effect_size"] > 0
                     else "izmenjene ture imaju manje vrednosti")
        rows.append((f"Mann-Whitney U, {col}", hypothesis, f"U = {r['u']:.0f}", r["p"],
                     f"rank-biserial r = {r['effect_size']:.3f}",
                     verdict(r["p"], r["effect_size"], direction)))

    r = stats_tests.spearman_load_vs_change(clean, dedup)
    direction = "udeo izmena raste sa brojem tura" if r["rho"] > 0 else "udeo izmena opada sa brojem tura"
    rows.append(("Spearman, broj tura x udeo izmena po danu", "H4: udeo izmena raste sa brojem tura u danu",
                 f"rho = {r['rho']:.3f} (n = {r['n_days']} dana)", r["p"], f"rho = {r['rho']:.3f}",
                 verdict(r["p"], r["rho"], direction)))
    return rows


def build_report(tag, source, synthetic, n_rows, cleaning, rows):
    out = [f"# Statistički testovi: {tag}\n"]
    if synthetic:
        out.append("> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**\n")
    removed = cleaning["input_rows"] - cleaning["output_rows"]
    out += [f"Izvor: `{source}`  ",
            f"Redova posle čišćenja: {n_rows} (uklonjeno: {removed} od {cleaning['input_rows']})\n",
            "| test | hipoteza | statistika | p | veličina efekta | tumačenje |",
            "|---|---|---|---|---|---|"]
    out += [f"| {t} | {h} | {s} | {p_text(p)} | {e} | {v} |" for t, h, s, p, e, v in rows]
    out += [
        "",
        "## Napomene\n",
        ("- **p-vrednost bez veličine efekta ne govori o praktičnom značaju.** Na velikom uzorku i vrlo mala "
         "razlika daje malo p, a na malom uzorku velika razlika može da ostane neprimećena. Zato se uz svaki "
         "test navodi i veličina efekta (Cramerov V, rank-biserial r, rho; granice 0.1 / 0.3 / 0.5 su "
         "orijentacione)."),
        (f"- Nivo značajnosti je {ALPHA}. Testova je više i ne primenjuje se korekcija za višestruka "
         "poređenja, pa su redovi označeni sa „dodatno“ istraživački."),
        "- Smer efekta za Mann-Whitney i Spearman je naveden u tumačenju; p-vrednosti su dvostrane.",
        ("- Broj tura po danu (H4) računa se posle uklanjanja duplikata a pre ostalih pravila čišćenja, "
         "a udeo izmena nad očišćenim redovima."),
        ("- H3 (dodela naručioca premašuje nosivost kamiona) nije obuhvaćena: tabela tura nema nosivost "
         "kamiona, pa treba spajanje sa šifarnikom kamiona."),
        "- Statistička povezanost nije uzročnost.",
    ]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=os.path.join(ROOT, "data", "synthetic", "tours.csv"))
    ap.add_argument("--tag", help="oznaka skupa u nazivu izlaza (podrazumevano ime fajla)")
    ap.add_argument("--out", default=os.path.join(ROOT, "phase1", "output"))
    args = ap.parse_args()
    if not os.path.isfile(args.input):
        ap.error(f"ulazni fajl ne postoji: {args.input}")
    tag = args.tag or os.path.splitext(os.path.basename(args.input))[0]

    spark = get_spark()
    raw = load_tours(spark, args.input)
    clean, cleaning = clean_tours(raw)
    clean, dedup = clean.cache(), deduplicate(raw).cache()

    synthetic = "synthetic" in clean.columns and not clean.where(F.col("synthetic")).isEmpty()
    source = os.path.abspath(args.input)
    source = os.path.relpath(source, ROOT) if source.startswith(ROOT + os.sep) else os.path.basename(source)
    rows = run_tests(clean, dedup)

    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, f"{tag}_statistical_tests.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_report(tag, source, synthetic, cleaning["output_rows"], cleaning, rows))
    print(f"Izveštaj: {path}")
    spark.stop()


if __name__ == "__main__":
    main()
