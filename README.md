# Retrieval-Based Legal Drafting Pipeline

A standalone CLI pipeline that converts raw, unstructured case facts (`facts.txt`) into court-ready `.docx` legal drafts (with optional PDF export) using **retrieval-based drafting** over the Task 1 corpus and skeletons.

Unlike fixed-template fill-in systems, this pipeline extracts structured facts, retrieves the closest matching sample sections from the Task 1 corpus for each section of the target skeleton, and adapts the retrieved legal prose strictly to the input facts.

---

## Pipeline Architecture

1. **Structured Fact Extraction (`src/drafting_pipeline/fact_extractor.py`)**
   Parses raw plain-text case facts into structured JSON (parties, dates, INR amounts, cheque/bank details, FIR/offence details, contractual/tenancy facts, jurisdiction, and relief sought) without inventing any missing facts.
2. **Section-by-Section Corpus Retrieval (`src/drafting_pipeline/corpus_retriever.py`)**
   Indexes the Task 1 corpus (`corpus/PDF-sources/` and `corpus/sources-json/`) and uses BM25 lexical similarity with document-type/subtype affinity to retrieve the closest matching sample sections for every section in the target skeleton (`skeletons/`).
3. **Grounded LLM Section Adaptation (`src/drafting_pipeline/section_adapter.py`)**
   Adapts each retrieved sample section to the extracted facts in exact skeleton order. Missing registry/procedural fields (e.g., Case No., Advocate Name) are rendered as explicit `[PLACEHOLDER]` markers rather than fabricated values, and a deterministic numeric grounding check flags any ungrounded numbers.
4. **Court-Ready `.docx` Export (`src/drafting_pipeline/docx_exporter.py`)**
   Renders the ordered sections into a formatted `.docx` pleading (1-inch margins, Times New Roman 12pt, 1.5 line spacing, centered court/document headers, justified body paragraphs, section headings, and page-numbered footers). Optional PDF export is supported via LibreOffice (`--pdf`).

---

## Supported Document Types

- `legal_notice` — Auto-selects the matching `skeletons/legal-notice/` subtype (e.g., `breach_of_contract`, `money_recovery`, `tenant_eviction`, `salary_non_payment`, `cheque_bounce`, `property_dispute`, `consumer_complaint`, `defamation`, or `general`) or accepts `--subtype`.
- `sec138` — Section 138 r/w 142 Negotiable Instruments Act, 1881 complaint (`skeletons/sec-138-ni-act-complaint/`).
- `bail` — Regular Bail Application under BNSS / CrPC (`skeletons/regular-bail-application/`).

---

## Setup

```bash
# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install the package and CLI entrypoint
pip install -e .
```

### API Key Configuration

Create a `.env` (or `env`) file in the project root with at least one LLM provider key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GROQ_API_KEY=your_groq_api_key_here
```

- **Default provider:** `gemini` (`gemini-2.5-flash`), with automatic fallback to `groq` (`qwen/qwen3.8-27b` / `openai/gpt-oss-120b` / `allam-2-7b`) if unavailable.
- You can also force a provider via `--provider gemini` or `--provider groq`.

---

## Usage

```bash
generate --type <legal_notice|sec138|bail> --facts facts.txt --out draft.docx
```

### Examples

```bash
# Legal Notice
generate --type legal_notice --facts facts/legal_notice_1.txt --out out/legal_notice_1.docx

# Section 138 NI Act Complaint
generate --type sec138 --facts facts/facts_sec138_1.txt --out out/sec138_1.docx

# Regular Bail Application (with trace JSON + optional PDF)
generate --type bail --facts facts/facts_bail_1.txt --out out/bail_1.docx --trace --pdf
```

### Optional Flags

- `--subtype <name>` — Override `legal_notice` skeleton subtype.
- `--provider <gemini|groq>` — Select LLM provider.
- `--model <model_id>` — Override default model for the chosen provider.
- `--pdf` — Also export `.pdf` alongside `.docx` (requires LibreOffice `soffice`).
- `--trace` — Write a `.trace.json` file containing extracted facts, retrieved corpus chunks/scores, and grounding checks.

---

## Running Tests

```bash
.venv/bin/pytest -v
```
