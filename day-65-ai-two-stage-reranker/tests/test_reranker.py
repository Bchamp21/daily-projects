"""Tests for two-stage retrieval + reranker."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from src.cli import main as cli_main
from src.eval import run_eval
from src.pipeline import TwoStageSearch, load_documents
from src.reranker import parse_llm_ranking, rerank, score_cross_features
from src.retriever import Candidate, Document, FastRetriever


def test_stage1_retrieves_expected_in_pool() -> None:
    docs = load_documents()
    retriever = FastRetriever(docs)
    cands = retriever.retrieve("AAPL iPhone revenue growth", top_n=6)
    ids = [c.doc.id for c in cands]
    assert "d01" in ids
    assert len(cands) <= 6


def test_stage2_promotes_primary_subject_over_distractor() -> None:
    docs = [
        Document(
            id="distractor",
            ticker="MSFT",
            title="MSFT cloud revenue grows; compares hardware to AAPL",
            text="MSFT posted cloud revenue growth while analysts compared AAPL iPhone revenue growth cycles.",
        ),
        Document(
            id="target",
            ticker="AAPL",
            title="AAPL Q3 iPhone revenue jumps 11%",
            text="AAPL reported Q3 iPhone revenue jumped 11% on strong flagship upgrades.",
        ),
    ]
    engine = TwoStageSearch(docs)
    _, results = engine.search("AAPL iPhone revenue growth", stage1_k=6, top_k=2, use_llm=False)
    assert results[0].doc_id == "target"
    assert results[0].signals["subject"] == 1.0
    assert results[1].signals["subject"] == 0.0


def test_proximity_prefers_tighter_term_cluster() -> None:
    tight = Document(
        id="tight",
        ticker="NVDA",
        title="NVDA Blackwell shipments",
        text="NVDA Blackwell GPU shipments surged this quarter.",
    )
    spread = Document(
        id="spread",
        ticker="NVDA",
        title="NVDA quarterly update",
        text="NVDA discussed gaming, automotive, networking, robotics, software, and later mentioned Blackwell and shipments.",
    )
    s_tight, sig_tight = score_cross_features("NVDA Blackwell shipments", Candidate(tight, 0.5, 2))
    s_spread, sig_spread = score_cross_features("NVDA Blackwell shipments", Candidate(spread, 0.5, 1))
    assert sig_tight["proximity"] > sig_spread["proximity"]
    assert s_tight > s_spread


def test_parse_llm_ranking_handles_fences_and_missing_ids() -> None:
    raw = 'Here is the order:\n' + chr(96) * 3 + 'json\n["d03", "fake_id", "d03", "d01"]\n' + chr(96) * 3
    parsed = parse_llm_ranking(raw, ["d01", "d02", "d03"])
    assert parsed == ["d03", "d01", "d02"]


def test_parse_llm_ranking_rejects_garbage() -> None:
    assert parse_llm_ranking("no json here", ["d01", "d02"]) is None
    assert parse_llm_ranking('["unknown"]', ["d01", "d02"]) is None


def test_llm_reranker_fallback_when_call_fails() -> None:
    docs = load_documents()
    cands = FastRetriever(docs).retrieve("JPM net interest income guidance", top_n=4)
    with patch("src.reranker._call_llm_rerank", return_value=(None, "offline-fallback")):
        results = rerank("JPM net interest income guidance", cands, top_k=2, use_llm=True)
    assert results[0].doc_id == "d11"
    assert results[0].backend == "cross-features (llm-fallback)"


def test_empty_query_returns_empty() -> None:
    engine = TwoStageSearch()
    cands, results = engine.search("   ", stage1_k=6, top_k=3, use_llm=False)
    assert cands == []
    assert results == []


def test_eval_stage2_beats_stage1() -> None:
    summary, _ = run_eval(use_llm=False)
    assert summary.total == 8
    assert summary.stage2_hit1 >= 0.9
    assert summary.stage2_mrr3 > summary.stage1_mrr3
    assert summary.passed is True


def test_cli_eval_and_search_exit_codes(tmp_path: Path) -> None:
    assert cli_main(["--eval", "--offline"]) == 0
    assert cli_main(["AAPL iPhone revenue growth", "--offline"]) == 0
    assert cli_main(["zzzznonexistenttoken", "--offline"]) == 1

    bad_eval = tmp_path / "bad_eval.json"
    bad_eval.write_text(json.dumps([{"query": "AAPL iPhone", "expected_id": "d18"}]), encoding="utf-8")
    summary, _ = run_eval(eval_path=bad_eval, use_llm=False)
    assert summary.passed is False
