"""Split a multi-company question into one sub-question per ticker.

LLM (optional) proposes sub-questions; a validator checks them; rules are the fallback.
"""
import json
import os
import re
import urllib.request

from .retriever import TICKERS, tokenize

FILLER = {"guide", "tell", "me", "show"}


def find_tickers(question):
    seen = []
    for t in tokenize(question):
        if t.upper() in TICKERS and t.upper() not in seen:
            seen.append(t.upper())
    return seen


def topic_words(text):
    return [w for w in tokenize(text) if w.upper() not in TICKERS and w not in FILLER]


def rule_decompose(question):
    tickers = find_tickers(question)
    if len(tickers) <= 1:
        return [question.strip()]
    topic = " ".join(topic_words(question))
    return [f"{t} {topic}".strip() for t in tickers]


def validate(raw, question):
    """Return (subqueries, '') if the LLM output is safe to use, else (None, reason)."""
    text = re.sub(r"^\s*```(json)?|```\s*$", "", str(raw).strip()).strip()
    try:
        subs = json.loads(text)
    except ValueError:
        return None, "not JSON"
    if not isinstance(subs, list) or not 1 <= len(subs) <= 4 or not all(isinstance(s, str) and s.strip() for s in subs):
        return None, "need a JSON list of 1-4 strings"
    want = set(find_tickers(question))
    got = set()
    for s in subs:
        ts = find_tickers(s)
        if len(ts) != 1:
            return None, f"sub-question must name exactly one company: {s!r}"
        if len(s) > 150:
            return None, "sub-question too long"
        got.add(ts[0])
    if got != want:
        return None, f"tickers {sorted(got)} != question tickers {sorted(want)}"
    return [s.strip() for s in subs], ""


def ollama_llm(host=None, model=None, timeout=20):
    host = host or os.environ.get("OLLAMA_HOST")
    model = model or os.environ.get("OLLAMA_MODEL", "llama3.2")
    if not host:
        return None

    def call(question):
        prompt = (
            "Split this stock question into one search query per company. "
            "Reply ONLY with a JSON list of strings, one company per string.\n"
            f"Question: {question}"
        )
        body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
        req = urllib.request.Request(host.rstrip("/") + "/api/generate", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())["response"]

    return call


def decompose(question, llm=None):
    tickers = find_tickers(question)
    if len(tickers) <= 1:
        return {"subqueries": [question.strip()], "source": "single", "reason": "0-1 companies"}
    reason = "no LLM set"
    if llm:
        try:
            subs, reason = validate(llm(question), question)
            if subs:
                return {"subqueries": subs, "source": "llm", "reason": "validated"}
        except Exception as e:  # network down, bad JSON from server, timeout
            reason = f"LLM error: {e}"
    return {"subqueries": rule_decompose(question), "source": "rule", "reason": reason}
