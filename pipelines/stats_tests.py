"""Statisticki testovi za hipoteze iz docs/sema_i_pitanja.md (H1-H5).

Agregiranje radi Spark; scipy dobija samo male tabele ili skalare. Funkcije primaju ocisceni
DataFrame (vidi pipelines.cleaning.clean_tours). Svi p su dvostrani; smer efekta je u
rezultatu (znak veličine efekta).
"""
import math

from pyspark.sql import Window
from pyspark.sql import functions as F
from scipy import stats


def chi2_changed_by_group(df, col):
    """H2: da li udeo izmena zavisi od kategorijske kolone (day_of_week, month)?

    Hi-kvadrat test nezavisnosti nad tabelom kontingencije grupa x changed (bez Yates-ove
    korekcije, da bi Cramerov V odgovarao izracunatoj statistici).
    Vraca chi2, p, dof, cramers_v i n.
    """
    counts = (df.where(F.col(col).isNotNull() & F.col("changed").isNotNull())
              .groupBy(col, "changed").count().toPandas())
    table = counts.pivot_table(index=col, columns="changed", values="count", fill_value=0)
    if table.shape[0] < 2 or table.shape[1] < 2:
        raise ValueError(f"za test treba bar dve grupe u '{col}' i obe klase 'changed'")
    chi2, p, dof, _ = stats.chi2_contingency(table.values, correction=False)
    n = int(table.values.sum())
    cramers_v = math.sqrt(chi2 / (n * (min(table.shape) - 1)))
    return {"chi2": float(chi2), "p": float(p), "dof": int(dof), "cramers_v": cramers_v, "n": n}


def mannwhitney_by_changed(df, col):
    """H1: da li su izmenjene ture (changed=1) drugacije po numerickoj koloni od neizmenjenih?

    Mann-Whitney U se racuna u Spark-u iz rangova (prozor funkcija nad razlicitim vrednostima,
    srednji rang za izjednacene vrednosti); na drajver stizu samo skalari. Prozor bez
    particije radi u jednoj particiji, sto je prihvatljivo za ovaj obim podataka.
    p-vrednost je asimptotska, sa korekcijom za izjednacene vrednosti i za neprekidnost,
    isto kao scipy.stats.mannwhitneyu(method="asymptotic").

    Vraca u (za changed=1), p, effect_size (rank-biserial, od -1 do 1; pozitivno znaci da
    izmenjene ture imaju vece vrednosti), n_changed i n_unchanged.
    """
    valid = df.where(F.col(col).isNotNull() & ~F.isnan(col) & F.col("changed").isNotNull())
    values = (valid.groupBy(col)
              .agg(F.count("*").alias("t"), F.sum(F.col("changed").cast("int")).alias("c1")))
    before = Window.orderBy(col).rowsBetween(Window.unboundedPreceding, -1)
    ranked = (values.withColumn("before", F.coalesce(F.sum("t").over(before), F.lit(0)))
              .withColumn("mid_rank", F.col("before") + (F.col("t") + 1) / 2))
    row = ranked.agg(F.sum(F.col("c1") * F.col("mid_rank")).alias("rank_sum"),
                     F.sum("c1").alias("n1"),
                     F.sum("t").alias("n"),
                     F.sum(F.pow(F.col("t").cast("double"), 3) - F.col("t")).alias("ties")).first()
    n1, n = int(row["n1"] or 0), int(row["n"] or 0)
    n2 = n - n1
    if n1 == 0 or n2 == 0:
        raise ValueError("za test treba bar jedna izmenjena i jedna neizmenjena tura")

    u = row["rank_sum"] - n1 * (n1 + 1) / 2
    mean = n1 * n2 / 2
    variance = n1 * n2 / 12 * ((n + 1) - row["ties"] / (n * (n - 1)))
    if variance <= 0:
        p = 1.0  # sve vrednosti su iste
    else:
        z = (max(u, n1 * n2 - u) - mean - 0.5) / math.sqrt(variance)
        p = min(1.0, 2 * stats.norm.sf(z))
    return {"u": float(u), "p": float(p), "effect_size": 2 * u / (n1 * n2) - 1,
            "n_changed": n1, "n_unchanged": n2}


