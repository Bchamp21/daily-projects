"""Text -> vectors. Pure-Python TF-IDF, with optional Ollama embeddings."""
import json
import math
import os
import re
import urllib.request

STOP = set("a an the and or of on in to for as at by over after is are this that with from its".split())


def tokenize(text):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


class TfidfIndex:
    def __init__(self, texts):
        self.docs = [tokenize(t) for t in texts]
        n = len(self.docs)
        df = {}
        for toks in self.docs:
            for t in set(toks):
                df[t] = df.get(t, 0) + 1
        # smoothed idf: rare words weigh more
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
        self.vectors = [self.vectorize_tokens(toks) for toks in self.docs]

    def vectorize_tokens(self, toks):
        tf = {}
        for t in toks:
            if t in self.idf:
                tf[t] = tf.get(t, 0) + 1
        vec = {t: c * self.idf[t] for t, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    def vectorize(self, text):
        return self.vectorize_tokens(tokenize(text))


def cosine(a, b):
    """Cosine of two unit vectors (dict or list)."""
    if isinstance(a, dict):
        if len(a) > len(b):
            a, b = b, a
        return sum(v * b.get(t, 0.0) for t, v in a.items())
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def ollama_embed(texts, model="nomic-embed-text", timeout=3):
    """Return dense vectors from local Ollama, or None if it isn't reachable."""
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    try:
        body = json.dumps({"model": model, "input": texts}).encode()
        req = urllib.request.Request(host + "/api/embed", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            vecs = json.loads(r.read())["embeddings"]
        return vecs if len(vecs) == len(texts) else None
    except Exception:
        return None


def embed_all(query, texts, use_ollama=False):
    """Return (query_vec, doc_vecs, backend)."""
    if use_ollama:
        vecs = ollama_embed([query] + list(texts))
        if vecs:
            return vecs[0], vecs[1:], "ollama"
    idx = TfidfIndex(texts)
    return idx.vectorize(query), idx.vectors, "tfidf"
