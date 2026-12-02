"""Tiny TF-IDF retriever (stdlib only)."""
import math
import re
from collections import Counter

STOP = set("a an the is are was were do does did how what who and or of on in to for by its it their they them any about with at has have news".split())


def stem(t):
    """Tiny stemmer so 'raised' matches 'raise' and 'dividends' matches 'dividend'."""
    if len(t) > 4 and t.endswith("ed"):
        return t[:-1]
    if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
        return t[:-1]
    return t


def tokens(text):
    return [stem(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


class Retriever:
    def __init__(self, docs):
        self.docs = docs
        self.tfs = [Counter(tokens(d["text"] + " " + d["ticker"])) for d in docs]
        df = Counter(t for tf in self.tfs for t in tf)
        n = len(docs)
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}

    def _vec(self, tf):
        v = {t: c * self.idf.get(t, 0.0) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def search(self, query, k=3):
        q = self._vec(Counter(tokens(query)))
        scored = []
        for d, tf in zip(self.docs, self.tfs):
            dv = self._vec(tf)
            scored.append((sum(w * dv.get(t, 0.0) for t, w in q.items()), d))
        scored.sort(key=lambda x: (-x[0], x[1]["id"]))
        return [(round(s, 4), d) for s, d in scored[:k]]
