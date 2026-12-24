"""Pravi RAG indeks od dokumenata u prep/docs/ (README.md se preskace).

Pokretanje (Ollama mora da radi):
  python prep/build_index.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from prep import rag_search

DOCS_DIR = ROOT / "prep" / "docs"
MAX_WORDS = 250
BATCH_SIZE = 16


def parse_doc(text):
    """Vraca (frontmatter, telo)."""
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.DOTALL)
    if not match:
        raise ValueError("nema frontmatter")
    pairs = (line.split(":", 1) for line in match.group(1).splitlines() if ":" in line)
    meta = {key.strip(): value.strip().strip('"') for key, value in pairs}
    missing = {"title", "topic", "source"} - meta.keys()
    if missing:
        raise ValueError(f"u frontmatter-u nedostaje: {', '.join(sorted(missing))}")
    return meta, match.group(2)


def split_long(text, max_words=MAX_WORDS):
    """Deli po pasusima i spaja susedne dok ne predju max_words; pasus se nikad ne sece."""
    parts, current, size = [], [], 0
    for paragraph in filter(None, (p.strip() for p in re.split(r"\n\s*\n", text))):
        words = len(paragraph.split())
        if current and size + words > max_words:
            parts.append("\n\n".join(current))
            current, size = [], 0
        current.append(paragraph)
        size += words
    if current:
        parts.append("\n\n".join(current))
    return parts


def split_sections(body):
    """Vraca listu (naslov_odeljka, tekst); uvod pre prvog ## ima prazan naslov."""
    body = re.sub(r"\A\s*# .*\n", "", body)   # naslov dokumenta je vec u frontmatter-u
    pieces = re.split(r"^## +(.+)$", body, flags=re.MULTILINE)
    headings = ["", *pieces[1::2]]
    return [(h.strip(), t.strip()) for h, t in zip(headings, pieces[0::2]) if t.strip()]


def chunk_document(name, text):
    """Delovi jednog dokumenta sa metapodacima."""
    meta, body = parse_doc(text)
    return [{"file": name, "title": meta["title"], "topic": meta["topic"], "source": meta["source"],
             "heading": heading, "text": part}
            for heading, section in split_sections(body)
            for part in split_long(section)]


def load_chunks(docs_dir=DOCS_DIR):
    """Vraca (broj_fajlova, delovi)."""
    paths = sorted(p for p in Path(docs_dir).glob("*.md") if p.name != "README.md")
    chunks = []
    for path in paths:
        try:
            chunks += chunk_document(path.name, path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise ValueError(f"{path.name}: {error}") from error
    return len(paths), chunks


def embedding_input(model, chunk):
    """U vektor ulaze i naslov dokumenta i odeljka, da kratak deo ne izgubi temu."""
    header = " - ".join(filter(None, (chunk["title"], chunk["heading"])))
    return rag_search.with_prefix(model, "search_document", f"{header}\n\n{chunk['text']}")


def build_index(docs_dir=DOCS_DIR, index_path=rag_search.INDEX_PATH):
    """Pravi indeks i vraca (broj_fajlova, broj_delova, dimenzija)."""
    n_files, chunks = load_chunks(docs_dir)
    if not chunks:
        raise ValueError(f"nema dokumenata u {docs_dir}")
    model = rag_search.embed_model()
    texts = [embedding_input(model, chunk) for chunk in chunks]
    vectors = []
    for start in range(0, len(texts), BATCH_SIZE):
        vectors += list(rag_search.embed(texts[start:start + BATCH_SIZE], model))
    rag_search.save_index(index_path, model, vectors, chunks)
    return n_files, len(chunks), len(vectors[0])


def main():
    try:
        n_files, n_chunks, dim = build_index()
    except (rag_search.RagError, ValueError) as error:
        sys.exit(f"Indeks nije napravljen: {error}")
    print(f"fajlova: {n_files}, delova: {n_chunks}, dimenzija vektora: {dim}")
    print(f"indeks: {rag_search.INDEX_PATH}")


if __name__ == "__main__":
    main()
