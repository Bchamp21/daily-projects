import argparse
import sys

from .decompose import ollama_llm
from .eval import load_index, run_eval
from .pipeline import decomposed, single


def main(argv=None):
    ap = argparse.ArgumentParser(description="Query decomposition for multi-company stock questions")
    ap.add_argument("question", nargs="?")
    ap.add_argument("--k", type=int, default=3, help="context budget (docs)")
    ap.add_argument("--eval", action="store_true")
    a = ap.parse_args(argv)
    llm = ollama_llm()
    if a.eval:
        res = run_eval(a.k, llm)
        print(f"{'single':>7} {'decomp':>7}  question")
        for r in res["rows"]:
            gap = f"  NO_EVIDENCE: {r['no_evidence']}" if r["no_evidence"] else ""
            print(f"{r['single']:>7} {r['decomposed']:>7}  {r['question']}{gap}")
        print(f"mean recall@{a.k}: single {res['single_recall']} -> decomposed {res['decomposed_recall']}")
        return 0 if res["decomposed_recall"] >= 0.9 else 2
    if not a.question:
        ap.error("give a question or --eval")
    idx = load_index()
    out = decomposed(idx, a.question, a.k, llm)
    print(f"plan ({out['plan']['source']}: {out['plan']['reason']})")
    for p in out["per_subquery"]:
        print(f"  {p['status']:<11} {p['subquery']} -> {p['hits']}")
    print(f"single query context:     {single(idx, a.question, a.k)}")
    print(f"decomposed context:       {out['context_ids']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
