"""Maximal Marginal Relevance: relevant AND different from what's already picked."""
from .vectors import cosine


def top_k(q, docs, k):
    """Plain retrieval: highest similarity first."""
    scores = [cosine(q, d) for d in docs]
    order = sorted(range(len(docs)), key=lambda i: (-scores[i], i))
    return [i for i in order if scores[i] > 0][:k]


def mmr(q, docs, k, lam=0.6, pool=10):
    """Pick k docs. Each step maximizes:
        lam * sim(query, doc)  -  (1 - lam) * max sim(doc, already picked)
    lam=1.0 -> plain top-k.  lam=0.0 -> pure diversity."""
    if not 0.0 <= lam <= 1.0:
        raise ValueError("lam must be between 0 and 1")
    candidates = top_k(q, docs, pool)          # only consider relevant docs
    rel = {i: cosine(q, docs[i]) for i in candidates}
    picked = []
    while candidates and len(picked) < k:
        def score(i):
            redundancy = max((cosine(docs[i], docs[j]) for j in picked), default=0.0)
            return lam * rel[i] - (1 - lam) * redundancy
        best = max(candidates, key=lambda i: (score(i), -i))
        picked.append(best)
        candidates.remove(best)
    return picked


def collapse_duplicates(order, docs, threshold=0.6):
    """Group near-duplicates (e.g. same wire story). Returns [(kept, [dupes])]."""
    groups = []
    for i in order:
        for g in groups:
            if cosine(docs[i], docs[g[0]]) >= threshold:
                g[1].append(i)
                break
        else:
            groups.append((i, []))
    return groups
