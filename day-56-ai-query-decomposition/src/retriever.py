"""Tiny pure-Python TF-IDF retriever with ticker aliases (Apple -> aapl)."""
import math
import re
from collections import Counter

TICKERS = {
    "AAPL": ["apple", "aapl"],
    "MSFT": ["microsoft", "msft"],
    "NVDA": ["nvidia", "nvda"],
    "TSLA": ["tesla", "tsla"],
    "AMZN": ["amazon", "amzn"],
}
ALIAS = {a: t.lower() for t, names in TICKERS.items() for a in names}
STOP = set("a an the and or of for to in on at by is are was were be with as its it this that what which how did do does vs versus compare between both their".split())


def tokenize(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        w = ALIAS.get(w, w)
        if w in STOP or len(w) < 2:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]  # tiny stemmer: layoffs -> layoff, cuts -> cut
        out.append(w)
    return out


class TfidfIndex:
    def __init__(self, docs):
        self.docs = docs
        toks = [tokenize(d["text"]) for d in docs]
        n = len(docs)
        df = Counter(t for ts in toks for t in set(ts))
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}
        self.tokens = [set(ts) for ts in toks]
        self.vecs = [self._vec(ts) for ts in toks]

    def _vec(self, toks):
        tf = Counter(toks)
        v = {t: c * self.idf.get(t, 0.0) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def search(self, query, k=3):
        q = self._vec(tokenize(query))
        scored = []
        for i, dv in enumerate(self.vecs):
            s = sum(w * dv.get(t, 0.0) for t, w in q.items())
            if s > 0:
                scored.append((round(s, 4), i))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [(s, self.docs[i], self.tokens[i]) for s, i in scored[:k]]
