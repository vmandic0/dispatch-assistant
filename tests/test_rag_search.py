"""Testovi deljenja, indeksa i pretrage; Ollama se ne koristi (embedding je lazna funkcija)."""
import numpy as np
import pytest

from prep import build_index, rag_eval, rag_search

DOC = """---
title: "Naslov"
topic: tema
source: "izvor: beleške"
---

# Naslov

Kratak uvod.

## Prvi

Tekst o paletama.

## Drugi

Tekst o gorivu.
"""


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    """Testovi ne zavise od lokalnog .env fajla."""
    monkeypatch.setattr(rag_search, "_dotenv", dict)
    monkeypatch.delenv("RAG_THRESHOLD", raising=False)
    monkeypatch.delenv("EMBED_MODEL", raising=False)


def fake_embed(texts, model):
    """Osa 0: palete, osa 1: gorivo, osa 2: sve ostalo."""
    def vector(text):
        return [1.0, 0, 0] if "palet" in text else [0, 1.0, 0] if "goriv" in text else [0, 0, 1.0]
    return np.array([vector(t) for t in texts], dtype=np.float32)


def test_chunking_by_headings():
    chunks = build_index.chunk_document("primer.md", DOC)
    assert [c["heading"] for c in chunks] == ["", "Prvi", "Drugi"]
    assert [c["text"] for c in chunks] == ["Kratak uvod.", "Tekst o paletama.", "Tekst o gorivu."]
    assert all((c["file"], c["title"], c["topic"], c["source"]) == ("primer.md", "Naslov", "tema", "izvor: beleške")
               for c in chunks)


def test_long_section_split_by_paragraphs():
    paragraph = " ".join(["reč"] * 100)
    parts = build_index.split_long("\n\n".join([paragraph] * 5))
    assert [len(p.split()) for p in parts] == [200, 200, 100]
    long_paragraph = " ".join(["reč"] * 300)
    assert build_index.split_long(long_paragraph) == [long_paragraph]


def test_missing_frontmatter_is_reported():
    with pytest.raises(ValueError, match="frontmatter"):
        build_index.chunk_document("x.md", "# Bez zaglavlja")


def test_cosine_similarity():
    matrix = np.array([[2.0, 0], [0, 3], [1, 1], [-1, 0], [0, 0]])
    scores = rag_search.cosine_similarity(np.array([5.0, 0]), matrix)
    assert scores == pytest.approx([1, 0, 2**-0.5, -1, 0])


@pytest.fixture
def index(tmp_path, monkeypatch):
    """Indeks sa rucno zadatim vektorima; upit uvek daje vektor [1, 0]."""
    path = tmp_path / "index.npz"
    chunks = [{"file": f"{i}.md", "title": f"T{i}", "text": f"tekst {i}"} for i in range(4)]
    vectors = np.array([[0.57, 0.82], [1, 0], [0, 1], [0.8, 0.6]], dtype=np.float32)
    rag_search.save_index(path, "bge-m3", vectors, chunks)
    monkeypatch.setattr(rag_search, "embed", lambda texts, model: np.array([[1.0, 0]]))
    return path


def test_search_orders_and_filters(index):
    results = rag_search.search("upit", threshold=0.55, index_path=index)
    assert [r["file"] for r in results] == ["1.md", "3.md", "0.md"]
    assert [r["score"] for r in results] == pytest.approx([1.0, 0.8, 0.5708], abs=1e-4)
    assert set(results[0]) == {"file", "title", "score", "text"}
    assert len(rag_search.search("upit", k=2, threshold=0.55, index_path=index)) == 2


def test_nothing_above_threshold_is_empty(index):
    assert rag_search.search("upit", threshold=1.01, index_path=index) == []


def test_default_threshold_from_env(index, monkeypatch):
    assert len(rag_search.search("upit", index_path=index)) == 2   # 0.60
    monkeypatch.setenv("RAG_THRESHOLD", "0.9")
    assert len(rag_search.search("upit", index_path=index)) == 1


def test_prefix_only_for_nomic():
    assert rag_search.with_prefix("nomic-embed-text", "search_query", "x") == "search_query: x"
    assert rag_search.with_prefix("bge-m3", "search_query", "x") == "x"


def test_index_from_other_model_is_rejected(index, monkeypatch):
    monkeypatch.setenv("EMBED_MODEL", "drugi-model")
    with pytest.raises(rag_search.RagError, match="build_index"):
        rag_search.search("upit", index_path=index)


def test_missing_index(tmp_path):
    with pytest.raises(rag_search.RagError, match="ne postoji"):
        rag_search.search("upit", index_path=tmp_path / "nema.npz")


def test_unavailable_ollama_gives_clear_message(monkeypatch):
    import ollama

    def refuse(*args, **kwargs):
        raise ConnectionError("veza odbijena")

    monkeypatch.setattr(ollama.Client, "embed", refuse)
    with pytest.raises(rag_search.RagError, match="Ollama nije dostupna"):
        rag_search.embed(["tekst"], "nomic-embed-text")


def test_build_and_search_with_fake_embeddings(tmp_path, monkeypatch):
    (tmp_path / "primer.md").write_text(DOC, encoding="utf-8")
    (tmp_path / "README.md").write_text("ne ulazi u indeks", encoding="utf-8")
    monkeypatch.setattr(rag_search, "embed", fake_embed)
    path = tmp_path / "out" / "index.npz"
    assert build_index.build_index(tmp_path, path) == (1, 3, 3)
    # prefiksi i naslovi ulaze u vektor, ali ne i u vraceni tekst
    results = rag_search.search("cena goriva", index_path=path)
    assert [r["text"] for r in results] == ["Tekst o gorivu."]


def test_real_documents_chunk():
    n_files, chunks = build_index.load_chunks()
    assert n_files >= 15
    assert len(chunks) > n_files
    assert "README.md" not in {c["file"] for c in chunks}


def test_eval_counts():
    def hit(file, score):
        return [{"file": file, "score": score}]

    rows = rag_eval.evaluate([("a.md", hit("a.md", 0.6))], [hit(rag_eval.NOT_FOUND_DOC, 0.65)],
                             [hit("b.md", 0.5)], thresholds=[0.4, 0.55, 0.7])
    assert rows == [(0.4, 1, 0, 0, 1), (0.55, 1, 0, 1, 1), (0.7, 0, 1, 1, 1)]


@pytest.mark.parametrize(("rows", "expected"), [
    # 6/8 je premalo i kad su svi ostali prazni
    ([(0.4, 8, 0, 0, 0), (0.5, 7, 2, 3, 0), (0.6, 6, 4, 4, 0)], 0.5),
    # isti broj praznih: visi prag
    ([(0.4, 8, 1, 2, 0), (0.5, 7, 1, 2, 0)], 0.5),
    # prazni se sabiraju iz obe grupe
    ([(0.4, 8, 2, 4, 0), (0.5, 8, 3, 4, 0), (0.6, 5, 4, 4, 0)], 0.5),
    ([(0.4, 6, 0, 0, 0), (0.5, 5, 4, 4, 0)], None),
])
def test_suggest_threshold(rows, expected):
    assert rag_eval.suggest_threshold(rows, 8) == expected


def test_eval_questions():
    assert (len(rag_eval.ANSWERABLE), len(rag_eval.UNANSWERABLE), len(rag_eval.OFF_TOPIC)) == (8, 4, 4)
    for name in [f for _, f in rag_eval.ANSWERABLE] + [rag_eval.NOT_FOUND_DOC]:
        assert (build_index.DOCS_DIR / name).is_file(), name
