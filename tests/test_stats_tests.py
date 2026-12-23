"""Testovi statistickih funkcija na malim, rucno izracunatim primerima."""
from datetime import date, timedelta

import pytest
from pyspark.sql.types import StructField, StructType
from scipy import stats

from pipelines import stats_tests
from pipelines.io import TOUR_TYPES


def make_df(spark, columns, rows):
    return spark.createDataFrame(rows, StructType([StructField(c, TOUR_TYPES[c]) for c in columns]))


def test_chi2_changed_by_group(spark):
    # grupa 1: 30 izmenjenih i 70 neizmenjenih; grupa 2: 10 i 90
    rows = ([(0, True)] * 30 + [(0, False)] * 70 + [(1, True)] * 10 + [(1, False)] * 90)
    r = stats_tests.chi2_changed_by_group(make_df(spark, ["day_of_week", "changed"], rows), "day_of_week")
    # ocekivano: 20 izmenjenih i 80 neizmenjenih po grupi -> chi2 = 2*(100/20) + 2*(100/80) = 12.5
    assert r["chi2"] == pytest.approx(12.5)
    assert r["dof"] == 1
    assert r["n"] == 200
    assert r["cramers_v"] == pytest.approx((12.5 / 200) ** 0.5)  # 0.25
    assert r["p"] == pytest.approx(stats.chi2.sf(12.5, 1))


def test_chi2_needs_two_groups(spark):
    df = make_df(spark, ["day_of_week", "changed"], [(0, True), (0, False)])
    with pytest.raises(ValueError):
        stats_tests.chi2_changed_by_group(df, "day_of_week")


@pytest.mark.parametrize("changed, unchanged, u, effect", [
    ([4.0, 5.0, 6.0], [1.0, 2.0, 3.0], 9.0, 1.0),    # sve izmenjene vece: U = n1*n2
    ([1.0, 2.0], [2.0, 3.0], 0.5, -0.75),            # izjednacena vrednost 2: rangovi 1, 2.5, 2.5, 4
])
def test_mannwhitney_by_changed(spark, changed, unchanged, u, effect):
    rows = [(v, True) for v in changed] + [(v, False) for v in unchanged]
    r = stats_tests.mannwhitney_by_changed(make_df(spark, ["weight_kg", "changed"], rows), "weight_kg")
    assert r["u"] == pytest.approx(u)
    assert r["effect_size"] == pytest.approx(effect)
    assert (r["n_changed"], r["n_unchanged"]) == (len(changed), len(unchanged))
    expected = stats.mannwhitneyu(changed, unchanged, method="asymptotic")
    assert r["u"] == pytest.approx(expected.statistic)
    assert r["p"] == pytest.approx(expected.pvalue)


def test_mannwhitney_matches_scipy_on_larger_sample(spark):
    # 40 vrednosti sa mnogo izjednacenih (celi brojevi 1-9)
    changed = [float((i * 7) % 9 + 1) for i in range(20)]
    unchanged = [float((i * 5) % 7 + 1) for i in range(20)]
    rows = [(v, True) for v in changed] + [(v, False) for v in unchanged]
    r = stats_tests.mannwhitney_by_changed(make_df(spark, ["weight_kg", "changed"], rows), "weight_kg")
    expected = stats.mannwhitneyu(changed, unchanged, method="asymptotic")
    assert r["u"] == pytest.approx(expected.statistic)
    assert r["p"] == pytest.approx(expected.pvalue)


def day_rows(changed_per_day):
    """Dan i ima i tura; changed_per_day[i-1] od njih je izmenjeno."""
    start = date(2024, 1, 1)
    rows = []
    for i, changed in enumerate(changed_per_day, start=1):
        rows += [(start + timedelta(days=i), k < changed) for k in range(i)]
    return rows


def test_spearman_load_vs_change(spark):
    # tura po danu 1..5, izmenjenih 0, 1, 1, 2, 4 -> udeli 0, .5, .333, .5, .8
    df = make_df(spark, ["date", "changed"], day_rows([0, 1, 1, 2, 4]))
    r = stats_tests.spearman_load_vs_change(df)
    # rangovi: x = 1..5, y = 1, 3.5, 2, 3.5, 5 -> rho = 8 / sqrt(10 * 9.5)
    assert r["rho"] == pytest.approx(8 / 95 ** 0.5)
    assert r["n_days"] == 5
    assert r["p"] == pytest.approx(stats.spearmanr([1, 2, 3, 4, 5], [0, .5, 1 / 3, .5, .8]).pvalue)


def test_spearman_uses_load_df_for_tour_counts(spark):
    df = make_df(spark, ["date", "changed"], day_rows([0, 1, 1, 2, 4]))
    # u deduplicirani skup ulazi jos jedna (kasnije uklonjena) tura prvog dana: broj tura 2, 2, 3, 4, 5
    load = make_df(spark, ["date"], [(r[0],) for r in day_rows([0, 1, 1, 2, 4])] + [(date(2024, 1, 2),)])
    r = stats_tests.spearman_load_vs_change(df, load)
    assert r["rho"] == pytest.approx(6.75 / 9.5)
