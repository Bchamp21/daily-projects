"""LLM classifier (Ollama) with dynamic few-shot, label validation + 1 retry, baseline fallback."""
import json
import os
import re
import urllib.request

from baseline import LABELS, Baseline
from fewshot import FewShotSelector, build_prompt

NEEDS_REVIEW = "needs_review"


def ollama_generate(prompt, timeout=20):
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    if not host.startswith("http"):
        host = "http://" + host
    body = json.dumps({"model": os.environ.get("OLLAMA_MODEL", "llama3.2"), "prompt": prompt,
                       "stream": False, "options": {"temperature": 0}}).encode()
    req = urllib.request.Request(host + "/api/generate", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["response"]


def parse_label(raw):
    """Return (label, confidence|None) or None if the output is not a valid label."""
    m = re.search(r"\{.*?\}", raw or "", re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            lab = str(d.get("label", "")).strip().lower()
            conf = d.get("confidence")
            conf = float(conf) if isinstance(conf, (int, float)) and 0 <= conf <= 1 else None
            if lab in LABELS:
                return lab, conf
        except (ValueError, AttributeError):
            pass
    words = set(re.findall(r"[a-z]+", (raw or "").lower())) & set(LABELS)
    return (words.pop(), None) if len(words) == 1 else None


class SentimentClassifier:
    def __init__(self, train, llm=ollama_generate, k=4):
        self.baseline = Baseline(train)
        self.selector = FewShotSelector(train)
        self.llm, self.k = llm, k
        self.llm_up = llm is not None

    def classify(self, text):
        """-> dict(label, confidence, source). Confidence blends LLM self-report with
        agreement among the k retrieved examples and the baseline."""
        b_lab, b_conf = self.baseline.predict(text)
        if not self.llm_up:
            return {"label": b_lab, "confidence": b_conf, "source": "baseline"}
        examples = self.selector.select(text, self.k)
        prompt = build_prompt(text, examples)
        parsed = None
        for attempt in range(2):                       # first try + one retry
            try:
                parsed = parse_label(self.llm(prompt))
            except OSError:                            # unreachable / timeout -> stop using LLM
                self.llm_up = False
                return {"label": b_lab, "confidence": b_conf, "source": "baseline"}
            if parsed:
                break
            prompt += '\nYour last answer was invalid. Reply with JSON only, e.g. {"label": "neutral", "confidence": 0.7}'
        if not parsed:
            return {"label": b_lab, "confidence": b_conf, "source": "baseline(bad_llm_output)"}
        lab, self_conf = parsed
        vote = sum(1 for _, l in examples if l == lab) / len(examples)
        agree = 1.0 if lab == b_lab else 0.0
        conf = 0.4 * (self_conf if self_conf is not None else 0.6) + 0.3 * vote + 0.3 * agree
        return {"label": lab, "confidence": round(conf, 4), "source": "llm"}


def gate(pred, threshold):
    """Abstain gate: below threshold -> needs_review."""
    return pred["label"] if pred["confidence"] >= threshold else NEEDS_REVIEW
