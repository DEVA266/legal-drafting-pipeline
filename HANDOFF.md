# Draft generation handoff · 17 December 2026

The original handoff reported nine successful Groq runs on a different machine. Those results predate the changes here. Neither provider key was configured during this review.

## Reproducible results

- Nine separately drafted synthetic examples, three per type. See examples/ for the full inputs and saved section text. The test suite renders all nine through the CLI and checks section order, retrieval type and output text.
- Three one-page notices and six two-page pleadings rendered in LibreOffice. The samples are unsigned and court registry numbers are left open.
- The old pre-arrest scenario is a negative test. The Madurai example replaces it for regular bail.
- Task 1 source metadata is used for attribution. The complaint and bail passages are curated paraphrases. Sample selection is restricted by document type.
- The live flow has a simulated provider test for success and rejection. This tests orchestration, not real model accuracy.

## Remaining verification

Follow README.md with a configured provider. Run each examples/*/facts.txt without --reviewed into a separate directory. Compare each claim to the supplied facts, check the skeleton requirements and source URLs in each trace, and record any missing or unsupported content before accepting the live run. Do not treat saved-example exports as evidence of live model performance.

The source register records a local path only for the directly uploaded tenant notice. No public URL has been inferred.
