# Project Handoff & Progress Summary

**Sprint:** 8-Day Drafting R&D Sprint (Task 1 + Task 2)  
**Author / GitHub:** `DEVA266`  
**Status:** Task 1 & Task 2 complete, tested, and committed locally.

---

## 1. What Has Been Completed

### Task 1 (Corpus & Skeletons)
- `skeletons/` — Ordered section JSON skeletons for:
  - `legal-notice/` (general + 8 subtypes: `breach-of-contract`, `cheque-bounce`, `consumer-complaint`, `defamation`, `money-recovery`, `property-dispute`, `salary-non-payment`, `tenant-eviction`)
  - `sec-138-ni-act-complaint/sec_138_ni_act_complaint.json`
  - `regular-bail-application/regular_bail_application.json`
- `corpus/` — Local PDF samples (`corpus/PDF-sources/`) and structured source metadata (`corpus/sources-json/`, `corpus/sources-plain/`).

### Task 2 (Retrieval-Based Drafting Pipeline)
Built a standalone 4-stage Python CLI pipeline under `src/drafting_pipeline/`:
1. **Configuration & LLM Client (`config.py`, `llm_client.py`)**:
   - Loads `.env` / `env` (`GEMINI_API_KEY`, `GROQ_API_KEY`).
   - Supports Gemini (`gemini-2.5-flash`) with automatic fallback to Groq (`qwen/qwen3.8-27b`, `openai/gpt-oss-120b`, `allam-2-7b`), including `<think>` stripping, JSON parse retry, and 429 rate-limit backoff.
2. **Stage 1 — Structured Fact Extraction (`fact_extractor.py`)**:
   - Extracts parties, dates, INR amounts, cheque/bank details, FIR/offence details, contractual/tenancy facts, jurisdiction, and relief sought into JSON without inventing missing facts.
3. **Stage 2 — Skeleton & Corpus Retrieval (`skeletons.py`, `corpus_retriever.py`)**:
   - Loads Task 1 `ordered_sections` skeletons (with automatic `legal_notice` subtype detection) and indexes `corpus/PDF-sources/` + `corpus/sources-json/` using BM25 lexical similarity with doc-type/subtype affinity.
4. **Stage 3 — Grounded Section Adaptation (`section_adapter.py`)**:
   - Adapts retrieved sample sections to extracted facts in exact skeleton order (in batches of 4 sections), inserts `[PLACEHOLDER]` markers for missing registry fields, and runs `find_ungrounded_numbers` to flag ungrounded numbers.
5. **Stage 4 — `.docx` Exporter & CLI (`docx_exporter.py`, `pipeline.py`, `cli.py`)**:
   - Exports formatted court-ready `.docx` pleadings (1-inch margins, Times New Roman 12pt, 1.5 line spacing, centered headers, justified body paragraphs, page numbers).
   - Optional PDF conversion via LibreOffice (`--pdf`) and JSON trace output (`--trace`).
   - Installed CLI entrypoint via `pyproject.toml`: `generate --type <legal_notice|sec138|bail> --facts facts.txt --out draft.docx`.

### Test Data, Unit Tests & Verification
- `facts/` — 9 synthetic fact patterns (3 each for `legal_notice`, `sec138`, `bail`).
- `tests/test_pipeline.py` — 5 unit tests covering skeleton ordering, subtype inference, BM25 corpus retrieval, numeric grounding checks, and `.docx` export (**5/5 passing** via `.venv/bin/pytest -v`).
- End-to-end CLI verified on **all 9 fact patterns** (`legal_notice_1..3`, `facts_sec138_1..3`, `facts_bail_1..3`) using `--provider groq --trace` (since the local `GEMINI_API_KEY` returned `402 RESOURCE_EXHAUSTED`).
- `README.md` — Full setup and run documentation.
- `.gitignore` — Excludes `env`, `.env`, `.venv/`, `out/`, `*.docx`, `*.pdf`, `__pycache__/`, `.pytest_cache/`.

---

## 2. Continuing on Your Other PC

After cloning the new repository on your other PC:

```bash
git clone <NEW_REPO_URL>
cd <NEW_REPO_NAME>

# Create virtual environment and install
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# Recreate .env (excluded from git for security)
cat << 'EOF' > .env
GEMINI_API_KEY=your_gemini_key_if_funded
GROQ_API_KEY=your_groq_key
EOF

# Verify unit tests
pytest -v

# Generate a draft
generate --type sec138 --facts facts/facts_sec138_1.txt --out out/sec138_1.docx --provider groq --trace
```
