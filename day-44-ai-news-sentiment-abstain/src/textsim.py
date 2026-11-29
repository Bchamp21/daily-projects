"""Tiny stdlib TF-IDF + cosine (used by the baseline and the few-shot selector)."""
import math
import re
from collections import Counter

STOP = {"a", "an", "the", "of", "to", "and", "on", "as", "for", "in", "at", "after", "with", "by", "new", "its", "is"}


def tokens(text):
    return [t for t in re.findall(r"[a-z]+", text.lower()) if t not in STOP]


class Tfidf:
    def __init__(self, docs):
        self.n = len(docs)
        df = Counter(t for d in docs for t in set(tokens(d)))
        self.idf = {t: math.log((1 + self.n) / (1 + c)) + 1 for t, c in df.items()}

    def vec(self, text):
        tf = Counter(tokens(text))
        v = {t: c * self.idf.get(t, 0.0) for t, c in tf.items() if t in self.idf}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0.0) for t, x in a.items())
