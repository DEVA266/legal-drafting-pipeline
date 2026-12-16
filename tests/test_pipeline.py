"""Unit tests for skeleton loading, corpus retrieval, grounding, and .docx export."""

from __future__ import annotations

from pathlib import Path

from docx import Document

from drafting_pipeline.config import find_repo_root
from drafting_pipeline.corpus_retriever import CorpusRetriever
from drafting_pipeline.docx_exporter import export_to_docx
from drafting_pipeline.section_adapter import AdaptedSection, find_ungrounded_numbers
from drafting_pipeline.skeletons import infer_legal_notice_subtype, load_skeleton


def test_load_all_skeletons_in_order() -> None:
    root = find_repo_root()
    for doc_type in ("legal_notice", "sec138", "bail"):
        skel = load_skeleton(root, doc_type)
        orders = [s.order for s in skel.sections]
        assert len(orders) >= 5
        assert orders == sorted(orders)


def test_infer_legal_notice_subtypes() -> None:
    root = find_repo_root()
    ln1 = (root / "facts" / "legal_notice_1.txt").read_text(encoding="utf-8")
    ln2 = (root / "facts" / "legal_notice_2.txt").read_text(encoding="utf-8")
    ln3 = (root / "facts" / "legal_notice_3.txt").read_text(encoding="utf-8")
    assert infer_legal_notice_subtype(ln1) == "breach_of_contract"
    assert infer_legal_notice_subtype(ln2) == "tenant_eviction"
    assert infer_legal_notice_subtype(ln3) == "salary_non_payment"


def test_corpus_retriever_returns_ranked_matches() -> None:
    root = find_repo_root()
    retriever = CorpusRetriever(root)
    assert len(retriever.chunks) > 0

    skel = load_skeleton(root, "legal_notice", subtype="tenant_eviction")
    matches = retriever.retrieve_for_section("legal_notice", skel.sections[0], subtype="tenant_eviction", top_k=2)
    assert len(matches) == 2
    assert matches[0].score >= matches[1].score


def test_grounding_check_flags_invented_numbers() -> None:
    root = find_repo_root()
    skel = load_skeleton(root, "sec138")
    raw = "Cheque No. 482915 dated 20.11.2025 for Rs. 6,00,000/- under Section 138 NI Act."
    clean = "Cheque No. 482915 dated 20.11.2025 for Rs. 6,00,000/- in [CASE NO. ____ / 2026] u/s 138 NI Act."
    assert find_ungrounded_numbers(clean, raw, skel) == []

    hallucinated = "Cheque No. 999888 dated 20.11.2025 for Rs. 6,00,000/-."
    assert "999888" in find_ungrounded_numbers(hallucinated, raw, skel)


def test_docx_exporter_creates_readable_file(tmp_path: Path) -> None:
    root = find_repo_root()
    skel = load_skeleton(root, "bail")
    adapted = [
        AdaptedSection(
            order=s.order,
            section_id=s.id,
            title=s.title,
            required=s.required,
            content=f"Sample adapted content for {s.title}.",
            retrieved_sources=[],
            ungrounded_numbers=[],
        )
        for s in skel.sections[:3]
    ]
    out_file = tmp_path / "sample_bail.docx"
    export_to_docx(skel, adapted, out_file)
    assert out_file.is_file()

    doc = Document(str(out_file))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Sample adapted content" in full_text
