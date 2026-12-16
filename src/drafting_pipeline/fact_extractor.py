"""Stage 1: Extract structured facts from raw plain-text case facts."""

from __future__ import annotations

from typing import Any

from .llm_client import LLMClient

_EXTRACTION_SYSTEM_PROMPT = """You are a precise legal fact-extraction engine for Indian legal drafting.
Your ONLY job is to extract structured facts from the provided raw case-facts text into strict JSON.

CRITICAL GROUNDING RULES:
1. Extract ONLY facts explicitly stated in the input text.
2. NEVER invent, guess, extrapolate, or fill in missing dates, amounts, names, addresses, cheque numbers, FIR numbers, court names, or advocate details.
3. If a field is not present in the input text, set it to null (for scalars) or [] (for lists).
4. Preserve exact spellings, numbers, INR amounts, dates, UTR/tracking/cheque/FIR numbers, and statutory references as written in the input.
"""

_EXTRACTION_USER_TEMPLATE = """Document type requested: {doc_type}

Extract structured facts from the following raw case text into a JSON object with these exact top-level keys:
{{
  "doc_subtype": "string or null (for legal_notice choose one of: breach_of_contract, cheque_bounce, consumer_complaint, defamation, money_recovery, property_dispute, salary_non_payment, tenant_eviction, general; otherwise null)",
  "parties": {{
    "primary_party": {{
      "role": "string or null (e.g. Sender/Client, Complainant, Applicant/Accused)",
      "name": "string or null",
      "parentage_or_representative": "string or null",
      "age": "string or null",
      "occupation": "string or null",
      "address": "string or null",
      "other_details": "string or null"
    }},
    "opposite_party": {{
      "role": "string or null (e.g. Recipient/Noticee, Accused, Respondent/State)",
      "name": "string or null",
      "parentage_or_representative": "string or null",
      "age": "string or null",
      "occupation": "string or null",
      "address": "string or null",
      "other_details": "string or null"
    }},
    "additional_parties": ["list of strings for any co-accused, witnesses, counsel, or third parties mentioned"]
  }},
  "dates": [
    {{"date": "exact date string", "event": "what happened on this date"}}
  ],
  "amounts": [
    {{"label": "what the amount represents", "amount": "exact amount string"}}
  ],
  "cheque_details": {{
    "cheque_number": "string or null",
    "cheque_date": "string or null",
    "amount": "string or null",
    "drawer_bank_and_branch": "string or null",
    "drawer_account_no": "string or null",
    "payee_bank_and_branch": "string or null",
    "presentation_date": "string or null",
    "return_memo_date": "string or null",
    "memo_received_date": "string or null",
    "dishonour_reason": "string or null",
    "statutory_notice_date": "string or null",
    "dispatch_mode_and_tracking": "string or null",
    "notice_delivery_dates": "string or null",
    "grace_period_expiry_date": "string or null"
  }},
  "fir_and_offence_details": {{
    "fir_or_crime_number": "string or null",
    "police_station": "string or null",
    "fir_date": "string or null",
    "sections_invoked": ["list of statutory sections mentioned"],
    "arrest_date": "string or null",
    "custody_and_remand_details": "string or null",
    "days_in_custody": "string or null",
    "previous_bail_history": "string or null",
    "prosecution_allegations": "string or null",
    "grounds_for_bail": ["list of bail grounds stated in input"]
  }},
  "transaction_or_contract_details": [
    "list of key contractual, loan, employment, or tenancy facts"
  ],
  "jurisdiction_and_court": {{
    "court_or_forum": "string or null",
    "place": "string or null",
    "jurisdiction_basis": "string or null"
  }},
  "relief_and_demands": [
    "list of specific reliefs, payments, timelines, or prayers sought"
  ]
}}

Be concise and omit null fields where possible so the JSON stays compact.

RAW CASE FACTS:
\"\"\"
{raw_facts}
\"\"\"
"""


def extract_structured_facts(
    llm: LLMClient,
    doc_type: str,
    raw_facts: str,
) -> dict[str, Any]:
    """Extract structured JSON facts from raw plain-text case facts."""
    user_prompt = _EXTRACTION_USER_TEMPLATE.format(
        doc_type=doc_type,
        raw_facts=raw_facts.strip(),
    )
    return llm.generate_json(_EXTRACTION_SYSTEM_PROMPT, user_prompt)
