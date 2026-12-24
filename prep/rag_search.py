"""Pretraga RAG indeksa po kosinusnoj slicnosti.

Pokretanje:
  python prep/rag_search.py --query "Koliko paletnih mesta ima FLAT2?"
"""
import argparse
import json
import os
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "data" / "prep" / "rag_index.npz"
DEFAULT_EMBED_MODEL = "nomic-embed-text"
DEFAULT_THRESHOLD = 0.55
TIMEOUT_S = 120


class RagError(RuntimeError):
    """Pretraga ili indeksiranje ne mogu da se izvrse (Ollama, model ili indeks)."""


@lru_cache
def _dotenv():
    """Minimalno citanje .env (KEY=VALUE) iz korena projekta."""
    path = ROOT / ".env"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    pairs = (line.split("=", 1) for line in map(str.strip, lines) if "=" in line and not line.startswith("#"))
    return {key.strip(): value.strip().strip('"').strip("'") for key, value in pairs}


def setting(name, default=None):
    """Promenljiva okruzenja ima prednost nad .env; prazna vrednost znaci da nije zadata."""
    return os.environ.get(name) or _dotenv().get(name) or default


def embed_model():
    return setting("EMBED_MODEL", DEFAULT_EMBED_MODEL)


def with_prefix(model, kind, text):
    """nomic-embed-text ocekuje prefiks zadatka (search_document / search_query); Ollama ga ne dodaje."""
    return f"{kind}: {text}" if model.startswith("nomic-embed-text") else text


def embed(texts, model):
    """Vraca matricu vektora (broj tekstova x dimenzija) preko Ollama servera."""
    import ollama   # uvozi se ovde da testovi i pomocne funkcije ne zavise od klijenta

    host = setting("OLLAMA_HOST")
    try:
        response = ollama.Client(host=host, timeout=TIMEOUT_S).embed(model=model, input=list(texts))
    except ollama.ResponseError as error:
        hint = f" Preuzmite ga: ollama pull {model}" if error.status_code == 404 else ""
        raise RagError(f"Ollama nije vratila vektore za model '{model}': {error.error}.{hint}") from error
    except Exception as error:   # veza, istek vremena, neispravan OLLAMA_HOST
        raise RagError(f"Ollama nije dostupna (OLLAMA_HOST={host or 'podrazumevano'}): {error}. "
                       "Proverite da li je pokrenuta.") from error
    return np.asarray(response.embeddings, dtype=np.float32)


def cosine_similarity(query, matrix):
    """Kosinusna slicnost vektora upita sa svakim redom matrice; za nulte vektore je 0."""
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query)
    return np.divide(matrix @ query, norms, out=np.zeros(len(matrix)), where=norms > 0)


def save_index(path, model, vectors, chunks):
    """Vektori i metapodaci (JSON) idu u isti .npz, pa se ne mogu razici."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, vectors=vectors, meta=json.dumps({"model": model, "chunks": chunks}, ensure_ascii=False))


def load_index(path=INDEX_PATH):
    """Vraca (model, vektori, delovi)."""
    if not Path(path).exists():
        raise RagError(f"Indeks ne postoji: {path}. Napravite ga: python prep/build_index.py")
    with np.load(path) as data:
        meta = json.loads(str(data["meta"]))
        return meta["model"], data["vectors"], meta["chunks"]


def search(query, k=4, threshold=None, index_path=INDEX_PATH):
    """Najvise k delova sa slicnoscu >= threshold, od najslicnijeg; prazna lista znaci "nije pronadjeno".

    threshold: ako nije dat, cita se RAG_THRESHOLD iz .env, inace 0.55.
    """
    if not query.strip():
        return []
    if threshold is None:
        threshold = float(setting("RAG_THRESHOLD", DEFAULT_THRESHOLD))
    model, vectors, chunks = load_index(index_path)
    if model != embed_model():
        raise RagError(f"Indeks je napravljen modelom '{model}', a podesen je '{embed_model()}'. "
                       "Ponovite: python prep/build_index.py")
    scores = cosine_similarity(embed([with_prefix(model, "search_query", query)], model)[0], vectors)
    best = np.argsort(-scores, kind="stable")[:k]
    return [{"file": chunks[i]["file"], "title": chunks[i]["title"],
             "score": float(scores[i]), "text": chunks[i]["text"]}
            for i in best if scores[i] >= threshold]


def main():
    parser = argparse.ArgumentParser(description="Rucna proba RAG pretrage.")
    parser.add_argument("--query", required=True)
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument("--threshold", type=float, help="podrazumevano RAG_THRESHOLD iz .env ili 0.55")
    args = parser.parse_args()
    try:
        results = search(args.query, args.k, args.threshold)
    except RagError as error:
        sys.exit(str(error))
    if not results:
        print("nije pronađeno")
    for result in results:
        print(f"\n[{result['score']:.3f}] {result['file']} | {result['title']}\n{result['text']}")


if __name__ == "__main__":
    main()
