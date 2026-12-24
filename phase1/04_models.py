"""
SparkML modeli: M1 (klasifikacija izmene, `changed`), M2 (predvidjanje `final_truck`) i M2b
(`final_truck` samo za ture sa changed=True), sa dva skupa atributa (v1 i v2), i M3 (rangiranje parova
tura x kamion, vidi pipelines/ranking.py).

Vremenska podela: prvih 80% datuma je trening, poslednjih 20% test. Izbor modela radi se po validaciji
(poslednjih 20% datuma treninga); test se racuna tek posto je izbor gotov. Pokretanje:
  python phase1/04_models.py
  python phase1/04_models.py --input data/synthetic/tours_dirty.csv --tag synthetic_dirty
Izlaz: phase1/output/<tag>_models.md, <tag>_model_metrics.csv i data/models/<tag>/ (m1, m2, m2b, m3).
Sifarnik kamiona se cita iz trucks.csv pored ulaznog fajla (ili --trucks).
"""
import argparse
import os
import sys

import pandas as pd
from pyspark.ml.classification import LogisticRegression, RandomForestClassifier
from pyspark.ml.feature import IndexToString, StringIndexer
from pyspark.sql import functions as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pipelines import modeling as ml
from pipelines import ranking
from pipelines.cleaning import clean_tours, deduplicate
from pipelines.io import load_tours, load_trucks
from pipelines.spark_session import get_spark

FEATURE_SET_NAMES = ["v1", "v2"]


def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(f"{v:.3f}" if isinstance(v, float) else str(v) for v in row) + " |")
    return "\n".join(lines) + "\n"


def pandas_md(table):
    return md_table(list(table.columns), table.astype(object).values.tolist())


class Run:
    """Skuplja metrike u listu redova (model, task, metric, value, split)."""

    def __init__(self):
        self.rows = []

    def add(self, model, task, split, metrics):
        self.rows += [{"model": model, "task": task, "metric": k, "value": float(v), "split": split}
                      for k, v in metrics.items()]

    def get(self, model, split, metric, default=None):
        for r in self.rows:
            if (r["model"], r["split"], r["metric"]) == (model, split, metric):
                return r["value"]
        return default


# ---------- zadaci ----------

class M1Task:
    key, label, selection_metric = "m1", "M1", "pr_auc"

    def candidates(self):
        return {
            "logreg": lambda: LogisticRegression(weightCol="class_weight", maxIter=50, regParam=0.01),
            "rf": lambda: RandomForestClassifier(weightCol="class_weight", numTrees=50, maxDepth=8,
                                                 maxBins=32, seed=ml.SEED),
        }

    @staticmethod
    def with_label(df):
        return df.withColumn("label", F.col("changed").cast("double"))

    def fit(self, classifier, df, feature_set):
        weighted, _ = ml.add_class_weights(df)
        return {"model": ml.build_pipeline(classifier, feature_set).fit(self.with_label(weighted))}

    def evaluate(self, bundle, df):
        pred = bundle["model"].transform(self.with_label(df)).cache()
        metrics = ml.binary_metrics(pred)
        pred.unpersist()   # kes traje samo dok se racunaju metrike (8 GB RAM)
        return metrics, pred


