"""Chunks, embeddings and similarity search over the sources (pipeline v2).

- One chunk per policy section at the lowest heading level (a section with no
  subsections), plus one for each policy's header (title and header table).
- One chunk per past questionnaire question (question and answer).
- The indexed text of every chunk starts with a short header: document name,
  effective / answered_on date, and the section number and heading (or question ID).
- Chunks are embedded locally with sentence-transformers (config.EMBEDDING_MODEL).
  The index is cached on disk (config.INDEX_CACHE_DIR) and rebuilt only when the
  chunk texts or the embedding model change, which is the case whenever a source
  file changes.
"""

import hashlib
import json
from dataclasses import dataclass

import numpy as np

import config
from sources import _HEADING, _SECTION_NUM, SourceDoc

# bge-*-v1.5 models expect this instruction before short queries (not before passages).
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


@dataclass
class Chunk:
    id: str           # "<document>#<location>"
    document: str     # source file name
    kind: str         # "policy" or "questionnaire"
    date: str         # ISO date: policy effective date, or questionnaire answered_on
    location: str     # what a citation should use: "4.1", "header", "revision history", "Q14"
    heading: str      # section heading, or the question's category
    text: str         # the chunk text as it appears in the source
    indexed_text: str  # header + text: what is embedded


def _header_line(doc: SourceDoc, location: str, heading: str) -> str:
    date_label = "effective" if doc.kind == "policy" else "answered_on"
    if doc.kind == "policy":
        where = "header" if location == "header" else (
            f"section {location} {heading}" if location[:1].isdigit() else f"section {heading}")
    else:
        where = f"{location} [{heading}]"
    return f"[{doc.name} | {date_label} {doc.date.isoformat()} | {where}]"


def _make_chunk(doc: SourceDoc, location: str, heading: str, text: str) -> Chunk:
    text = text.strip()
    return Chunk(
        id=f"{doc.name}#{location}", document=doc.name, kind=doc.kind,
        date=doc.date.isoformat(), location=location, heading=heading, text=text,
        indexed_text=f"{_header_line(doc, location, heading)}\n{text}",
    )


def _policy_chunks(doc: SourceDoc) -> list[Chunk]:
    lines = doc.text.splitlines()
    headings = []  # (line index, level, location, heading)
    for i, line in enumerate(lines):
        m = _HEADING.match(line)
        if not m:
            continue
        title = m.group(2)
        num = _SECTION_NUM.match(title)
        location, heading = (num.group(1), num.group(2)) if num else (title.lower(), title)
        headings.append((i, len(m.group(1)), location, heading))

    chunks = []
    # Header: everything before the first section heading (the "# Title" is headings[0]).
    first_section = headings[1][0] if len(headings) > 1 else len(lines)
    chunks.append(_make_chunk(doc, "header", "header", "\n".join(lines[:first_section])))
    for n, (start, level, location, heading) in enumerate(headings[1:], start=1):
        nxt = headings[n + 1] if n + 1 < len(headings) else None
        if nxt is not None and nxt[1] > level:
            continue  # has subsections: not the lowest level
        end = nxt[0] if nxt is not None else len(lines)
        chunks.append(_make_chunk(doc, location, heading, "\n".join(lines[start:end])))
    return chunks


def _questionnaire_chunks(doc: SourceDoc) -> list[Chunk]:
    chunks = []
    for key, block in doc.locations.items():
        first = block.splitlines()[0]          # "Q14 [Backup]"
        qid = first.split(" ", 1)[0]
        category = first[first.find("[") + 1:first.rfind("]")] if "[" in first else ""
        chunks.append(_make_chunk(doc, qid, category, block))
    return chunks


def build_chunks(docs: list[SourceDoc]) -> list[Chunk]:
    chunks = []
    for d in docs:
        chunks += _policy_chunks(d) if d.kind == "policy" else _questionnaire_chunks(d)
    return chunks


class Index:
    """Embedded chunks, with a disk cache keyed on the chunk texts and the model."""

    def __init__(self, chunks: list[Chunk], model_name: str = config.EMBEDDING_MODEL,
                 cache_dir=config.INDEX_CACHE_DIR):
        self.chunks = chunks
        self.model_name = model_name
        self._model = None
        key = hashlib.sha256(json.dumps(
            [model_name] + [c.indexed_text for c in chunks]).encode("utf-8")).hexdigest()[:16]
        self.cache_file = cache_dir / f"index-{key}.npz"
        self.rebuilt = False
        if self.cache_file.exists():
            self.embeddings = np.load(self.cache_file)["embeddings"]
        else:
            self.embeddings = self.model.encode(
                [c.indexed_text for c in chunks], normalize_embeddings=True,
                show_progress_bar=False).astype(np.float32)
            cache_dir.mkdir(parents=True, exist_ok=True)
            for old in cache_dir.glob("index-*.npz"):
                old.unlink()
            np.savez(self.cache_file, embeddings=self.embeddings)
            self.rebuilt = True

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer  # slow import: only when needed
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def search(self, query: str, k: int = config.RETRIEVAL_TOP_K) -> list[tuple[Chunk, float]]:
        """The k chunks most similar to the query (all chunks if there are fewer)."""
        q = self.model.encode([QUERY_INSTRUCTION + query], normalize_embeddings=True,
                              show_progress_bar=False)[0]
        return self.search_vector(q, k)

    def search_vector(self, q: np.ndarray, k: int) -> list[tuple[Chunk, float]]:
        scores = self.embeddings @ q
        order = np.argsort(-scores)[:min(k, len(self.chunks))]
        return [(self.chunks[i], float(scores[i])) for i in order]
