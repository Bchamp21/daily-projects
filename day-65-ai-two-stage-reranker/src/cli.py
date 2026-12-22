"""CLI for two-stage retrieval + reranking and eval gate."""

from __future__ import annotations

import argparse
import sys

from .eval import run_eval
from .pipeline import TwoStageSearch


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Two-stage stock-news retriever + reranker")
    parser.add_argument("query", nargs="?", help="Search query (omit when using --eval)")
    parser.add_argument("--stage1-k", type=int, default=6, help="Stage 1 candidate pool size")
    parser.add_argument("--top-k", type=int, default=3, help="Final results after reranking")
    parser.add_argument("--offline", action="store_true", help="Skip Ollama/Groq env vars")
    parser.add_argument("--eval", action="store_true", help="Run Stage 1 vs Stage 2 benchmark")
    args = parser.parse_args(argv)

    if args.eval:
        summary, rows = run_eval(use_llm=not args.offline)
        print(f"Eval ({summary.total} queries)")
        print(
            f"  Stage 1 (TF-IDF)   : Hit@1={summary.stage1_hit1:.2f}  "
            f"MRR@3={summary.stage1_mrr3:.2f}  Recall@3={summary.stage1_recall3:.2f}"
        )
        print(
            f"  Stage 2 (Reranker) : Hit@1={summary.stage2_hit1:.2f}  "
            f"MRR@3={summary.stage2_mrr3:.2f}  Recall@3={summary.stage2_recall3:.2f}"
        )
        for row in rows:
            mark = "FIXED" if row["improved"] else ("OK" if row["stage2_top1"] == row["expected"] else "MISS")
            print(f"  [{mark:5}] {row['query']} (s1={row['stage1_top1']} -> s2={row['stage2_top1']}, exp={row['expected']})")
        return 0 if summary.passed else 2

    if not args.query:
        parser.error("Provide a search query or pass --eval")

    engine = TwoStageSearch()
    _, results = engine.search(
        args.query,
        stage1_k=args.stage1_k,
        top_k=args.top_k,
        use_llm=not args.offline,
    )
    if not results:
        print("No matching news snippets found.")
        return 1

    print(f"Query: {args.query}  (backend: {results[0].backend})")
    for r in results:
        move = f"+{r.rank_delta}" if r.rank_delta > 0 else str(r.rank_delta)
        print(
            f"  #{r.stage2_rank} [{r.doc_id} {r.ticker}] (was #{r.stage1_rank}, {move}) "
            f"s2={r.stage2_score:.3f} s1={r.stage1_score:.3f} | {r.title}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