class M2Task:
    """M2 (sve ture) ili M2b (samo ture sa changed=True; kamion naruciocu je tada iskljucen)."""
    selection_metric = "weighted_f1"

    def __init__(self, changed_only):
        self.changed_only = changed_only
        self.key, self.label = ("m2b", "M2b") if changed_only else ("m2", "M2")

    def candidates(self):
        return {
            "logreg": lambda: LogisticRegression(family="multinomial", maxIter=50, regParam=0.01),
            "rf": lambda: RandomForestClassifier(numTrees=50, maxDepth=8, maxBins=32, seed=ml.SEED),
        }

    def subset(self, df):
        return df.where("changed") if self.changed_only else df

    def fit(self, classifier, df, feature_set):
        df = self.subset(df)
        indexer = StringIndexer(inputCol="final_truck", outputCol="label", handleInvalid="keep").fit(df)
        model = ml.build_pipeline(classifier, feature_set).fit(indexer.transform(df))
        return {"model": model, "indexer": indexer}

    def evaluate(self, bundle, df):
        indexer = bundle["indexer"]
        labels = list(indexer.labels)
        pred = bundle["model"].transform(indexer.transform(self.subset(df)))
        array_col = None
        if self.changed_only:
            pred = ml.exclude_client_truck(pred, labels)
            array_col = "p_masked"
        # handleInvalid="keep" rezervise jos jedan indeks za nepoznate kamione
        pred = IndexToString(inputCol="prediction", outputCol="pred_truck", labels=labels + ["nepoznat"]).transform(pred).cache()
        metrics = m2_metrics(pred, array_col)
        pred.unpersist()
        return metrics, pred


def m2_metrics(pred, array_col=None):
    metrics = ml.multiclass_metrics(pred, "final_truck", "pred_truck")
    changed = pred.where("changed")
    metrics["accuracy_changed_only"] = ml.multiclass_metrics(changed, "final_truck", "pred_truck")["accuracy"]
    if "probability" in pred.columns:
        metrics["top3_accuracy"] = ml.top_k_accuracy(pred, 3, array_col=array_col)
        metrics["top3_accuracy_changed_only"] = ml.top_k_accuracy(changed, 3, array_col=array_col)
    return metrics


def run_task(task, feature_set, train, test, run):
    """Izbor po validaciji, pa konacno fitovanje na celom treningu i evaluacija na testu.

    Validacija: poslednjih 20% datuma treninga. Test se dodiruje tek posle izbora.
    Vraca (ime izabranog, {ime: bundle}, {ime: predikcije na testu}).
    """
    fit_part, validation, _ = ml.time_split(train)
    candidates = task.candidates()
    scores = {}
    for name, make in candidates.items():
        metrics, _ = task.evaluate(task.fit(make(), fit_part, feature_set), validation)
        run.add(f"{task.key}_{name}_{feature_set}", task.label, "validation", metrics)
        scores[name] = metrics[task.selection_metric]
    selected = max(scores, key=scores.get)

    bundles, test_preds = {}, {}
    for name, make in candidates.items():
        bundles[name] = task.fit(make(), train, feature_set)
        for split, df in (("train", train), ("test", test)):
            metrics, pred = task.evaluate(bundles[name], df)
            run.add(f"{task.key}_{name}_{feature_set}", task.label, split, metrics)
            if split == "test":
                test_preds[name] = pred
    return selected, bundles, test_preds


def run_baselines(train, test, run):
    for split, df in (("train", train), ("test", test)):
        run.add("m1_baseline_never_changed", "M1", split, ml.binary_metrics(ml.never_changed_baseline(df)))
    for key, label, changed_only in (("m2", "M2", False), ("m2b", "M2b", True)):
        base_train = train.where("changed") if changed_only else train
        mapping, fallback = ml.destination_mode(base_train)
        for split, df in (("train", train), ("test", test)):
            df = df.where("changed") if changed_only else df
            run.add(f"{key}_baseline_client_truck", label, split,
                    m2_metrics(df.withColumn("pred_truck", F.col("client_truck"))))
            with_mode = ml.apply_destination_baseline(df, mapping, fallback)
            run.add(f"{key}_baseline_dest_mode", label, split,
                    m2_metrics(with_mode.withColumn("pred_truck", F.col("baseline_truck"))))


# ---------- M3: rangiranje kandidata ----------

M3_METRICS = ["top1", "top3", "mrr"]


def m3_candidates():
    """(tip modela) x (trening nad svim turama ili samo nad izmenjenim bez kamiona naruciloca)."""
    classifiers = {
        "logreg": lambda: LogisticRegression(weightCol="class_weight", maxIter=50, regParam=0.01),
        "rf": lambda: RandomForestClassifier(weightCol="class_weight", numTrees=50, maxDepth=8,
                                             maxBins=32, seed=ml.SEED),
    }
    return {f"m3_{name}_{population}": (make, population)
            for name, make in classifiers.items() for population in ("all", "changed")}


