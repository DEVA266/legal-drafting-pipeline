"""End-to-end orchestrator for the 4-stage retrieval-based drafting pipeline."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .config import PipelineConfig
from .corpus_retriever import CorpusRetriever
from .docx_exporter import convert_docx_to_pdf, export_to_docx
from .fact_extractor import extract_structured_facts
from .llm_client import LLMClient
from .section_adapter import AdaptedSection, adapt_sections_batch
from .skeletons import DocumentSkeleton, load_skeleton


@dataclass(frozen=True)
class DraftResult:
    """Full output and metadata from a pipeline run."""

    doc_type: str
    skeleton_path: Path
    out_docx_path: Path
    out_pdf_path: Path | None
    extracted_facts: dict[str, Any]
    sections: list[AdaptedSection]
    trace_path: Path | None = None


def run_pipeline(
    *,
    doc_type: str,
    facts_path: Path,
    out_path: Path,
    config: PipelineConfig,
    subtype: str | None = None,
    export_pdf: bool = False,
    save_trace: bool = False,
) -> DraftResult:
    """Execute: (1) extract facts -> (2) retrieve corpus -> (3) adapt sections -> (4) export .docx."""
    if not facts_path.is_file():
        raise FileNotFoundError(f"Facts file not found: {facts_path}")

    raw_facts = facts_path.read_text(encoding="utf-8").strip()
    if not raw_facts:
        raise ValueError(f"Facts file is empty: {facts_path}")

    llm = LLMClient(config)

    # Stage 1: Extract structured facts
    extracted_facts = extract_structured_facts(llm, doc_type=doc_type, raw_facts=raw_facts)

    # Resolve skeleton (using LLM-detected subtype if legal_notice)
    detected_subtype = subtype or extracted_facts.get("doc_subtype")
    skeleton: DocumentSkeleton = load_skeleton(
        repo_root=config.repo_root,
        doc_type=doc_type,
        subtype=detected_subtype,
        raw_facts=raw_facts,
    )

    # Stage 2 & 3: Retrieve corpus matches section-by-section, then adapt in skeleton order
    retriever = CorpusRetriever(config.repo_root)
    facts_summary = raw_facts[:400]

    section_pairs = []
    for section in skeleton.sections:
        retrieved = retriever.retrieve_for_section(
            doc_type=doc_type,
            section=section,
            facts_context=facts_summary,
            subtype=skeleton.variant,
            top_k=2,
        )
        section_pairs.append((section, retrieved))

    adapted_sections: list[AdaptedSection] = []
    batch_size = 4
    for i in range(0, len(section_pairs), batch_size):
        batch = section_pairs[i : i + batch_size]
        titles = ", ".join(s.title for s, _ in batch)
        print(f"  [{i + 1}-{min(i + batch_size, len(section_pairs))}/{len(section_pairs)}] Adapting: {titles}", flush=True)
        adapted_sections.extend(
            adapt_sections_batch(
                llm=llm,
                skeleton=skeleton,
                section_pairs=batch,
                extracted_facts=extracted_facts,
                raw_facts=raw_facts,
            )
        )

    # Stage 4: Export to .docx (and optional PDF)
    docx_target = out_path if out_path.suffix.lower() == ".docx" else out_path.with_suffix(".docx")
    export_to_docx(skeleton, adapted_sections, docx_target)

    pdf_path: Path | None = None
    if export_pdf or out_path.suffix.lower() == ".pdf":
        pdf_path = convert_docx_to_pdf(docx_target)

    trace_path: Path | None = None
    if save_trace:
        trace_path = docx_target.with_suffix(".trace.json")
        trace_payload = {
            "doc_type": doc_type,
            "skeleton_path": str(skeleton.source_path),
            "extracted_facts": extracted_facts,
            "sections": [asdict(s) for s in adapted_sections],
        }
        trace_path.write_text(json.dumps(trace_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return DraftResult(
        doc_type=doc_type,
        skeleton_path=skeleton.source_path,
        out_docx_path=docx_target,
        out_pdf_path=pdf_path,
        extracted_facts=extracted_facts,
        sections=adapted_sections,
        trace_path=trace_path,
    )
