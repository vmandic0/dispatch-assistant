"""Mala provera praga slicnosti za RAG pretragu (posle prep/build_index.py).

Pokretanje:
  python prep/rag_eval.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from prep import rag_search

K = 4
THRESHOLDS = [round(0.40 + 0.05 * i, 2) for i in range(8)]   # 0.40 - 0.75
# Dokument koji opisuje za sta odgovor ne postoji; on se za takva pitanja moze opravdano pronaci.
NOT_FOUND_DOC = "pitanja_bez_odgovora.md"

# (pitanje, ocekivani fajl)
ANSWERABLE = [
    ("Koliko paletnih mesta ima kamion tipa FLAT2?", "pravilo_paletna_mesta.md"),
    ("Da li sme malo da se prekorači nosivost kamiona?", "pravilo_meka_nosivost.md"),
    ("Kada stižu ture i šta se radi kad stigne novi talas?", "kako_stizu_ture.md"),
    ("Koje kolone i podaci se brišu pri anonimizaciji?", "anonimizacija.md"),
    ("Da li udeo izmena zavisi od dana u nedelji?", "statisticki_testovi_h1_h3.md"),
    ("Zašto nije dobro predviđati kamion višeklasnom klasifikacijom?", "zasto_rangiranje_umesto_m2.md"),
    ("Da li agent sam upisuje dodelu na portal?", "sta_agent_ne_radi.md"),
    ("Kako je sistem zaštićen od uputstava ubačenih u mejl?", "sigurnost.md"),
]
UNANSWERABLE = [
    "Koliko košta litar goriva?",
    "Kakvo će biti vreme sutra u Nišu?",
    "Zašto je tura od prošlog utorka prebačena na drugi kamion?",
    "Koliko je tura bilo 2019. godine?",
]
# Pitanja potpuno van teme
OFF_TOPIC = [
    "Koji je dobar recept za picu?",
    "Kako se završila sinoćna fudbalska utakmica?",
    "Kako se piše petlja u Pythonu?",
    "Ko je pobedio na izborima?",
]
MIN_HIT_SHARE = 7 / 8   # toliki udeo pitanja sa odgovorom prag mora da pogodi


def evaluate(answerable_results, unanswerable_results, off_topic_results, thresholds=THRESHOLDS):
    """Za svaki prag: (prag, pogodaka, praznih, praznih_van_teme, praznih_ili_prvi_je_NOT_FOUND_DOC).

    answerable_results: lista (ocekivani_fajl, rezultati); ostale dve su liste rezultata.
    Rezultati su top-k bez praga.
    """
    rows = []
    for threshold in thresholds:
        def kept(results):
            return [r for r in results if r["score"] >= threshold]

        hits = sum(expected in {r["file"] for r in kept(results)} for expected, results in answerable_results)
        rest = [kept(results) for results in unanswerable_results]
        empty = sum(not r for r in rest)
        flagged = sum(not r or r[0]["file"] == NOT_FOUND_DOC for r in rest)
        off_empty = sum(not kept(results) for results in off_topic_results)
        rows.append((threshold, hits, empty, off_empty, flagged))
    return rows


def suggest_threshold(rows, n_answerable):
    """Medju pragovima sa dovoljno pogodaka: najvise praznih (bez odgovora + van teme), pa najvisi prag.

    Vraca None ako nijedan prag nema dovoljno pogodaka.
    """
    good = [(empty + off_empty, threshold) for threshold, hits, empty, off_empty, _ in rows
            if hits >= MIN_HIT_SHARE * n_answerable]
    return max(good)[1] if good else None


def main():
    try:
        # prag -1 propusta sve, pa se svako pitanje salje modelu samo jednom
        answerable = [(expected, rag_search.search(q, K, -1.0)) for q, expected in ANSWERABLE]
        unanswerable = [rag_search.search(q, K, -1.0) for q in UNANSWERABLE]
        off_topic = [rag_search.search(q, K, -1.0) for q in OFF_TOPIC]
    except rag_search.RagError as error:
        sys.exit(str(error))

    print("Najbolji pogodak po pitanju:")
    questions = [q for q, _ in ANSWERABLE] + UNANSWERABLE + OFF_TOPIC
    for question, results in zip(questions, [r for _, r in answerable] + unanswerable + off_topic):
        print(f"  {results[0]['score']:.3f}  {results[0]['file']:36} {question}")

    rows = evaluate(answerable, unanswerable, off_topic)
    n, m, o = len(ANSWERABLE), len(UNANSWERABLE), len(OFF_TOPIC)
    print(f"\nprag | ima odgovor: očekivani u top-{K} | nema odgovora: prazno | van teme: prazno | prazno ili prvi {NOT_FOUND_DOC}")
    for threshold, hits, empty, off_empty, flagged in rows:
        print(f"{threshold:.2f} | {hits}/{n} | {empty}/{m} | {off_empty}/{o} | {flagged}/{m}")
    threshold = suggest_threshold(rows, n)
    if threshold is None:
        print(f"\nNijedan prag ne pogađa bar {MIN_HIT_SHARE:.0%} pitanja sa odgovorom; prag nije predložen.")
    else:
        print(f"\nPredloženi prag: {threshold:.2f} (upisati kao RAG_THRESHOLD u .env)")


if __name__ == "__main__":
    main()