def run_m3(data, history, trucks, run):
    """Izbor po MRR na validaciji, pa konacno fitovanje na treningu i evaluacija na testu."""
    pairs, filtering = ranking.candidate_pairs(data, trucks)
    pairs = ranking.add_candidate_features(pairs, history, trucks.count()).localCheckpoint()
    train, test, _ = ml.time_split(pairs)
    fit_part, validation, _ = ml.time_split(train)

    def n_changed(split):
        return split.where("changed").select("shipment_id").distinct().count()

    def fit(make, population, df):
        if population == "changed":
            df = ranking.changed_eval_pairs(df)
        return ml.build_pipeline(make(), "m3").fit(ranking.add_pair_weights(df))

    def evaluate(model, split):
        scored = ranking.score_pairs(model, ranking.changed_eval_pairs(split)).cache()
        metrics = ranking.ranking_metrics(scored, [("score", False)], n_changed(split))
        scored.unpersist()
        return metrics

    for split_name, split in (("validation", validation), ("test", test)):
        for rule, order in ranking.RULES.items():
            run.add(f"m3_rule_{rule}", "M3", split_name,
                    ranking.ranking_metrics(ranking.changed_eval_pairs(split), order, n_changed(split)))

    candidates = m3_candidates()
    for name, (make, population) in candidates.items():
        run.add(name, "M3", "validation", evaluate(fit(make, population, fit_part), validation))
    selected = max(candidates, key=lambda n: run.get(n, "validation", "mrr"))
    best_forest = max((n for n in candidates if "_rf_" in n), key=lambda n: run.get(n, "validation", "mrr"))

    models = {}
    for name, (make, population) in candidates.items():
        models[name] = fit(make, population, train)
        run.add(name, "M3", "test", evaluate(models[name], test))

    sample = models[best_forest].transform(test.limit(1))
    return {"filtering": filtering, "selected": selected, "model": models[selected], "best_forest": best_forest,
            "importances": ml.feature_importances(models[best_forest], sample,
                                                  columns=ml.CANDIDATE_CATEGORICAL + ml.CANDIDATE_NUMERIC),
            "n_test_tours": n_changed(test), "n_validation_tours": n_changed(validation)}


def m3_section(run, m3, m2b_name):
    def table(names, split):
        return md_table(["model ili pravilo"] + M3_METRICS,
                        [[n] + [run.get(n, split, m) for m in M3_METRICS] for n in names])

    rules = [f"m3_rule_{r}" for r in ranking.RULES]
    names = list(m3_candidates())
    selected = m3["selected"]
    model_mrr = run.get(selected, "test", "mrr")
    best_rule = max(rules, key=lambda n: run.get(n, "test", "mrr"))
    rule_mrr = run.get(best_rule, "test", "mrr")
    diff = model_mrr - rule_mrr
    verdict = ("praktično isti kao najbolje pravilo" if abs(diff) < 0.01
               else "bolji od najboljeg pravila" if diff > 0 else "lošiji od najboljeg pravila")
    f = m3["filtering"]
    return [
        "## M3: rangiranje kandidata (tura x kamion)\n",
        (f"Za svaku turu pravi se red po kamionu; oznaka je `kamion == final_truck`. **Tvrdo pravilo** "
         f"(`pallets > pallet_spots`) izbacilo je {f['removed']} od {f['all_pairs']} parova "
         f"({f['removed'] / f['all_pairs']:.1%}); konačni kamion je izbačen kod {f['removed_final_truck']} tura.\n"),
        ("Atributi kandidata: " + ", ".join(f"`{c}`" for c in ml.CANDIDATE_NUMERIC + ml.CANDIDATE_CATEGORICAL)
         + ". Računaju se samo iz dodele naručioca tog dana i konačnih dodela prethodnih dana (poseban test).\n"),
        (f"Evaluacija je **po turi, samo nad izmenjenim turama i bez kamiona naručioca** (test: "
         f"{m3['n_test_tours']} tura, validacija: {m3['n_validation_tours']}). Izjednačeni kandidati dele mesta "
         "(očekivana vrednost pri nasumičnom redosledu). Varijante `_all` treniraju nad parovima svih tura, a "
         "`_changed` samo nad izmenjenim bez kamiona naručioca.\n"),
        "### Test: pravila (baseline) i modeli\n",
        table(rules + names, "test"),
        f"### Validacija (po MRR je izabran `{selected}`)\n",
        table(rules + names, "validation"),
        (f"Izabrani model ima MRR {model_mrr:.3f}, a najbolje pravilo na testu (`{best_rule}`) {rule_mrr:.3f} "
         f"(razlika {diff:+.3f}): model je {verdict}. Za poređenje, M2b ({m2b_name}) na istom testu ima top-3 "
         f"{run.get(m2b_name, 'test', 'top3_accuracy'):.3f}, a M3 {run.get(selected, 'test', 'top3'):.3f} "
         "(M3 uz to ne razmatra kandidate koji ne primaju palete).\n"),
        ("**Napomena:** pravila dodele u generatoru (paletna mesta, izbor zamene po mestima i kilometraži, "
         "slobodan kamion) prave ovakav rezultat očekivanim: atributi i pravila-baseline-ovi opisuju upravo ono "
         "po čemu generator bira. Na pravim podacima sve se mora ponovo proveriti.\n"),
        f"### Važnost atributa ({m3['best_forest']}, orijentaciono)\n",
        md_table(["atribut", "važnost"], [[k, v] for k, v in m3["importances"]]),
    ]


