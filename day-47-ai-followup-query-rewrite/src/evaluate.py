"""Compare hit@1 and MRR: raw follow-up question vs rewritten query."""
import json
from pathlib import Path

from rewriter import RuleRewriter
from retriever import Retriever

DATA = Path(__file__).resolve().parent.parent / "data"


def load():
    docs = json.loads((DATA / "news.json").read_text())
    convs = json.loads((DATA / "conversations.json").read_text())
    return docs, convs


def rank_of(hits, gold):
    for i, (_, d) in enumerate(hits, 1):
        if d["id"] == gold:
            return i
    return None


def evaluate(docs, convs, make_rewriter=RuleRewriter, k=5):
    r = Retriever(docs)
    rows = []
    for conv in convs:
        rw = make_rewriter() if make_rewriter else None
        for turn in conv["turns"]:
            q = rw.rewrite(turn["q"]) if rw else turn["q"]
            rows.append({"conv": conv["name"], "q": turn["q"], "query": q,
                         "gold": turn["gold"], "rank": rank_of(r.search(q, k), turn["gold"])})
    n = len(rows)
    return {
        "hit@1": round(sum(x["rank"] == 1 for x in rows) / n, 3),
        "mrr": round(sum(1 / x["rank"] for x in rows if x["rank"]) / n, 3),
        "rows": rows,
    }


def compare(docs, convs):
    return {"raw": evaluate(docs, convs, None), "rewritten": evaluate(docs, convs, RuleRewriter)}
