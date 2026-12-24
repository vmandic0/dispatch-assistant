"""
Statisticki testovi za hipoteze H1-H5 iz docs/sema_i_pitanja.md.

Pokretanje (jednom po skupu):
  python phase1/03_statistical_tests.py
  python phase1/03_statistical_tests.py --input data/synthetic/tours_dirty.csv --tag synthetic_dirty
Izlaz: phase1/output/<tag>_statistical_tests.md
Sifarnik kamiona (za H3 i H5) se cita iz trucks.csv pored ulaznog fajla (ili --trucks).
"""
import argparse
import os
import sys

from pyspark.sql import functions as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pipelines import modeling, stats_tests
from pipelines.cleaning import clean_tours, deduplicate
from pipelines.io import load_tours, load_trucks
from pipelines.spark_session import get_spark

ALPHA = 0.05
DAYS_NOTE = "dan u nedelji"


def p_text(p):
    if p < 0.001:
        return "< 0.001"
    # blizu praga se prikazuju 4 decimale, da zaokruzivanje ne sakrije sa koje je strane
    return f"{p:.4f}" if abs(p - ALPHA) < 0.001 else f"{p:.3f}"


def p_clause(p):
    """'p < 0.001' ili 'p = 0.339'."""
    return f"p {p_text(p)}" if p < 0.001 else f"p = {p_text(p)}"


CORRELATION_LIMITS = (0.1, 0.3, 0.5)   # phi, Cramerov V, rank-biserial r, rho
COHEN_D_LIMITS = (0.2, 0.5, 0.8)


def size_label(value, limits=CORRELATION_LIMITS):
    """Opisna oznaka velicine efekta (orijentacione granice)."""
    value = abs(value)
    for limit, label in zip(limits, ("zanemarljiv", "mali", "srednji")):
        if value < limit:
            return label
    return "veliki"


def verdict(p, effect, direction="", limits=CORRELATION_LIMITS):
    """Jedna recenica tumacenja: odluka o H0 i oznaka velicine efekta."""
    if p >= ALPHA:
        return f"Ne odbacujemo H0 na nivou {ALPHA} ({p_clause(p)})."
    return (f"Odbacujemo H0 na nivou {ALPHA} ({p_clause(p)}); efekat je {size_label(effect, limits)}"
            f"{', ' + direction if direction else ''}.")


def hypothesis_h3(clean, trucks):
    """Red tabele za H3: changed naspram pallet_overflow (palete > mesta kamiona naruciocu)."""
    limits = F.broadcast(trucks.select(F.col("truck_id").alias("client_truck"), "pallet_spots"))
    data = (clean.join(limits, "client_truck")
            .withColumn("pallet_overflow", (F.col("pallets") > F.col("pallet_spots")).cast("int")))
    r = stats_tests.binary_association(data, "pallet_overflow")
    statistic = f"{'odnos šansi' if r['test'] == 'Fisher' else 'chi2(1)'} = {r['statistic']:.2f}"
    direction = (f"udeo izmena {r['rate_1']:.1%} kad palete ne staju (n = {r['n_1']}) "
                 f"naspram {r['rate_0']:.1%} kad staju (n = {r['n_0']})")
    return (f"{r['test']}, changed x pallet_overflow", "H3: izmena je češća kad palete ne staju na kamion naručioca",
            statistic, r["p"], f"phi = {r['effect_size']:.3f}", verdict(r["p"], r["effect_size"], direction))


def hypothesis_h5(clean, dedup, trucks):
    """Red tabele za H5: km zamenskog kamiona od pocetka meseca naspram proseka flote."""
    gap = modeling.replacement_km_gap(clean, dedup, trucks.count())
    r = stats_tests.mean_below_zero(gap, "km_gap")
    direction = (f"zamenski kamion ima u proseku {abs(r['mean']):.0f} km "
                 f"{'manje' if r['mean'] < 0 else 'više'} od proseka flote")
    return ("t-test (jedan uzorak), km zamenskog kamiona minus prosek flote",
            "H5: zamenski kamion ima manje km od proseka flote", f"t = {r['t']:.2f} (n = {r['n']})", r["p"],
            f"Cohenov d = {r['effect_size']:.3f}", verdict(r["p"], r["effect_size"], direction, COHEN_D_LIMITS))


def run_tests(clean, dedup, trucks):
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
    rows.insert(3, hypothesis_h3(clean, trucks))
    rows.append(hypothesis_h5(clean, dedup, trucks))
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
         "test navodi i veličina efekta (Cramerov V, rank-biserial r, rho; granice 0.1 / 0.3 / 0.5, a za Cohenov d 0.2 / 0.5 / 0.8; sve su "
         "orijentacione)."),
        (f"- Nivo značajnosti je {ALPHA}. Testova je više i ne primenjuje se korekcija za višestruka "
         "poređenja, pa su redovi označeni sa „dodatno“ istraživački."),
        "- Smer efekta za Mann-Whitney i Spearman je naveden u tumačenju; p-vrednosti su dvostrane.",
        ("- Broj tura po danu (H4) računa se posle uklanjanja duplikata a pre ostalih pravila čišćenja, "
         "a udeo izmena nad očišćenim redovima."),
        ("- H3: veličina efekta phi ima znak (pozitivno: izmena češća kad palete ne staju). U sintetičkim podacima "
         "generator **uvek** menja turu koja ne staje po paletama, pa je rezultat posledica pravila, a ne nalaz."),
        ("- H5: poredi se sa prosekom cele flote, ne samo slobodnih kamiona koji turu mogu da prime; veliki "
         "kamioni voze velike ture i skupljaju više km, što može da zamagli ili okrene efekat. Ture istog dana "
         "nisu nezavisne, pa je p optimistična. Prvi dan meseca se izostavlja (flota još nema km)."),
        "- Statistička povezanost nije uzročnost.",
    ]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=os.path.join(ROOT, "data", "synthetic", "tours.csv"))
    ap.add_argument("--trucks", help="sifarnik kamiona (podrazumevano trucks.csv pored ulaza)")
    ap.add_argument("--tag", help="oznaka skupa u nazivu izlaza (podrazumevano ime fajla)")
    ap.add_argument("--out", default=os.path.join(ROOT, "phase1", "output"))
    args = ap.parse_args()
    if not os.path.isfile(args.input):
        ap.error(f"ulazni fajl ne postoji: {args.input}")
    trucks_path = args.trucks or os.path.join(os.path.dirname(os.path.abspath(args.input)), "trucks.csv")
    if not os.path.isfile(trucks_path):
        ap.error(f"sifarnik kamiona ne postoji: {trucks_path}")
    tag = args.tag or os.path.splitext(os.path.basename(args.input))[0]

    spark = get_spark()
    raw = load_tours(spark, args.input)
    clean, cleaning = clean_tours(raw)
    clean, dedup = clean.cache(), deduplicate(raw).cache()

    synthetic = "synthetic" in clean.columns and not clean.where(F.col("synthetic")).isEmpty()
    source = os.path.abspath(args.input)
    source = os.path.relpath(source, ROOT) if source.startswith(ROOT + os.sep) else os.path.basename(source)
    rows = run_tests(clean, dedup, load_trucks(spark, trucks_path))

    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, f"{tag}_statistical_tests.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_report(tag, source, synthetic, cleaning["output_rows"], cleaning, rows))
    print(f"Izveštaj: {path}")
    spark.stop()


if __name__ == "__main__":
    main()