# ---------- izvestaj ----------

def version_summary(run, sel):
    """Poredjenje v1 i v2 na testu po glavnoj metrici svakog zadatka, iz izmerenih vrednosti."""
    lines, worse = [], []
    for task, label, metric in (("m1", "M1", "pr_auc"), ("m2", "M2", "accuracy"), ("m2b", "M2b", "accuracy")):
        v1, v2 = (run.get(f"{task}_{sel[task, fs]}_{fs}", "test", metric) for fs in FEATURE_SET_NAMES)
        diff = v2 - v1
        verdict = "bolje" if diff > 0.01 else "lošije" if diff < -0.01 else "praktično bez promene"
        lines.append(f"- {label} ({metric}): {v1:.3f} → {v2:.3f}, sa v2 {verdict}.")
        if diff <= 0.01:
            worse.append(label)
    text = "\n".join(lines) + "\n"
    if worse:
        text += (f"\nZa {', '.join(worse)} očekivano poboljšanje **nije** dobijeno. Moguće objašnjenje (nije provereno): "
                 "atributi v2 opisuju samo kamion naručioca, a za izbor zamene trebaju podaci o svakom kandidatu "
                 "(da li je slobodan, koliko ima km); takav pristup je M3 (odeljak niže). Uz to je validacioni skup "
                 "za M2b mali, pa je izbor modela nesiguran.\n")
    return text


