"""Accuracy, per-class P/R, confusion matrix, coverage-vs-accuracy, threshold pick."""
from baseline import LABELS


def confusion(gold, pred):
    m = {g: {p: 0 for p in LABELS} for g in LABELS}
    for g, p in zip(gold, pred):
        m[g][p] += 1
    return m


def per_class(gold, pred):
    out = {}
    for c in LABELS:
        tp = sum(g == p == c for g, p in zip(gold, pred))
        pp = sum(p == c for p in pred)
        gp = sum(g == c for g in gold)
        out[c] = (tp / pp if pp else 0.0, tp / gp if gp else 0.0)
    return out


def accuracy(gold, pred):
    return sum(g == p for g, p in zip(gold, pred)) / len(gold) if gold else 0.0


def coverage_table(gold, preds, thresholds):
    """preds: list of dicts with label/confidence. -> [(t, coverage, accuracy_on_answered, n_answered)]"""
    rows = []
    for t in thresholds:
        kept = [(g, p["label"]) for g, p in zip(gold, preds) if p["confidence"] >= t]
        cov = len(kept) / len(gold)
        acc = accuracy([g for g, _ in kept], [p for _, p in kept]) if kept else None
        rows.append((t, cov, acc, len(kept)))
    return rows


def pick_threshold(rows, target):
    """Lowest threshold whose answered-accuracy meets target (max coverage). None if impossible."""
    ok = [r for r in sorted(rows) if r[2] is not None and r[2] >= target]
    return ok[0] if ok else None
