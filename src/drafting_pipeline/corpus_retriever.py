"""Section-by-section retriever over the Task 1 corpus."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from .skeletons import SkeletonSection

_TOKEN_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = frozenset(
    {
        "the", "and", "or", "of", "to", "in", "a", "an", "for", "on", "by", "with",
        "is", "are", "was", "were", "be", "been", "being", "as", "at", "from", "that",
        "this", "which", "shall", "may", "under", "any", "all", "such", "if", "not",
    }
)


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS and len(t) > 1]


def _split_pdf_into_sections(text: str) -> list[tuple[str, str]]:
    """Split extracted PDF text into (heading, body) chunks for section-level retrieval."""
    lines = [ln.strip() for ln in text.splitlines()]
    chunks: list[tuple[str, str]] = []
    current_heading = "Preamble / Header"
    current_lines: list[str] = []

    heading_re = re.compile(
        r"^(?:"
        r"(?:\d+\.|[A-Z]\.)\s+.+"
        r"|(?:LEGAL NOTICE|NOTICE|TO,|FROM:|SUBJECT:|SUB:|DEAR\s+SIR|PRAYER|VERIFICATION|CONCLUSION|CAUSE OF ACTION|FACTS|GROUNDS)"
        r".*)$",
        re.IGNORECASE,
    )

    for ln in lines:
        if not ln:
            if current_lines and current_lines[-1] != "":
                current_lines.append("")
            continue
        is_heading = bool(heading_re.match(ln)) and len(ln) <= 100
        if is_heading and current_lines:
            body = "\n".join(current_lines).strip()
            if len(body) >= 40:
                chunks.append((current_heading, body))
            current_heading = ln[:80]
            current_lines = [ln]
        else:
            current_lines.append(ln)

    if current_lines:
        body = "\n".join(current_lines).strip()
        if len(body) >= 20:
            chunks.append((current_heading, body))

    if not chunks and text.strip():
        chunks.append(("Full Sample", text.strip()[:1500]))
    return chunks


@dataclass(frozen=True)
class CorpusChunk:
    """A retrievable sample section from the Task 1 corpus."""

    chunk_id: str
    doc_type_hint: str
    subtype_hint: str
    source_id: str
    source_title: str
    section_heading: str
    text: str
    tokens: list[str]


@dataclass(frozen=True)
class RetrievedSection:
    """A ranked corpus match for a target skeleton section."""

    chunk: CorpusChunk
    score: float


class CorpusRetriever:
    """BM25-style section retriever over Task 1 PDFs and JSON/MD corpus metadata."""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root
        self.chunks: list[CorpusChunk] = []
        self._doc_freq: Counter[str] = Counter()
        self._avg_len: float = 1.0
        self._build_index()

    def _add_chunk(
        self,
        chunk_id: str,
        doc_type_hint: str,
        subtype_hint: str,
        source_id: str,
        source_title: str,
        section_heading: str,
        text: str,
    ) -> None:
        tokens = _tokenize(f"{section_heading} {text}")
        if not tokens:
            return
        self.chunks.append(
            CorpusChunk(
                chunk_id=chunk_id,
                doc_type_hint=doc_type_hint,
                subtype_hint=subtype_hint,
                source_id=source_id,
                source_title=source_title,
                section_heading=section_heading,
                text=text.strip(),
                tokens=tokens,
            )
        )

    def _build_index(self) -> None:
        # 1. Index all local PDFs in corpus/PDF-sources/
        pdf_root = self.repo_root / "corpus" / "PDF-sources"
        if pdf_root.is_dir():
            for pdf_path in sorted(pdf_root.rglob("*.pdf")):
                subtype = pdf_path.parent.name.replace("-", "_")
                try:
                    reader = PdfReader(str(pdf_path))
                    full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
                except Exception:  # noqa: BLE001
                    continue
                for idx, (heading, body) in enumerate(_split_pdf_into_sections(full_text), start=1):
                    self._add_chunk(
                        chunk_id=f"{pdf_path.stem}#sec{idx}",
                        doc_type_hint="legal_notice",
                        subtype_hint=subtype,
                        source_id=pdf_path.stem,
                        source_title=pdf_path.name,
                        section_heading=heading,
                        text=body,
                    )

        # 2. Index structured source metadata from corpus/sources-json/*.json
        sources_json_dir = self.repo_root / "corpus" / "sources-json"
        if sources_json_dir.is_dir():
            for json_path in sorted(sources_json_dir.glob("*.json")):
                try:
                    data: dict[str, Any] = json.load(json_path.open("r", encoding="utf-8-sig"))
                except Exception:  # noqa: BLE001
                    continue
                raw_type = str(data.get("doc_type", json_path.stem))
                doc_hint = (
                    "sec138"
                    if "138" in raw_type
                    else "bail"
                    if "bail" in raw_type
                    else "legal_notice"
                )
                for src in data.get("sources", []):
                    src_id = str(src.get("id", json_path.stem))
                    title = str(src.get("title", ""))
                    scope = str(src.get("scope", ""))
                    src_type = str(src.get("source_type", ""))
                    body = f"Reference Sample: {title}\nScope & Structure: {scope}\nSource Type: {src_type}".strip()
                    self._add_chunk(
                        chunk_id=f"{json_path.stem}#{src_id}",
                        doc_type_hint=doc_hint,
                        subtype_hint=str(src.get("category", "general")).replace("-", "_"),
                        source_id=src_id,
                        source_title=title,
                        section_heading=title,
                        text=body,
                    )

        # Compute IDF statistics
        for chunk in self.chunks:
            for term in set(chunk.tokens):
                self._doc_freq[term] += 1
        if self.chunks:
            self._avg_len = sum(len(c.tokens) for c in self.chunks) / len(self.chunks)

    def retrieve_for_section(
        self,
        doc_type: str,
        section: SkeletonSection,
        facts_context: str = "",
        subtype: str | None = None,
        top_k: int = 2,
    ) -> list[RetrievedSection]:
        """Return top-k corpus chunks matching the skeleton section."""
        if not self.chunks:
            return []

        query_text = " ".join(
            [
                section.title,
                section.id.replace("_", " "),
                " ".join(section.must_contain),
                " ".join(section.mandatory_averments),
                section.drafting_notes,
                facts_context[:400],
            ]
        )
        q_tokens = _tokenize(query_text)
        n_docs = len(self.chunks)
        k1 = 1.5
        b = 0.75

        scored: list[RetrievedSection] = []
        for chunk in self.chunks:
            tf_map = Counter(chunk.tokens)
            dl = len(chunk.tokens)
            bm25 = 0.0
            for q in q_tokens:
                if q not in tf_map:
                    continue
                df = self._doc_freq.get(q, 0)
                idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
                tf = tf_map[q]
                bm25 += idf * ((tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl / self._avg_len)))

            # Affinity boost for matching doc_type and subtype
            if chunk.doc_type_hint == doc_type:
                bm25 *= 1.6
            if subtype and chunk.subtype_hint == subtype:
                bm25 *= 1.35

            scored.append(RetrievedSection(chunk=chunk, score=round(bm25, 4)))

        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]
