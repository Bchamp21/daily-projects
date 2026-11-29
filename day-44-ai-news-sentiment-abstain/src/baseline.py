"""Baseline: lexicon votes + TF-IDF class-centroid similarity -> softmax confidence."""
import math
from textsim import Tfidf, cosine, tokens

LABELS = ("positive", "negative", "neutral")
POS = {"beats", "beat", "surge", "surges", "jumps", "raises", "record", "upgrade", "soar", "soars",
       "rally", "rallies", "gains", "gain", "tops", "strong", "wins", "approval", "expand", "boosts"}
NEG = {"misses", "miss", "plunge", "plunges", "falls", "cuts", "downgrade", "lawsuit", "recalls",
       "slumps", "slips", "warns", "layoffs", "probe", "weak", "drop", "drops", "loss", "sinks", "tumble", "rejects"}


def softmax(scores, temp=0.25):
    m = max(scores.values())
    e = {k: math.exp((v - m) / temp) for k, v in scores.items()}
    s = sum(e.values())
    return {k: v / s for k, v in e.items()}


class Baseline:
    def __init__(self, train):
        self.tfidf = Tfidf([t for t, _ in train])
        self.centroids = {}
        for lab in LABELS:
            vs = [self.tfidf.vec(t) for t, l in train if l == lab]
            c = {}
            for v in vs:
                for k, x in v.items():
                    c[k] = c.get(k, 0.0) + x / len(vs)
            self.centroids[lab] = c

    def scores(self, text):
        toks = set(tokens(text))
        p, n = len(toks & POS), len(toks & NEG)
        v = self.tfidf.vec(text)
        s = {lab: cosine(v, self.centroids[lab]) for lab in LABELS}
        s["positive"] += 0.3 * p
        s["negative"] += 0.3 * n
        s["neutral"] += 0.3 if p == n == 0 else 0.0
        return s

    def predict(self, text):
        """-> (label, confidence in [0,1])"""
        probs = softmax(self.scores(text))
        lab = max(probs, key=probs.get)
        return lab, probs[lab]
