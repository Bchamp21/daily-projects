"""Precision/recall of flagging the planted wrong numbers."""
import json
from pathlib import Path

from .checker import check, naive_check

DATA = Path(__file__).resolve().parent.parent / "data"


def load():
    return (json.loads((DATA / "filings.json").read_text()),
            json.loads((DATA / "eval.json").read_text()))


def score(fn) -> dict:
    docs, cases = load()
    tp = fp = fn_ = 0
    for c in cases:
        flagged = {f.raw for f in fn(c["summary"], docs[c["doc"]]) if f.status == "UNSUPPORTED"}
        bad = set(c["bad"])
        tp += len(flagged & bad)
        fp += len(flagged - bad)
        fn_ += len(bad - flagged)
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn_) if tp + fn_ else 1.0
    return {"precision": round(p, 2), "recall": round(r, 2), "tp": tp, "fp": fp, "fn": fn_}


def run() -> dict:
    return {"naive_exact_text": score(naive_check), "faithfulness_checker": score(check)}
