"""
SparkML modeli: M1 (klasifikacija izmene, `changed`) i M2 (predvidjanje `final_truck`).

Vremenska podela (prvih 80% datuma trening, poslednjih 20% test), baseline-ovi, poredjenje
modela i analiza gresaka. Pokretanje:
  python phase1/04_models.py
  python phase1/04_models.py --input data/synthetic/tours_dirty.csv --tag synthetic_dirty
Izlaz: phase1/output/<tag>_models.md, <tag>_model_metrics.csv i data/models/<tag>/ (m1, m2).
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
from pipelines.cleaning import clean_tours, deduplicate
from pipelines.io import load_tours
from pipelines.spark_session import get_spark


def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(f"{v:.3f}" if isinstance(v, float) else str(v) for v in row) + " |")
    return "\n".join(lines) + "\n"


def pandas_md(table):
    return md_table(list(table.columns), table.astype(object).values.tolist())


def with_label(df):
    return df.withColumn("label", F.col("changed").cast("double"))


class Run:
    """Skuplja metrike u listu redova (model, task, metric, value, split)."""

    def __init__(self):
        self.rows = []

    def add(self, model, task, split, metrics):
        self.rows += [{"model": model, "task": task, "metric": k, "value": float(v), "split": split}
                      for k, v in metrics.items()]

    def get(self, model, split, metric):
        return next(r["value"] for r in self.rows
                    if (r["model"], r["split"], r["metric"]) == (model, split, metric))


def run_m1(train, test, run):
    train_w, _ = ml.add_class_weights(train)
    train_l, test_l = with_label(train_w), with_label(test)
    classifiers = {
        "m1_logreg": LogisticRegression(weightCol="class_weight", maxIter=50, regParam=0.01),
        "m1_rf": RandomForestClassifier(weightCol="class_weight", numTrees=50, maxDepth=8,
                                        maxBins=32, seed=ml.SEED),
    }
    models, preds = {}, {}
    for name, classifier in classifiers.items():
        models[name] = ml.build_pipeline(classifier).fit(train_l)
        for split, df in (("train", train_l), ("test", test_l)):
            preds[name, split] = models[name].transform(df).cache()
            run.add(name, "M1", split, ml.binary_metrics(preds[name, split]))

    for split, df in (("train", train), ("test", test)):
        run.add("m1_baseline_never_changed", "M1", split, ml.binary_metrics(ml.never_changed_baseline(df)))
    best = max(models, key=lambda m: run.get(m, "test", "pr_auc"))
    return models, preds, best


def run_m2(train, test, run):
    indexer = StringIndexer(inputCol="final_truck", outputCol="label", handleInvalid="keep").fit(train)
    # handleInvalid="keep" rezervise jos jedan indeks za nepoznate kamione
    labels = list(indexer.labels) + ["nepoznat"]
    decode = IndexToString(inputCol="prediction", outputCol="pred_truck", labels=labels)
    train_l, test_l = indexer.transform(train), indexer.transform(test)
    classifiers = {
        "m2_logreg": LogisticRegression(family="multinomial", maxIter=50, regParam=0.01),
        "m2_rf": RandomForestClassifier(numTrees=50, maxDepth=8, maxBins=32, seed=ml.SEED),
    }

    def evaluate(model_name, pred, split):
        metrics = ml.multiclass_metrics(pred, "final_truck", "pred_truck")
        changed = pred.where("changed")
        changed_metrics = ml.multiclass_metrics(changed, "final_truck", "pred_truck")
        if "probability" in pred.columns:
            metrics["top3_accuracy"] = ml.top_k_accuracy(pred, 3)
            changed_metrics["top3_accuracy"] = ml.top_k_accuracy(changed, 3)
        metrics.update({f"{k}_changed_only": v for k, v in changed_metrics.items() if k != "weighted_f1"})
        run.add(model_name, "M2", split, metrics)

    models, preds = {}, {}
    for name, classifier in classifiers.items():
        models[name] = ml.build_pipeline(classifier).fit(train_l)
        for split, df in (("train", train_l), ("test", test_l)):
            preds[name, split] = decode.transform(models[name].transform(df)).cache()
            evaluate(name, preds[name, split], split)

    mapping, fallback = ml.destination_mode(train)
    for split, df in (("train", train), ("test", test)):
        evaluate("m2_baseline_client_truck", df.withColumn("pred_truck", F.col("client_truck")), split)
        evaluate("m2_baseline_dest_mode",
                 ml.apply_destination_baseline(df, mapping, fallback).withColumn("pred_truck", F.col("baseline_truck")),
                 split)
    best = max(models, key=lambda m: run.get(m, "test", "weighted_f1"))
    return models, preds, best, indexer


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


def build_report(ctx):
    run, tag = ctx["run"], ctx["tag"]
    m1_models = ["m1_baseline_never_changed", "m1_logreg", "m1_rf"]
    m2_models = ["m2_baseline_client_truck", "m2_baseline_dest_mode", "m2_logreg", "m2_rf"]

    def metric_rows(models, metrics, split="test"):
        rows = []
        for m in models:
            rows.append([m] + [next((r["value"] for r in run.rows if (r["model"], r["split"], r["metric"]) == (m, split, k)), "-")
                               for k in metrics])
        return rows

    m1_metrics = ["roc_auc", "pr_auc", "precision", "recall", "f1", "accuracy"]
    m2_metrics = ["accuracy", "weighted_f1", "top3_accuracy", "accuracy_changed_only", "top3_accuracy_changed_only"]
    out = [f"# Modeli M1 i M2: {tag}\n",
           "> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**\n",
           ("Efekti koje modeli pronalaze (npr. veza težine i izmene, uticaj opterećenja dana, zamena kamiona "
           "koji je preopterećen) **ugrađeni su u generator podataka**. Zato metrike ne govore ništa o stvarnim "
           "turama. Njihova svrha je da pokažu da pipeline radi od učitavanja do evaluacije; prave brojke dolaze "
           "tek sa pravim podacima.\n"),
           f"Izvor: `{ctx['source']}`; redova posle čišćenja: {ctx['rows']}.\n",
           "## Podela podataka\n",
           (f"Podela je **vremenska**: prvih 80% datuma je trening ({ctx['train_dates']} dana, do {ctx['last_train']}, "
           f"{ctx['n_train']} tura), poslednjih 20% je test ({ctx['test_dates']} dana, {ctx['n_test']} tura).\n"),
           ("Razlog: model će se koristiti da predviđa buduće ture na osnovu prošlih. Nasumična podela bi mešala "
           "dane, pa bi model u treningu video ture iz istih dana (i iste nedelje i meseca) koje kasnije ocenjuje. "
           "Tako bi informacija iz budućnosti curila u trening i metrike bi bile preoptimistične.\n"),
           f"Udeo izmena: trening {ctx['train_rate']:.1%}, test {ctx['test_rate']:.1%}.\n",
           "## Prediktori\n",
           "Samo ono što je poznato kad naručilac pošalje turu: " + ", ".join(f"`{c}`" for c in ml.FEATURE_COLUMNS)
           + ". Ishodi (`final_truck`, `final_driver`, `changed`) nisu prediktori. `day_tours` je broj tura tog dana "
           "(posle uklanjanja duplikata, pre ostalog čišćenja).\n",
           ("**Otvoreno pitanje za stvarne podatke:** kolona `is_double` (tura je druga tura istog kamiona u danu) "
           "nije korišćena kao prediktor, jer ne znamo da li je poznata u trenutku objave ture. Ona zavisi od "
           "konačne dodele, pa bi mogla da otkrije ishod.\n"),
           ("Sve transformacije (StringIndexer sa `handleInvalid=\"keep\"`, OneHotEncoder, Imputer, VectorAssembler) "
           "su u jednom `ml.Pipeline`-u koji se fituje samo na treningu.\n"),
           "## M1: da li će tura biti izmenjena\n",
           "Metrike na testu; klasa „izmenjeno“ je pozitivna klasa.\n",
           md_table(["model"] + m1_metrics, metric_rows(m1_models, m1_metrics)),
           ("**Zašto accuracy zavara:** klase su neuravnotežene, pa baseline koji uvek kaže „nije izmenjeno“ ima "
           f"accuracy {run.get('m1_baseline_never_changed', 'test', 'accuracy'):.3f}, a recall "
           f"{run.get('m1_baseline_never_changed', 'test', 'recall'):.3f}: ne pronalazi nijednu izmenu. Zato su "
           "glavne metrike PR-AUC, recall i F1 za klasu „izmenjeno“. ROC-AUC baseline-a je 0.5 po definiciji "
           "(konstantan rezultat). LogisticRegression i RandomForest koriste težine klasa (`weightCol`).\n"),
           "Metrike na treningu (za poređenje i proveru prenaučenosti):\n",
           md_table(["model"] + m1_metrics, metric_rows(m1_models, m1_metrics, "train")),
           f"### Matrica konfuzije na testu: {ctx['best_m1']}\n",
           md_table(["", "predviđeno: ne", "predviđeno: da"],
                    [["stvarno: ne", ctx["cm"]["tn"], ctx["cm"]["fp"]], ["stvarno: da", ctx["cm"]["fn"], ctx["cm"]["tp"]]]),
           f"### Propuštene izmene (false negative), model {ctx['best_m1']}\n",
           "Udeo stvarnih izmena koje model nije prepoznao, po grupama (test):\n",
           pandas_md(ctx["fn_profile"]),
           "## M2: koji će kamion biti konačno dodeljen\n",
           md_table(["model"] + m2_metrics, metric_rows(m2_models, m2_metrics)),
           ("Kolone `*_changed_only` su računate samo nad turama gde je konačni kamion različit od kamiona naručioca "
           "(`changed = True`); tu se model zaista dokazuje, jer baseline „isti kamion“ tu nikad ne pogađa. "
           "Top-3 tačnost: da li je pravi kamion među tri najverovatnija (baseline-ovi daju samo jedan odgovor, pa "
           "nemaju top-3).\n"),
           ctx["m2_summary"],
           "Metrike na treningu:\n",
           md_table(["model"] + m2_metrics[:2], metric_rows(m2_models, m2_metrics[:2], "train")),
           f"### 10 najčešćih grešaka (kamion naručioca → pogrešno predviđen kamion), model {ctx['best_m2']}\n",
           ("Parovi gde je predviđeni kamion isti kao kamion naručioca znače propuštenu zamenu: model je ostavio "
           "dodelu naručioca, a konačni kamion je bio drugi.\n"),
           pandas_md(ctx["confusions"]),
           f"### Tačnost po destinaciji (test), model {ctx['best_m2']}\n",
           pandas_md(ctx["by_dest"]),
           "## Važnost atributa (random forest, orijentaciono)\n",
           "Zbir važnosti po izvornom atributu. Pokazuje šta je model koristio, a ne šta uzrokuje izmenu.\n",
           "**M1:**\n", md_table(["atribut", "važnost"], [[k, v] for k, v in ctx["imp_m1"]]),
           "**M2:**\n", md_table(["atribut", "važnost"], [[k, v] for k, v in ctx["imp_m2"]]),
           "## Ograničenja i oprez\n",
           ("- **Podaci su sintetički**; pravila (težina, preklapanje tura, nasumične izmene) su ugrađena u generator, "
           "pa model „otkriva“ ono što je u njega uneto."),
           ("- Test je kratak vremenski period (poslednjih 20% dana), pa su procene nesigurne; nema ponavljanja "
           "podele ni intervala poverenja."),
           ("- Važnost atributa je samo orijentacija; korelirani atributi (npr. težina i broj paleta, kamion i vozač) "
           "dele važnost, a velike OneHot grupe se sabiraju."),
           "- Model pokazuje povezanost, ne uzročnost.",
           ("- Hiperparametri su mali i fiksni (numTrees = 50, maxDepth = 8, local[2], 8 GB RAM) i nisu podešavani "
           "na posebnom validacionom skupu."),
           "- Prag odluke je podrazumevan (0.5); za M1 se može menjati zavisno od cene propuštene izmene.\n"]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=os.path.join(ROOT, "data", "synthetic", "tours.csv"))
    ap.add_argument("--tag", help="oznaka skupa u nazivima izlaza (podrazumevano ime fajla)")
    ap.add_argument("--out", default=os.path.join(ROOT, "phase1", "output"))
    ap.add_argument("--models-dir", default=os.path.join(ROOT, "data", "models"))
    args = ap.parse_args()
    if not os.path.isfile(args.input):
        ap.error(f"ulazni fajl ne postoji: {args.input}")
    tag = args.tag or os.path.splitext(os.path.basename(args.input))[0]

    spark = get_spark()
    raw = load_tours(spark, args.input)
    clean, _ = clean_tours(raw)
    data = ml.add_day_tours(clean, deduplicate(raw)).cache()
    train, test, last_train = ml.time_split(data)
    train, test = train.cache(), test.cache()
    run = Run()

    m1_models, m1_preds, best_m1 = run_m1(train, test, run)
    m2_models, m2_preds, best_m2, indexer = run_m2(train, test, run)

    # modeli se cuvaju bez ishoda: PipelineModel cita samo prediktore
    base = os.path.join(args.models_dir, tag)
    m1_models[best_m1].write().overwrite().save(os.path.join(base, "m1"))
    m2_models[best_m2].write().overwrite().save(os.path.join(base, "m2"))
    indexer.write().overwrite().save(os.path.join(base, "m2_label_indexer"))

    source = os.path.abspath(args.input)
    source = os.path.relpath(source, ROOT) if source.startswith(ROOT + os.sep) else os.path.basename(source)
    n_train, n_test = train.count(), test.count()
    ctx = {
        "run": run, "tag": tag, "source": source, "rows": n_train + n_test, "n_train": n_train, "n_test": n_test,
        "last_train": last_train, "train_dates": train.select("date").distinct().count(),
        "test_dates": test.select("date").distinct().count(),
        "train_rate": train.agg(F.avg(F.col("changed").cast("int"))).first()[0],
        "test_rate": test.agg(F.avg(F.col("changed").cast("int"))).first()[0],
        "best_m1": best_m1, "best_m2": best_m2,
        "m2_summary": m2_summary(run, best_m2),
        "cm": {k: int(run.get(best_m1, "test", k)) for k in ("tp", "fp", "fn", "tn")},
        "fn_profile": ml.false_negative_profile(m1_preds[best_m1, "test"]),
        "confusions": ml.top_confusions(m2_preds[best_m2, "test"]),
        "by_dest": ml.accuracy_by_destination(m2_preds[best_m2, "test"]),
        "imp_m1": ml.feature_importances(m1_models["m1_rf"], m1_preds["m1_rf", "test"]),
        "imp_m2": ml.feature_importances(m2_models["m2_rf"], m2_preds["m2_rf", "test"]),
    }
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, f"{tag}_models.md"), "w", encoding="utf-8") as f:
        f.write(build_report(ctx))
    pd.DataFrame(run.rows)[["model", "task", "metric", "value", "split"]].to_csv(
        os.path.join(args.out, f"{tag}_model_metrics.csv"), index=False)
    print(f"Najbolji M1: {best_m1}, najbolji M2: {best_m2}")
    print(f"Izveštaj: {os.path.join(args.out, f'{tag}_models.md')}")
    spark.stop()


if __name__ == "__main__":
    main()
