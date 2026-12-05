import os

import pytest

from src.evaluate import evaluate, load
from src.mmr import collapse_duplicates, mmr, top_k
from src.vectors import TfidfIndex, cosine, embed_all, ollama_embed

NEWS, _ = load()
TEXTS = [n["text"] for n in NEWS]


def vecs(q):
    idx = TfidfIndex(TEXTS)
    return idx.vectorize(q), idx.vectors


def stories(order):
    return [NEWS[i]["story"] for i in order]


def test_plain_topk_is_redundant():
    q, d = vecs("apple iphone earnings")
    s = stories(top_k(q, d, 3))
    assert s.count("aapl-earnings") == 3   # same wire story three times


def test_mmr_diversifies():
    q, d = vecs("apple iphone earnings")
    s = stories(mmr(q, d, 3, lam=0.6))
    assert len(set(s)) == 3
    assert s[0] == "aapl-earnings"          # first pick is still the most relevant


def test_lambda_one_equals_plain():
    q, d = vecs("nvidia chip earnings")
    assert mmr(q, d, 4, lam=1.0) == top_k(q, d, 4)


def test_mmr_never_returns_irrelevant_docs():
    q, d = vecs("nvidia chip earnings")
    for i in mmr(q, d, 10, lam=0.3):
        assert cosine(q, d[i]) > 0


def test_k_larger_than_pool_and_bad_lambda():
    q, d = vecs("tesla deliveries")
    assert len(mmr(q, d, 50)) <= len(d)
    assert mmr(q, d, 0) == []
    with pytest.raises(ValueError):
        mmr(q, d, 3, lam=1.5)


def test_collapse_duplicates_groups_wire_copies():
    q, d = vecs("apple iphone earnings")
    groups = collapse_duplicates(top_k(q, d, 10), d)
    big = max(groups, key=lambda g: len(g[1]))
    assert sorted(stories([big[0]] + big[1])) == ["aapl-earnings"] * 3


def test_eval_mmr_beats_plain():
    rows = evaluate(k=3, lam=0.6)
    assert sum(r["mmr"] for r in rows) > sum(r["plain"] for r in rows)
    assert all(r["mmr"] >= r["plain"] for r in rows)


def test_ollama_fallback_when_down(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:9")
    assert ollama_embed(["x"], timeout=1) is None
    _, _, backend = embed_all("apple", TEXTS, use_ollama=True)
    assert backend == "tfidf"


def test_dense_cosine():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 2]) == pytest.approx(0.0)
