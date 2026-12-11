import json
from pathlib import Path

from .pipeline import decomposed, single
from .retriever import TfidfIndex

DATA = Path(__file__).resolve().parent.parent / "data"


def load_index():
    return TfidfIndex(json.loads((DATA / "news.json").read_text()))


def recall(got, want):
    """want items may list alternatives: "n1|n4|n5" = any Nvidia margin story counts."""
    return sum(1 for w in want if set(w.split("|")) & set(got)) / len(want)


def run_eval(k=3, llm=None, index=None):
    index = index or load_index()
    rows = []
    for case in json.loads((DATA / "eval.json").read_text()):
        q, want = case["question"], case["expected"]
        s = single(index, q, k)
        d = decomposed(index, q, k, llm)
        rows.append({
            "question": q,
            "single": round(recall(s, want), 2),
            "decomposed": round(recall(d["context_ids"], want), 2),
            "no_evidence": [p["subquery"] for p in d["per_subquery"] if p["status"] == "NO_EVIDENCE"],
        })
    n = len(rows)
    return {
        "rows": rows,
        "single_recall": round(sum(r["single"] for r in rows) / n, 2),
        "decomposed_recall": round(sum(r["decomposed"] for r in rows) / n, 2),
    }
