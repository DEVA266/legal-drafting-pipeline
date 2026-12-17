"""CLI entrypoint: generate --type <legal_notice|sec138|bail> --facts facts.txt --out draft.docx"""

from __future__ import annotations

import argparse
from pathlib import Path

from .config import PipelineConfig
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="generate",
        description="Retrieval-based legal drafting pipeline (raw facts -> court-ready .docx).",
    )
    parser.add_argument(
        "--type",
        dest="doc_type",
        required=True,
        choices=["legal_notice", "sec138", "bail"],
        help="Target legal document type.",
    )
    parser.add_argument(
        "--facts",
        required=True,
        type=Path,
        help="Path to raw plain-text case facts file.",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Output path for the generated draft (.docx or .pdf).",
    )
    parser.add_argument(
        "--subtype",
        default=None,
        help="Optional legal_notice subtype (e.g. breach_of_contract, tenant_eviction, salary_non_payment).",
    )
    parser.add_argument(
        "--provider",
        choices=["gemini", "groq"],
        default=None,
        help="LLM provider override (default: gemini with groq fallback).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Optional model name override for the selected provider.",
    )
    parser.add_argument(
        "--pdf",
        action="store_true",
        help="Also export a PDF alongside the .docx (requires LibreOffice).",
    )
    parser.add_argument(
        "--trace",
        action="store_true",
        help="Save a .trace.json file with extracted facts, retrieved corpus matches, and grounding checks.",
    )
    parser.add_argument("--reviewed", type=Path, help="Render an input-bound reviewed JSON example offline.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    config = PipelineConfig.from_env(provider=args.provider, model=args.model)
    try:
        result = run_pipeline(
            reviewed=args.reviewed,
            doc_type=args.doc_type,
            facts_path=args.facts,
            out_path=args.out,
            config=config,
            subtype=args.subtype,
            export_pdf=args.pdf,
            save_trace=args.trace,
        )
    except (ValueError, RuntimeError, FileNotFoundError) as exc:
        parser.error(str(exc))

    print(f"Generated {result.doc_type} draft: {result.out_docx_path}")
    print(f"Skeleton used: {result.skeleton_path.relative_to(config.repo_root)}")
    print(f"Sections drafted: {len(result.sections)}")
    if result.out_pdf_path:
        print(f"PDF exported: {result.out_pdf_path}")
    if result.trace_path:
        print(f"Trace saved: {result.trace_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
