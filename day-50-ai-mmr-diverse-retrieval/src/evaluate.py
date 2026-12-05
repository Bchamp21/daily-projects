"""Compare plain top-k vs MMR: distinct relevant stories in the top k."""
import json
from pathlib import Path

from .mmr import mmr, top_k
from .vectors import embed_all

DATA = Path(__file__).resolve().parent.parent / "data"


def load():
    news = json.loads((DATA / "news.json").read_text())
    queries = json.loads((DATA / "queries.json").read_text())
    return news, queries


def distinct_relevant(order, news, relevant):
    return len({news[i]["story"] for i in order} & set(relevant))


def evaluate(k=3, lam=0.6, use_ollama=False):
    news, queries = load()
    texts = [n["text"] for n in news]
    rows = []
    for q in queries:
        qv, dv, backend = embed_all(q["query"], texts, use_ollama)
        plain, div = top_k(qv, dv, k), mmr(qv, dv, k, lam)
        rows.append({"query": q["query"], "backend": backend,
                     "plain": distinct_relevant(plain, news, q["relevant"]),
                     "mmr": distinct_relevant(div, news, q["relevant"]),
                     "possible": min(k, len(q["relevant"]))})
    return rows


if __name__ == "__main__":
    rows = evaluate()
    print(f"{'query':28} plain  mmr  (max)")
    for r in rows:
        print(f"{r['query']:28} {r['plain']:>5} {r['mmr']:>4}  ({r['possible']})")
    print("avg distinct stories@3  plain=%.2f  mmr=%.2f" % (
        sum(r["plain"] for r in rows) / len(rows), sum(r["mmr"] for r in rows) / len(rows)))
