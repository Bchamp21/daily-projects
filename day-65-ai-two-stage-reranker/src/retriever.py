"""Stage 1: Fast bag-of-words TF-IDF retriever (high recall, order-blind)."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "in", "is", "it", "of", "on", "or", "that", "the", "this", "to",
    "was", "were", "while", "with",
}

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


@dataclass(frozen=True)
class Document:
    id: str
    ticker: str
    title: str
    text: str


@dataclass(frozen=True)
class Candidate:
    doc: Document
    stage1_score: float
    stage1_rank: int


class FastRetriever:
    """Simple TF-IDF cosine retriever over document body text (fast, order-blind)."""

    def __init__(self, docs: list[Document]) -> None:
        self.docs = list(docs)
        self._doc_tokens: list[list[str]] = [tokenize(d.text) for d in self.docs]
        self._idf = self._compute_idf(self._doc_tokens)
        self._doc_vecs = [self._tfidf_vec(toks) for toks in self._doc_tokens]

    @staticmethod
    def _compute_idf(tokenized_docs: list[list[str]]) -> dict[str, float]:
        n = max(len(tokenized_docs), 1)
        df: Counter[str] = Counter()
        for toks in tokenized_docs:
            for t in set(toks):
                df[t] += 1
        return {t: math.log((n + 1) / (freq + 1)) + 1.0 for t, freq in df.items()}

    def _tfidf_vec(self, tokens: list[str]) -> dict[str, float]:
        if not tokens:
            return {}
        counts = Counter(tokens)
        total = len(tokens)
        return {t: (c / total) * self._idf.get(t, 1.0) for t, c in counts.items()}

    @staticmethod
    def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
        if not a or not b:
            return 0.0
        dot = sum(val * b.get(k, 0.0) for k, val in a.items())
        if dot == 0.0:
            return 0.0
        norm_a = math.sqrt(sum(v * v for v in a.values()))
        norm_b = math.sqrt(sum(v * v for v in b.values()))
        return dot / (norm_a * norm_b)

    def retrieve(self, query: str, top_n: int = 6) -> list[Candidate]:
        q_tokens = tokenize(query)
        if not q_tokens:
            return []
        q_vec = self._tfidf_vec(q_tokens)
        scored: list[tuple[float, Document]] = []
        for doc, d_vec in zip(self.docs, self._doc_vecs):
            score = self._cosine(q_vec, d_vec)
            if score > 0.0:
                scored.append((score, doc))
        scored.sort(key=lambda pair: (-pair[0], pair[1].id))
        return [
            Candidate(doc=doc, stage1_score=round(score, 4), stage1_rank=idx + 1)
            for idx, (score, doc) in enumerate(scored[:top_n])
        ]
