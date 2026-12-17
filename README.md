# ReflexLaw drafting research

[Download the nine synthetic examples](ReflexLaw-drafts.zip) in Word and PDF with their inputs and retrieval traces. These unsigned examples use saved drafts in offline mode.

Generate a legal notice, Section 138 complaint or regular bail application from plain text. Use only public or synthetic materials. The live command sends facts and sample excerpts to configured providers. Keep all client data out of this research project.

## Setup

Use Python 3.10+ from the repository root. LibreOffice is optional for PDF conversion.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest -q
```

For live generation set GROQ_API_KEY or GEMINI_API_KEY in a local .env file. The CLI defaults to Gemini if configured and can fall back to the other configured provider. Use --provider groq or --provider gemini to select the first provider and --model to override its model. Set only one key if you want to restrict calls to one provider.

## Generate from new facts

```bash
generate --type legal_notice --facts facts.txt --out draft.docx
generate --type sec138 --facts examples/sec138_2/facts.txt --out out/company.docx --trace
generate --type bail --facts examples/bail_3/facts.txt --out out/parity.docx --trace --pdf
```

Legal notices support --subtype, for example tenant_eviction or breach_of_contract. The default is inferred. For complaints include the collection branch, debt, each cheque and return memo, service evidence, payment status and filing date. For regular bail include custody, prior applications, antecedents, grounds and actual undertakings. Missing details may appear as bracketed review prompts. Resolve them before use.

## Reproduce the nine examples offline

The examples contain separately authored drafts and case summaries tied to their exact input by SHA-256. The **reviewed** path re-runs retrieval, validation and Word export with that saved text. It does not call a provider. Its trace records current retrieval candidates. It cannot draft a new case. The **live** path above performs extraction and adaptation from scratch.

```bash
for kind in legal_notice sec138 bail
do
  for i in 1 2 3
  do
    case_dir="examples/${kind}_${i}"
    generate --type "$kind" --facts "$case_dir/facts.txt" --reviewed "$case_dir/reviewed.json" --out "out/${kind}_${i}.docx" --trace || exit 1
  done
done
```

Each example input labels supplemental synthetic instructions. The original pre-arrest bail scenario is retained as tests/fixtures/anticipatory.txt. The replacement is a separate fictional Madurai case.

## How drafting works

1. Extract structured facts, choose the Task 1 skeleton, and preserve its section order.
2. Rank sample passages with BM25 and fact overlap. Notices use matching and general Task 1 PDF passages. Complaint and bail examples use section IDs and original paraphrases in corpus/sections.json based on the formats identified by ni138_01, ni138_03, rba_01 and rba_03. These are adaptations, not source quotations. Source records are in corpus/sources-json. A directly uploaded tenant PDF lacks a public URL.
3. In live mode the model drafts up to four sections per call. A separate model pass checks claims and mandatory averments. Required empty sections and detected unsupported numeric values block export. A failed run does not replace a previous draft.
4. Export A4 DOCX with numbered paragraphs, page fields, prayer and verification where applicable. Use --trace for JSON containing facts, section text, source references and scores.

## Review limits

The checks cannot prove factual truth, correct attribution, legal sufficiency, timing or local filing compliance. A date appearing in the wrong role can pass numeric checks. The model can miss issues or reject valid text. Review all names, figures, court details, limitation, annexures, signatures and procedural requirements. The examples are unsigned research drafts. The complaint with two service dates explicitly uses the later date for its calculation. Confirm the operative date independently. Interest in the contract notice is the amount claimed in the input, not a recalculation.

The project exports the main document. Supporting exhibits, executed affidavits and authority documents require separate preparation.
