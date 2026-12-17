"""Load and resolve Task 1 document skeletons."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LEGAL_NOTICE_SUBTYPES: dict[str, str] = {
    "breach_of_contract": "skeletons/legal-notice/breach-of-contract/legal_notice_breach_of_contract.json",
    "cheque_bounce": "skeletons/legal-notice/cheque-bounce/legal_notice_cheque_bounce.json",
    "consumer_complaint": "skeletons/legal-notice/consumer-complaint/legal_notice_consumer_complaint.json",
    "defamation": "skeletons/legal-notice/defamation/legal_notice_defamation.json",
    "money_recovery": "skeletons/legal-notice/money-recovery/legal_notice_money_recovery.json",
    "property_dispute": "skeletons/legal-notice/property-dispute/legal_notice_property_dispute.json",
    "salary_non_payment": "skeletons/legal-notice/salary-non-payment/legal_notice_salary_non_payment.json",
    "tenant_eviction": "skeletons/legal-notice/tenant-eviction/legal_notice_tenant_eviction.json",
    "general": "skeletons/legal-notice/legal_notice_general.json",
}

DOC_TYPE_SKELETONS: dict[str, str] = {
    "sec138": "skeletons/sec-138-ni-act-complaint/sec_138_ni_act_complaint.json",
    "bail": "skeletons/regular-bail-application/regular_bail_application.json",
}


@dataclass(frozen=True)
class SkeletonSection:
    """Single ordered section inside a Task 1 skeleton."""

    id: str
    order: int
    title: str
    required: bool
    must_contain: list[str] = field(default_factory=list)
    mandatory_averments: list[str] = field(default_factory=list)
    placeholders: list[str] = field(default_factory=list)
    drafting_notes: str = ""


@dataclass(frozen=True)
class DocumentSkeleton:
    """Complete ordered skeleton for a legal document type."""

    doc_type: str
    display_name: str
    variant: str | None
    applicable_statutes: list[str]
    sections: list[SkeletonSection]
    source_path: Path


def infer_legal_notice_subtype(raw_text: str) -> str:
    """Heuristic fallback to pick the best `legal_notice` skeleton subtype from raw text."""
    text = raw_text.lower()
    scores: dict[str, int] = {
        "tenant_eviction": sum(
            k in text for k in ("tenant", "landlord", "eviction", "lease", "section 106", "rent arrears", "vacate")
        ),
        "salary_non_payment": sum(
            k in text for k in ("salary", "employer", "employee", "hr ", "relieving letter", "appointment letter", "privilege leave")
        ),
        "cheque_bounce": sum(
            k in text for k in ("cheque", "dishonour", "dishonor", "138", "return memo", "funds insufficient")
        ),
        "breach_of_contract": sum(
            k in text for k in ("agreement", "contract", "msda", "invoice", "breach", "software", "arbitration", "clause")
        ),
        "money_recovery": sum(
            k in text for k in ("loan", "promissory", "outstanding", "recovery", "dues", "repayment")
        ),
        "property_dispute": sum(
            k in text for k in ("property", "title", "encroachment", "sale deed", "possession")
        ),
        "consumer_complaint": sum(
            k in text for k in ("consumer", "deficiency in service", "defective", "warranty", "refund")
        ),
        "defamation": sum(
            k in text for k in ("defamation", "defamatory", "reputation", "libel", "slander")
        ),
    }
    best_subtype, best_score = max(scores.items(), key=lambda kv: kv[1])
    return best_subtype if best_score > 0 else "general"


def load_skeleton(
    repo_root: Path,
    doc_type: str,
    subtype: str | None = None,
    raw_facts: str = "",
) -> DocumentSkeleton:
    """Load the Task 1 skeleton JSON for `legal_notice`, `sec138`, or `bail`."""
    normalized = doc_type.strip().lower()
    if normalized == "legal_notice":
        chosen = (subtype or "").strip().lower()
        if chosen not in LEGAL_NOTICE_SUBTYPES:
            chosen = infer_legal_notice_subtype(raw_facts)
        rel_path = LEGAL_NOTICE_SUBTYPES[chosen]
    elif normalized in DOC_TYPE_SKELETONS:
        rel_path = DOC_TYPE_SKELETONS[normalized]
    else:
        raise ValueError(f"Unsupported doc_type: {doc_type!r}. Choose legal_notice, sec138, or bail.")

    full_path = repo_root / rel_path
    if not full_path.is_file():
        raise FileNotFoundError(f"Skeleton file not found: {full_path}")

    with full_path.open("r", encoding="utf-8-sig") as f:
        data: dict[str, Any] = json.load(f)

    ordered = sorted(data.get("ordered_sections", []), key=lambda s: int(s.get("order", 0)))
    sections = [
        SkeletonSection(
            id=str(s["id"]),
            order=int(s["order"]),
            title=str(s["title"]),
            required=bool(s.get("required", True)),
            must_contain=[str(x) for x in s.get("must_contain", [])],
            mandatory_averments=[str(x) for x in s.get("mandatory_averments", [])],
            placeholders=[str(x) for x in s.get("placeholders", [])],
            drafting_notes=str(s.get("drafting_notes", "")),
        )
        for s in ordered
    ]

    return DocumentSkeleton(
        doc_type=str(data.get("doc_type", normalized)),
        display_name=str(data.get("display_name", normalized)),
        variant=data.get("category") or data.get("variant"),
        applicable_statutes=[str(x) for x in data.get("applicable_statutes", [])],
        sections=sections,
        source_path=full_path,
    )
