"""Day 71 AI: find near-duplicate news stories with MinHash + LSH.

Cheap filter first (MinHash buckets), exact check second (Jaccard),
and an optional local LLM only for the few borderline pairs.
"""
import argparse
import hashlib
import json
import random
import re
import sys
import urllib.request
from collections import defaultdict
from itertools import combinations

PRIME = (1 << 61) - 1

# story = the true event, used only by --eval
SAMPLE = [
    {"id": "a1", "published": "2026-12-28T09:00", "story": "acme_beat",
     "text": "Acme Corp beat quarterly earnings estimates on strong cloud sales, and shares rose 6% in early trading on Tuesday."},
    {"id": "a2", "published": "2026-12-28T09:20", "story": "acme_beat",
     "text": "Acme Corp beat quarterly earnings estimates on strong cloud sales, shares rose 6% in early trading on Tuesday."},
    {"id": "a3", "published": "2026-12-28T10:05", "story": "acme_beat",
     "text": "UPDATE: Acme Corp beat quarterly earnings estimates on strong cloud sales, and shares rose 6% in early trading on Tuesday, analysts said."},
    {"id": "b1", "published": "2026-12-28T11:00", "story": "globex_cut",
     "text": "Globex cut its full-year revenue guidance after weak demand in Europe, sending the stock down 9% on Wednesday."},
    {"id": "b2", "published": "2026-12-28T11:30", "story": "globex_cut",
     "text": "Globex cut its full-year revenue guidance after weak demand in Europe, sending the stock down 9%."},
    {"id": "c1", "published": "2026-12-28T12:00", "story": "initech_buyback",
     "text": "Initech announced a $2 billion share buyback and raised its quarterly dividend by 10 percent."},
    {"id": "d1", "published": "2026-12-28T12:30", "story": "acme_miss",
     "text": "Acme Corp missed quarterly earnings estimates on weak cloud sales, and shares fell 6% in early trading on Tuesday."},
    {"id": "e1", "published": "2026-12-28T13:00", "story": "umbrella_fda",
     "text": "Umbrella Health won FDA approval for its new diabetes drug, the company said on Monday."},
    {"id": "e2", "published": "2026-12-28T13:40", "story": "umbrella_fda",
     "text": "The company said on Monday that Umbrella Health won FDA approval for its new diabetes drug."},
    {"id": "f1", "published": "2026-12-28T14:00", "story": "stark_cfo",
     "text": "Stark Industries named a new chief financial officer, effective March 1."},
]


def shingles(text, k=3):
    """Overlapping k-word pieces. Numbers like 6% and $2 are kept."""
    words = re.findall(r"[a-z0-9$%]+", text.lower())
    if len(words) < k:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}


def jaccard(a, b):
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def make_hashers(n, seed=42):
    rnd = random.Random(seed)  # fixed seed = same result every run
    return [(rnd.randrange(1, PRIME), rnd.randrange(0, PRIME)) for _ in range(n)]


def base_hash(s):
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big")


def signature(shingle_set, hashers):
    """MinHash: for each hash function keep the smallest value."""
    xs = [base_hash(s) for s in shingle_set] or [0]
    return [min((a * x + b) % PRIME for x in xs) for a, b in hashers]


def lsh_candidates(sigs, bands, rows):
    """Docs that match on every value of at least one band share a bucket."""
    buckets = defaultdict(list)
    for doc_id, sig in sigs.items():
        for band in range(bands):
            buckets[(band, tuple(sig[band * rows:(band + 1) * rows]))].append(doc_id)
    pairs = set()
    for ids in buckets.values():
        pairs.update(combinations(sorted(ids), 2))
    return pairs


def find_pairs(docs, dup=0.5, borderline=0.25, bands=32, rows=2, judge=None):
    """Return (duplicate pairs, number of candidate pairs checked)."""
    ids = [d["id"] for d in docs]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate ids in input")
    text = {d["id"]: d["text"] for d in docs}
    sh = {i: shingles(t) for i, t in text.items()}
    hashers = make_hashers(bands * rows)
    sigs = {i: signature(s, hashers) for i, s in sh.items()}
    cands = lsh_candidates(sigs, bands, rows)
    pairs = []
    for a, b in sorted(cands):
        j = round(jaccard(sh[a], sh[b]), 2)
        if j >= dup:
            pairs.append({"a": a, "b": b, "jaccard": j, "by": "minhash"})
        elif j >= borderline and judge and judge(text[a], text[b]):
            pairs.append({"a": a, "b": b, "jaccard": j, "by": "llm"})
    return pairs, len(cands)


def clusters(docs, pairs):
    """Union-find. The earliest article in a group is the one we keep."""
    parent = {d["id"]: d["id"] for d in docs}

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in pairs:
        parent[root(p["a"])] = root(p["b"])
    groups = defaultdict(list)
    for d in docs:
        groups[root(d["id"])].append(d)
    out = []
    for members in groups.values():
        members.sort(key=lambda d: (d["published"], d["id"]))
        out.append({"keep": members[0]["id"], "drop": [m["id"] for m in members[1:]]})
    return sorted(out, key=lambda g: g["keep"])


def ollama_judge(model="llama3.2", url="http://localhost:11434/api/generate"):
    def judge(a, b):
        prompt = ("Do these two news snippets report the SAME event with the SAME facts? "
                  "Answer only yes or no.\nA: " + a + "\nB: " + b)
        body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
        req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                answer = json.loads(r.read())["response"]
        except Exception:
            return False  # fail closed: if unsure, keep both articles
        return answer.strip().lower().startswith("yes")
    return judge


def true_pairs(docs):
    return {tuple(sorted((x["id"], y["id"]))) for x, y in combinations(docs, 2)
            if x["story"] == y["story"]}


def score(found, truth):
    tp = len(found & truth)
    precision = tp / len(found) if found else 1.0
    recall = tp / len(truth) if truth else 1.0
    return round(precision, 2), round(recall, 2)


def naive_pairs(docs):
    norm = {d["id"]: " ".join(re.findall(r"[a-z0-9$%]+", d["text"].lower())) for d in docs}
    return {tuple(sorted((a, b))) for a, b in combinations(norm, 2) if norm[a] == norm[b]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Find near-duplicate news")
    ap.add_argument("--file", help="JSON Lines file: id, published, text per line")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--ollama", action="store_true", help="ask a local LLM about borderline pairs")
    ap.add_argument("--eval", action="store_true", help="score naive vs MinHash on the sample")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        if args.file:
            with open(args.file) as f:
                docs = [json.loads(line) for line in f if line.strip()]
        else:
            docs = SAMPLE
        judge = ollama_judge() if args.ollama else None
        pairs, n_cand = find_pairs(docs, dup=args.threshold, judge=judge)
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    if args.eval:
        truth = true_pairs(docs)
        found = {(p["a"], p["b"]) for p in pairs}
        print("naive exact match  precision=%.2f recall=%.2f" % score(naive_pairs(docs), truth))
        print("minhash + jaccard  precision=%.2f recall=%.2f" % score(found, truth))
        return 0

    groups = clusters(docs, pairs)
    if args.json:
        print(json.dumps({"pairs": pairs, "groups": groups}, indent=2))
        return 0
    total = len(docs) * (len(docs) - 1) // 2
    print(f"{len(docs)} articles, checked {n_cand} of {total} pairs")
    for p in pairs:
        print(f"  dup  {p['a']} ~ {p['b']}  jaccard={p['jaccard']}  by={p['by']}")
    kept = [g["keep"] for g in groups]
    print(f"keep {len(kept)}: {', '.join(kept)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
