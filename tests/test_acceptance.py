"""Exercise real retrieval/export and the live orchestration without API traffic."""
import json
import re

import pytest
from docx import Document

from drafting_pipeline.cli import main
from drafting_pipeline.config import find_repo_root, PipelineConfig
from drafting_pipeline.corpus_retriever import CorpusRetriever
from drafting_pipeline.llm_client import LLMClient
from drafting_pipeline.pipeline import run_pipeline
from drafting_pipeline.section_adapter import find_ungrounded_numbers
from drafting_pipeline.skeletons import load_skeleton

ROOT = find_repo_root()


@pytest.mark.parametrize("kind", ["legal_notice", "sec138", "bail"])
def test_examples(tmp_path, kind):
    index = CorpusRetriever(ROOT)
    for i in (1, 2, 3):
        folder = ROOT / "examples" / f"{kind}_{i}"
        target = tmp_path / f"{kind}_{i}.docx"
        facts = folder / "facts.txt"
        assert main(["--type", kind, "--facts", str(facts), "--out", str(target),
                     "--reviewed", str(folder / "reviewed.json"), "--trace"]) == 0
        trace = json.loads(target.with_suffix(".trace.json").read_text())
        skel = load_skeleton(ROOT, kind, raw_facts=facts.read_text())
        ids = [s["section_id"] for s in trace["sections"]]
        assert ids == [s.id for s in skel.sections if s.required or (kind == "sec138" and i == 2)]
        rendered = " ".join(p.text for p in Document(target).paragraphs)
        assert "[" not in rendered
        for s in trace["sections"]:
            assert s["content"].split("\n")[0] in rendered
            assert s["retrieved_sources"]
            for source in s["retrieved_sources"]:
                chunk = next(c for c in index.chunks if c.chunk_id == source["chunk_id"])
                assert chunk.doc_type_hint == kind
                assert not chunk.text.startswith("Reference Sample:")
                if kind != "legal_notice":
                    assert chunk.section_heading == s["section_id"]


def test_wrong_custody_and_stale_review_blocked(tmp_path):
    target = tmp_path / "bad.docx"
    opts = dict(doc_type="bail", out_path=target, config=PipelineConfig(ROOT))
    with pytest.raises(ValueError, match="custody"):
        run_pipeline(**opts, facts_path=ROOT / "tests/fixtures/anticipatory.txt")
    with pytest.raises(ValueError, match="does not match"):
        run_pipeline(**opts, facts_path=ROOT / "facts/facts_bail_1.txt",
                     reviewed=ROOT / "examples/bail_1/reviewed.json")
    assert not target.exists()


def test_recombined_numbers_are_rejected():
    skel = load_skeleton(ROOT, "sec138")
    raw = "On 03.01.2026 and 12.02.2026, Rs. 5,00,000/- and Rs. 7,80,000/-."
    for item in ("03.02.2026", "5,80,000", "17", "ED449182735IN"):
        assert find_ungrounded_numbers(item, raw, skel) == [item]


@pytest.mark.parametrize("invented", [False, True])
def test_live_flow_with_simulated_provider(tmp_path, monkeypatch, invented):
    folder = ROOT / "examples/bail_2"
    sample = json.loads((folder / "reviewed.json").read_text())
    calls = []

    def simulate(self, system, user):
        if "Independently check" in system:
            calls.append("audit")
            assert ("Invented Person" in user) == invented
            return {"issues": ["unsupported party"] if invented else []}
        if "SECTION_ID" in system:
            assert "rba_" in user
            ids = re.findall(r"### SECTION_ID: (\w+)", user)
            return {key: sample["sections"][key] + (" Invented Person" if invented else "") for key in ids}
        calls.append("extract")
        return sample["facts"]

    monkeypatch.setattr(LLMClient, "generate_json", simulate)
    target = tmp_path / "test.docx"
    opts = dict(doc_type="bail", facts_path=folder / "facts.txt", out_path=target,
                config=PipelineConfig(ROOT, gemini_api_key="mock"))
    if invented:
        with pytest.raises(ValueError, match="factual review"):
            run_pipeline(**opts)
    else:
        run_pipeline(**opts)
    assert calls == ["extract", "audit"]
    assert target.exists() != invented
