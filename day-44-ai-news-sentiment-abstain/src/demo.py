import json
import os

from classifier import SentimentClassifier, gate, ollama_generate, NEEDS_REVIEW
from metrics import accuracy, per_class, confusion, coverage_table, pick_threshold
from baseline import LABELS

HERE = os.path.dirname(os.path.abspath(__file__))
THRESHOLDS = [0.0, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]
TARGET = float(os.environ.get("TARGET_ACC", "0.95"))


def load():
    with open(os.path.join(HERE, "..", "data", "headlines.json")) as f:
        d = json.load(f)
    return [tuple(x) for x in d["train"]], [tuple(x) for x in d["test"]]


def ollama_reachable():
    try:
        ollama_generate("Reply with: ok", timeout=3)
        return True
    except Exception:
        return False


def report(train, test, llm):
    clf = SentimentClassifier(train, llm=llm)
    preds = [clf.classify(t) for t, _ in test]
    gold = [g for _, g in test]
    labs = [p["label"] for p in preds]
    out = [f"train={len(train)} test={len(test)} source={sorted({p['source'] for p in preds})}",
           f"Accuracy (no gate): {accuracy(gold, labs):.1%}", "", "| class | precision | recall |", "|---|---|---|"]
    for c, (p, r) in per_class(gold, labs).items():
        out.append(f"| {c} | {p:.2f} | {r:.2f} |")
    cm = confusion(gold, labs)
    out += ["", "Confusion (rows=gold, cols=pred): " + " ".join(LABELS)]
    out += [f"  {g:<9} " + " ".join(f"{cm[g][p]:>3}" for p in LABELS) for g in LABELS]
    rows = coverage_table(gold, preds, THRESHOLDS)
    out += ["", "| threshold | coverage | accuracy (answered) | answered |", "|---|---|---|---|"]
    for t, cov, acc, n in rows:
        out.append(f"| {t:.2f} | {cov:.0%} | {'-' if acc is None else f'{acc:.1%}'} | {n} |")
    best = pick_threshold(rows, TARGET)
    if best:
        t = best[0]
        out.append(f"\nChosen threshold for target {TARGET:.0%}: {t:.2f} -> coverage {best[1]:.0%}, accuracy {best[2]:.1%}")
        out.append("needs_review: " + "; ".join(txt for (txt, _), p in zip(test, preds) if gate(p, t) == NEEDS_REVIEW))
    else:
        out.append(f"\nNo threshold reaches {TARGET:.0%}: send everything to review.")
    return "\n".join(out)


if __name__ == "__main__":
    train, test = load()
    up = ollama_reachable()
    print("Ollama:", "reachable -> LLM + dynamic few-shot" if up else "not reachable -> baseline fallback")
    print(report(train, test, ollama_generate if up else None))
