"""Benchmark Stage 1 (fast TF-IDF) vs Stage 2 (cross-feature reranker)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .pipeline import TwoStageSearch, load_documents

DEFAULT_EVAL_PATH = Path(__file__).resolve().parent.parent / "data" / "eval_queries.json"


@dataclass(frozen=True)
class EvalSummary:
    total: int
    stage1_hit1: float
    stage2_hit1: float
    stage1_mrr3: float
    stage2_mrr3: float
    stage1_recall3: float
    stage2_recall3: float
    passed: bool


def _reciprocal_rank(ranked_ids: list[str], expected_id: str, k: int = 3) -> float:
    for idx, doc_id in enumerate(ranked_ids[:k]):
        if doc_id == expected_id:
            return 1.0 / (idx + 1)
    return 0.0


def run_eval(
    eval_path: Path = DEFAULT_EVAL_PATH,
    use_llm: bool = False,
) -> tuple[EvalSummary, list[dict[str, object]]]:
    cases = json.loads(eval_path.read_text(encoding="utf-8"))
    engine = TwoStageSearch(load_documents())

    s1_hits = 0
    s2_hits = 0
    s1_mrr = 0.0
    s2_mrr = 0.0
    s1_rec3 = 0
    s2_rec3 = 0
    rows: list[dict[str, object]] = []

    for case in cases:
        query = case["query"]
        expected = case["expected_id"]
        cands, reranked = engine.search(query, stage1_k=6, top_k=3, use_llm=use_llm)
        s1_ids = [c.doc.id for c in cands]
        s2_ids = [r.doc_id for r in reranked]

        s1_top1 = s1_ids[0] if s1_ids else None
        s2_top1 = s2_ids[0] if s2_ids else None

        s1_hits += int(s1_top1 == expected)
        s2_hits += int(s2_top1 == expected)
        s1_mrr += _reciprocal_rank(s1_ids, expected, k=3)
        s2_mrr += _reciprocal_rank(s2_ids, expected, k=3)
        s1_rec3 += int(expected in s1_ids[:3])
        s2_rec3 += int(expected in s2_ids[:3])

        rows.append({
            "query": query,
            "expected": expected,
            "stage1_top1": s1_top1,
            "stage2_top1": s2_top1,
            "improved": (s1_top1 != expected) and (s2_top1 == expected),
        })

    n = max(len(cases), 1)
    summary = EvalSummary(
        total=len(cases),
        stage1_hit1=round(s1_hits / n, 3),
        stage2_hit1=round(s2_hits / n, 3),
        stage1_mrr3=round(s1_mrr / n, 3),
        stage2_mrr3=round(s2_mrr / n, 3),
        stage1_recall3=round(s1_rec3 / n, 3),
        stage2_recall3=round(s2_rec3 / n, 3),
        passed=(s2_hits / n) >= 0.9 and (s2_mrr / n) > (s1_mrr / n),
    )
    return summary, rows
