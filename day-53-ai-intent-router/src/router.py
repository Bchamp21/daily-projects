"""Semantic intent router for a stock assistant.

Sends each question to the right tool: SQL (prices), RAG (news), calculator (portfolio math),
or refuse (off-topic). Low confidence -> ask an LLM (optional) or ask the user to clarify.
"""
from __future__ import annotations

import json
import math
import os
import re
import urllib.request
from collections import Counter
from dataclasses import dataclass
from typing import Callable, Optional

ROUTES = ("price_lookup", "news_search", "portfolio_math", "off_topic")
CLARIFY = "clarify"
STOP = set("a an the is are was were of to in on for and or what whats how did do does me my i it its by at with be this that from show tell give".split())


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9%$]+", text.lower()):
        if w in STOP:
            continue
        if len(w) > 4 and w.endswith("s"):
            w = w[:-1]  # tiny stemmer: prices -> price
        out.append(w)
    return out


class TfIdf:
    def __init__(self, docs: list[str]):
        self.n = len(docs)
        df = Counter(t for d in docs for t in set(tokens(d)))
        self.idf = {t: math.log((1 + self.n) / (1 + c)) + 1 for t, c in df.items()}

    def vec(self, text: str) -> dict[str, float]:
        tf = Counter(t for t in tokens(text) if t in self.idf)  # unknown words carry no signal
        v = {t: c * self.idf[t] for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0.0) for t, x in a.items())


@dataclass
class Decision:
    route: str
    score: float
    margin: float
    source: str  # "embed" | "llm" | "clarify"


LLM = Callable[[str, list[str]], str]


class Router:
    def __init__(self, examples: dict[str, list[str]], min_score: float = 0.25,
                 min_margin: float = 0.08, llm: Optional[LLM] = None):
        unknown = set(examples) - set(ROUTES)
        if unknown:
            raise ValueError(f"unknown routes: {sorted(unknown)}")
        self.min_score, self.min_margin, self.llm = min_score, min_margin, llm
        self.tfidf = TfIdf([u for us in examples.values() for u in us])
        self.index = {r: [self.tfidf.vec(u) for u in us] for r, us in examples.items()}

    def scores(self, question: str) -> dict[str, float]:
        q = self.tfidf.vec(question)
        # route score = similarity to its closest example (1-NN beats centroids for mixed phrasing)
        return {r: max((cosine(q, e) for e in vecs), default=0.0) for r, vecs in self.index.items()}

    def route(self, question: str) -> Decision:
        ranked = sorted(self.scores(question).items(), key=lambda kv: -kv[1])
        (best, s1), (_, s2) = ranked[0], ranked[1]
        margin = s1 - s2
        if s1 >= self.min_score and margin >= self.min_margin:
            return Decision(best, s1, margin, "embed")
        if self.llm is not None:  # gray zone -> let the LLM pick, but only from the top 2
            choices = [r for r, _ in ranked[:2]]
            try:
                label = self.llm(question, choices).strip().lower()
            except Exception:
                label = ""
            if label in choices:
                return Decision(label, s1, margin, "llm")
        return Decision(CLARIFY, s1, margin, "clarify")


def ollama_llm(model: str = "llama3.2") -> Optional[LLM]:
    host = os.environ.get("OLLAMA_HOST")
    if not host:
        return None

    def call(question: str, choices: list[str]) -> str:
        prompt = (f"Classify the question into exactly one label from {choices}. "
                  f"Reply with the label only.\nQuestion: {question}")
        body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
        req = urllib.request.Request(f"{host.rstrip('/')}/api/generate", body,
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())["response"]
    return call


def evaluate(router: Router, rows: list[dict]) -> dict:
    """accuracy on answered rows, coverage, wrong-tool count, confusion matrix."""
    confusion: dict[str, Counter] = {}
    answered = correct = 0
    for row in rows:
        d = router.route(row["q"])
        confusion.setdefault(row["route"], Counter())[d.route] += 1
        if d.route != CLARIFY:
            answered += 1
            correct += d.route == row["route"]
    n = len(rows)
    return {
        "n": n,
        "coverage": round(answered / n, 2) if n else 0.0,
        "accuracy": round(correct / answered, 2) if answered else 0.0,
        "wrong_tool": answered - correct,
        "confusion": {k: dict(v) for k, v in confusion.items()},
    }


def sweep(examples: dict[str, list[str]], rows: list[dict], margins=(0.0, 0.04, 0.08, 0.12, 0.16)) -> list[dict]:
    out = []
    for m in margins:
        r = evaluate(Router(examples, min_margin=m), rows)
        out.append({"min_margin": m, **{k: r[k] for k in ("coverage", "accuracy", "wrong_tool")}})
    return out


def load(path_routes: str, path_eval: str) -> tuple[dict[str, list[str]], list[dict]]:
    with open(path_routes) as f:
        examples = json.load(f)
    with open(path_eval) as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return examples, rows