def build_report(ctx):
    run = ctx["run"]
    sel = ctx["selected"]   # (zadatak, skup atributa) -> ime kandidata

    def value(model, split, metric):
        v = run.get(model, split, metric)
        return "-" if v is None else v

    def metrics_table(task, fs, metrics, split="test", with_baselines=True):
        names = [f"{task}_{c}_{fs}" for c in ("logreg", "rf")]
        if with_baselines:
            names = (["m1_baseline_never_changed"] if task == "m1"
                     else [f"{task}_baseline_client_truck", f"{task}_baseline_dest_mode"]) + names
        return md_table(["model"] + metrics, [[n] + [value(n, split, m) for m in metrics] for n in names])

    m1_cmp, m2_cmp = ["pr_auc", "recall", "f1"], ["accuracy", "top3_accuracy", "accuracy_changed_only"]
    m2b_cmp = ["accuracy", "top3_accuracy"]
    m1_all = ["roc_auc", "pr_auc", "precision", "recall", "f1", "accuracy"]
    m2_all = ["accuracy", "weighted_f1", "top3_accuracy", "accuracy_changed_only", "top3_accuracy_changed_only"]

    def compare(task, metrics, baseline_names):
        rows = []
        for b in baseline_names:
            rows.append([b, "-", "-"] + [value(b, "test", m) for m in metrics])
        for fs in FEATURE_SET_NAMES:
            name = f"{task}_{sel[task, fs]}_{fs}"
            rows.append([name, fs, sel[task, fs]] + [value(name, "test", m) for m in metrics])
        return md_table(["model", "atributi", "izabrano po validaciji"] + metrics, rows)

    def validation_table(task):
        rows = []
        metric = {"m1": "pr_auc"}.get(task, "weighted_f1")
        for fs in FEATURE_SET_NAMES:
            for c in ("logreg", "rf"):
                rows.append([f"{task}_{c}_{fs}", fs, value(f"{task}_{c}_{fs}", "validation", metric),
                             "da" if sel[task, fs] == c else ""])
        return md_table(["model", "atributi", metric + " (validacija)", "izabran"], rows)

    v2_sel = {t: f"{t}_{sel[t, 'v2']}_v2" for t in ("m1", "m2", "m2b")}
    out = [f"# Modeli M1, M2, M2b i M3: {ctx['tag']}\n",
           "> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**\n",
           ("Efekti koje modeli pronalaze (veza težine i izmene, uticaj opterećenja dana, paletna mesta, ravnomerna "
            "kilometraža) **ugrađeni su u generator podataka**. Zato metrike ne govore ništa o stvarnim turama. "
            "Njihova svrha je da pokažu da pipeline radi od učitavanja do evaluacije; prave brojke dolaze tek sa "
            "pravim podacima.\n"),
           f"Izvor: `{ctx['source']}`; redova posle čišćenja: {ctx['rows']}.\n",
           "## Podela podataka i izbor modela\n",
           (f"Podela je **vremenska**: prvih 80% datuma je trening ({ctx['train_dates']} dana, do {ctx['last_train']}, "
            f"{ctx['n_train']} tura), poslednjih 20% je test ({ctx['test_dates']} dana, {ctx['n_test']} tura).\n"),
           ("Razlog: model će se koristiti da predviđa buduće ture na osnovu prošlih. Nasumična podela bi mešala "
            "dane, pa bi model u treningu video ture iz istih dana (i iste nedelje i meseca) koje kasnije ocenjuje. "
            "Tako bi informacija iz budućnosti curila u trening i metrike bi bile preoptimistične.\n"),
           ("**Izbor modela** (LogisticRegression ili RandomForest) radi se po **validaciji**: poslednjih 20% datuma "
            "treninga. Izabrani i ostali kandidati se zatim ponovo fituju na celom treningu, a test se računa tek "
            "posle izbora, pa nije korišćen za odlučivanje. Kriterijum: PR-AUC za M1, weighted F1 za M2 i M2b.\n"),
           f"Udeo izmena: trening {ctx['train_rate']:.1%}, test {ctx['test_rate']:.1%}.\n",
           "## Prediktori\n",
           ("**v1:** " + ", ".join(f"`{c}`" for c in ml.FEATURE_COLUMNS) + ". `day_tours` je broj tura tog dana "
            "(posle uklanjanja duplikata, pre ostalog čišćenja).\n")]
    out += [("**v2** = v1 + atributi iz pravila dodele: " + ", ".join(f"`{c}`" for c in ml.ASSIGNMENT_FEATURES) + ". "
             "Računaju se samo iz dodele naručioca i iz **konačnih dodela prethodnih dana**; ishod tekuće ili "
             "budućih tura nikad ne ulazi (to proverava poseban test).\n"),
            ("Ishodi (`final_truck`, `final_driver`, `changed`) nisu prediktori. **Otvoreno pitanje za stvarne "
             "podatke:** kolona `is_double` nije korišćena, jer ne znamo da li je poznata u trenutku objave ture; "
             "ona zavisi od konačne dodele, pa bi mogla da otkrije ishod.\n"),
            ("**Drugo otvoreno pitanje:** `day_tours`, `client_truck_tours_that_day` i `overlaps_other_client_tour` "
             "pretpostavljaju da su sve ture tog dana poznate pre podele. Ako ture stižu u talasima i deli se posle "
             "svakog, ovi atributi smeju da koriste samo dotad pristigle ture.\n"),
            ("Sve transformacije (StringIndexer sa `handleInvalid=\"keep\"`, OneHotEncoder, Imputer, VectorAssembler) "
             "su u jednom `ml.Pipeline`-u koji se fituje samo na treningu.\n"),
            "## v1 atributi naspram v2 atributa (test)\n",
            ("**Napomena:** v2 atributi prate pravila dodele koja su **ugrađena u generator** (paletna mesta, "
             "izbor zamene po kilometraži), pa je poboljšanje očekivano. Ono dokazuje da atributi hvataju pravila, "
             "a ne da bi isto važilo na stvarnim podacima.\n"),
            version_summary(run, sel),
            "**M1** (klasa „izmenjeno“):\n",
            compare("m1", m1_cmp, ["m1_baseline_never_changed"]),
            "**M2** (konačni kamion, sve ture):\n",
            compare("m2", m2_cmp, ["m2_baseline_client_truck", "m2_baseline_dest_mode"]),
            ("**M2b** (konačni kamion, samo ture sa `changed = True`; verovatnoća kamiona naručioca je isključena, "
             "jer se konačni kamion tada sigurno razlikuje od njega):\n"),
            compare("m2b", m2b_cmp, ["m2b_baseline_client_truck", "m2b_baseline_dest_mode"]),
            "## Izbor po validaciji\n",
            "**M1:**\n", validation_table("m1"), "**M2:**\n", validation_table("m2"), "**M2b:**\n", validation_table("m2b"),
            "## M1: detalji (v2, test)\n",
            md_table(["model"] + m1_all, [[n] + [value(n, "test", m) for m in m1_all]
                                          for n in ["m1_baseline_never_changed", "m1_logreg_v2", "m1_rf_v2"]]),
            ("**Zašto accuracy zavara:** klase su neuravnotežene, pa baseline koji uvek kaže „nije izmenjeno“ ima "
             f"accuracy {value('m1_baseline_never_changed', 'test', 'accuracy'):.3f}, a recall "
             f"{value('m1_baseline_never_changed', 'test', 'recall'):.3f}: ne pronalazi nijednu izmenu. Zato su glavne "
             "metrike PR-AUC, recall i F1 za klasu „izmenjeno“. LogisticRegression i RandomForest koriste težine klasa.\n"),
            f"### Matrica konfuzije na testu: {v2_sel['m1']}\n",
            md_table(["", "predviđeno: ne", "predviđeno: da"],
                     [["stvarno: ne", ctx["cm"]["tn"], ctx["cm"]["fp"]], ["stvarno: da", ctx["cm"]["fn"], ctx["cm"]["tp"]]]),
            f"### Propuštene izmene (false negative), model {v2_sel['m1']}\n",
            "Udeo stvarnih izmena koje model nije prepoznao, po grupama (test):\n",
            pandas_md(ctx["fn_profile"]),
            "## M2: detalji (v2, test)\n",
            metrics_table("m2", "v2", m2_all),
            ("Kolone `*_changed_only` su računate samo nad turama gde je konačni kamion različit od kamiona naručioca; "
             "tu se model zaista dokazuje, jer baseline „isti kamion“ tu nikad ne pogađa. Baseline-ovi daju samo jedan "
             "odgovor, pa nemaju top-3.\n"),
            ctx["m2_summary"],
            f"### 10 najčešćih grešaka (kamion naručioca → pogrešno predviđen kamion), model {v2_sel['m2']}\n",
            ("Parovi gde je predviđeni kamion isti kao kamion naručioca znače propuštenu zamenu: model je ostavio "
             "dodelu naručioca, a konačni kamion je bio drugi.\n"),
            pandas_md(ctx["confusions"]),
            f"### Tačnost po destinaciji (test), model {v2_sel['m2']}\n",
            pandas_md(ctx["by_dest"]),
            "## M2b: detalji (v2, test)\n",
            metrics_table("m2b", "v2", ["accuracy", "weighted_f1", "top3_accuracy"]),
            f"### 10 najčešćih grešaka, model {v2_sel['m2b']}\n",
            pandas_md(ctx["confusions_b"]),
            "## Važnost atributa (random forest, v2, orijentaciono)\n",
            "Zbir važnosti po izvornom atributu. Pokazuje šta je model koristio, a ne šta uzrokuje izmenu.\n",
            "**M1:**\n", md_table(["atribut", "važnost"], [[k, v] for k, v in ctx["imp_m1"]]),
            "**M2:**\n", md_table(["atribut", "važnost"], [[k, v] for k, v in ctx["imp_m2"]]),
            *m3_section(run, ctx["m3"], v2_sel["m2b"]),
            "## Ograničenja i oprez\n",
            ("- **Podaci su sintetički**; pravila (paletna mesta, meka nosivost, preklapanje tura, izbor zamene po "
             "kilometraži, nasumične izmene) su ugrađena u generator, pa model „otkriva“ ono što je u njega uneto."),
            ("- Test je kratak vremenski period (poslednjih 20% dana), pa su procene nesigurne; nema ponavljanja "
             "podele ni intervala poverenja. Validacioni skup je još kraći (poslednjih 20% treninga)."),
            ("- Važnost atributa je samo orijentacija; korelirani atributi (npr. težina i broj paleta, kamion i "
             "vozač, kilometraža kamiona i vozača) dele važnost."),
            "- Model pokazuje povezanost, ne uzročnost.",
            ("- Hiperparametri su mali i fiksni (numTrees = 50, maxDepth = 8, local[2], 8 GB RAM) i nisu podešavani "
             "osim izbora između dva tipa modela."),
            ("- Kilometraža kamiona i vozača je u sintetičkim podacima ista (jedan vozač po kamionu); u stvarnim "
             "podacima se razlikuje."),
            "- Prag odluke je podrazumevan (0.5); za M1 se može menjati zavisno od cene propuštene izmene.\n"]
    return "\n".join(out)


