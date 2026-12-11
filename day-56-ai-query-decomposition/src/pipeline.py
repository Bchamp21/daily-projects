"""Single-query vs decomposed retrieval, same context budget k."""
from .decompose import decompose, find_tickers, topic_words


def single(index, question, k=3):
    return [d["id"] for _, d, _ in index.search(question, k)]


def on_topic(sub, doc_tokens):
    """A hit counts only if it mentions the sub-question's company AND a topic word."""
    tickers = [t.lower() for t in find_tickers(sub)]
    topic = set(topic_words(sub))
    has_ticker = all(t in doc_tokens for t in tickers)
    return has_ticker and (not topic or bool(topic & doc_tokens))


def decomposed(index, question, k=3, llm=None):
    plan = decompose(question, llm)
    per = []
    for sub in plan["subqueries"]:
        hits = [d["id"] for _, d, toks in index.search(sub, max(3 * k, 10)) if on_topic(sub, toks)][:k]
        per.append({"subquery": sub, "hits": hits, "status": "OK" if hits else "NO_EVIDENCE"})
    merged, rank = [], 0
    while len(merged) < k and any(rank < len(p["hits"]) for p in per):
        for p in per:  # round-robin so every company gets a slot
            if rank < len(p["hits"]) and p["hits"][rank] not in merged and len(merged) < k:
                merged.append(p["hits"][rank])
        rank += 1
    return {"plan": plan, "per_subquery": per, "context_ids": merged}