def spearman_load_vs_change(df, load_df=None):
    """H4: da li udeo izmena raste sa brojem tura u danu?

    Spearmanova korelacija preko dana izmedju broja tura i udela izmena.
    Udeo izmena se racuna iz df (ocisceni redovi). Broj tura se racuna iz load_df
    (deduplicirane ture pre ostalog ciscenja, jer je i tura sa praznom tezinom vozena);
    ako nije dat, koristi se df. Dani bez ijednog reda u df se izostavljaju.

    Vraca rho (= effect_size), p i n_days.
    """
    rates = df.groupBy("date").agg(F.avg(F.col("changed").cast("int")).alias("change_rate"))
    load = (df if load_df is None else load_df).groupBy("date").agg(F.count("*").alias("n_tours"))
    daily = rates.join(load, "date").dropna().toPandas()  # jedan red po danu
    if len(daily) < 3:
        raise ValueError("za test treba bar 3 dana")
    rho, p = stats.spearmanr(daily["n_tours"], daily["change_rate"])
    return {"rho": float(rho), "p": float(p), "effect_size": float(rho), "n_days": len(daily)}


def binary_association(df, col):
    """H3: da li je izmena povezana sa binarnom kolonom col (0/1), npr. pallet_overflow?

    Tabela 2x2 (col x changed). Ako je neka ocekivana frekvencija manja od 5 koristi se Fisherov egzaktni
    test, inace hi-kvadrat (bez Yates-ove korekcije). Velicina efekta je phi (sa znakom: pozitivno znaci
    da je izmena cesca kad je col = 1).
    Vraca test, statistic, p, effect_size (phi), rate_1, rate_0 (udeo izmena), n_1 i n_0.
    """
    counts = {(int(r[col]), bool(r["changed"])): r["count"]
              for r in (df.where(F.col(col).isNotNull() & F.col("changed").isNotNull())
                        .groupBy(col, "changed").count().collect())}
    table = [[counts.get((1, True), 0), counts.get((1, False), 0)],
             [counts.get((0, True), 0), counts.get((0, False), 0)]]
    (a, b), (c, d) = table
    n_1, n_0, changed, unchanged = a + b, c + d, a + c, b + d
    if min(n_1, n_0, changed, unchanged) == 0:
        raise ValueError(f"za test trebaju obe vrednosti kolone '{col}' i obe klase 'changed'")
    chi2, p, _, expected = stats.chi2_contingency(table, correction=False)
    if expected.min() < 5:
        odds_ratio, p = stats.fisher_exact(table)
        test, statistic = "Fisher", float(odds_ratio)
    else:
        test, statistic = "hi-kvadrat", float(chi2)
    phi = (a * d - b * c) / math.sqrt(n_1 * n_0 * changed * unchanged)
    return {"test": test, "statistic": statistic, "p": float(p), "effect_size": phi,
            "rate_1": a / n_1, "rate_0": c / n_0, "n_1": n_1, "n_0": n_0}


def mean_below_zero(df, col):
    """H5: da li se prosek kolone razlikuje od 0 (npr. km zamenskog kamiona minus prosek flote)?

    t-test za jedan uzorak (dvostrani); velicina efekta je Cohenov d = prosek / standardna devijacija.
    Spark racuna n, prosek i devijaciju, pa na drajver stizu samo skalari.
    """
    row = (df.where(F.col(col).isNotNull())
           .agg(F.count(col).alias("n"), F.mean(col).alias("mean"), F.stddev_samp(col).alias("sd")).first())
    n, mean, sd = row["n"], row["mean"], row["sd"]
    if n < 2 or not sd:
        raise ValueError("za t-test trebaju bar dve razlicite vrednosti")
    t = mean / (sd / math.sqrt(n))
    return {"t": float(t), "p": float(2 * stats.t.sf(abs(t), n - 1)), "effect_size": mean / sd,
            "mean": float(mean), "n": int(n)}