def m2_summary(run, best):
    """Jedna recenica: poredjenje najboljeg modela sa baseline-om "isti kamion" na testu."""
    model_acc = run.get(best, "test", "accuracy")
    base_acc = run.get("m2_baseline_client_truck", "test", "accuracy")
    changed_acc = run.get(best, "test", "accuracy_changed_only")
    diff = model_acc - base_acc
    if abs(diff) < 0.01:
        verdict = "je praktično isti kao baseline (razlika manja od 0.01)"
    else:
        verdict = "nadmašuje baseline" if diff > 0 else "ne nadmašuje baseline"
    return (f"Najbolji model ({best}) ima tačnost {model_acc:.3f}, baseline „isti kamion“ {base_acc:.3f} "
            f"(razlika {diff:+.3f}); po tačnosti model {verdict}. "
            f"Nad turama gde je dodela izmenjena tačnost modela je {changed_acc:.3f}.\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=os.path.join(ROOT, "data", "synthetic", "tours.csv"))
    ap.add_argument("--trucks", help="sifarnik kamiona (podrazumevano trucks.csv pored ulaza)")
    ap.add_argument("--tag", help="oznaka skupa u nazivima izlaza (podrazumevano ime fajla)")
    ap.add_argument("--out", default=os.path.join(ROOT, "phase1", "output"))
    ap.add_argument("--models-dir", default=os.path.join(ROOT, "data", "models"))
    args = ap.parse_args()
    if not os.path.isfile(args.input):
        ap.error(f"ulazni fajl ne postoji: {args.input}")
    trucks_path = args.trucks or os.path.join(os.path.dirname(os.path.abspath(args.input)), "trucks.csv")
    if not os.path.isfile(trucks_path):
        ap.error(f"sifarnik kamiona ne postoji: {trucks_path}")
    tag = args.tag or os.path.splitext(os.path.basename(args.input))[0]

    spark = get_spark()
    raw = load_tours(spark, args.input)
    clean, _ = clean_tours(raw)
    dedup = deduplicate(raw).cache()
    data = ml.add_day_tours(clean, dedup)
    data = ml.add_assignment_features(data, load_trucks(spark, trucks_path), history=dedup)
    # materijalizacija odseca dugacak plan izracunavanja atributa, koji bi inace pratio svaki fit
    data = data.localCheckpoint()
    train, test, last_train = ml.time_split(data)
    train, test = train.cache(), test.cache()

    run = Run()
    tasks = [M1Task(), M2Task(False), M2Task(True)]
    selected, bundles, preds = {}, {}, {}
    for task in tasks:
        for fs in FEATURE_SET_NAMES:
            best, bundles[task.key, fs], preds[task.key, fs] = run_task(task, fs, train, test, run)
            selected[task.key, fs] = best
            print(f"{task.label} {fs}: izabran {best}")
    run_baselines(train, test, run)

    # modeli (v2) se cuvaju bez ishoda: PipelineModel cita samo prediktore
    base = os.path.join(args.models_dir, tag)
    for task in tasks:
        bundle = bundles[task.key, "v2"][selected[task.key, "v2"]]
        bundle["model"].write().overwrite().save(os.path.join(base, task.key))
        if "indexer" in bundle:
            bundle["indexer"].write().overwrite().save(os.path.join(base, f"{task.key}_label_indexer"))

    def v2_pred(key):
        return preds[key, "v2"][selected[key, "v2"]]

    source = os.path.abspath(args.input)
    source = os.path.relpath(source, ROOT) if source.startswith(ROOT + os.sep) else os.path.basename(source)
    n_train, n_test = train.count(), test.count()
    m1_name = f"m1_{selected['m1', 'v2']}_v2"
    ctx = {
        "run": run, "tag": tag, "source": source, "rows": n_train + n_test, "n_train": n_train, "n_test": n_test,
        "last_train": last_train, "train_dates": train.select("date").distinct().count(),
        "test_dates": test.select("date").distinct().count(),
        "train_rate": train.agg(F.avg(F.col("changed").cast("int"))).first()[0],
        "test_rate": test.agg(F.avg(F.col("changed").cast("int"))).first()[0],
        "selected": selected,
        "cm": {k: int(run.get(m1_name, "test", k)) for k in ("tp", "fp", "fn", "tn")},
        "fn_profile": ml.false_negative_profile(v2_pred("m1")),
        "confusions": ml.top_confusions(v2_pred("m2")),
        "confusions_b": ml.top_confusions(v2_pred("m2b")),
        "by_dest": ml.accuracy_by_destination(v2_pred("m2")),
        "imp_m1": ml.feature_importances(bundles["m1", "v2"]["rf"]["model"], preds["m1", "v2"]["rf"]),
        "imp_m2": ml.feature_importances(bundles["m2", "v2"]["rf"]["model"], preds["m2", "v2"]["rf"]),
        "m2_summary": m2_summary(run, f"m2_{selected['m2', 'v2']}_v2"),
    }
    spark.catalog.clearCache()   # M3 ima ~16 puta vise redova; prethodni kes vise nije potreban (8 GB RAM)
    ctx["m3"] = run_m3(data, dedup, load_trucks(spark, trucks_path), run)
    ctx["m3"]["model"].write().overwrite().save(os.path.join(base, "m3"))
    os.makedirs(args.out, exist_ok=True)
    report_path = os.path.join(args.out, f"{tag}_models.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(build_report(ctx))
    pd.DataFrame(run.rows)[["model", "task", "metric", "value", "split"]].to_csv(
        os.path.join(args.out, f"{tag}_model_metrics.csv"), index=False)
    print(f"Izveštaj: {report_path}")
    spark.stop()


if __name__ == "__main__":
    main()
