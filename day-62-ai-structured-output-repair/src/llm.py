"""LLM adapters: Ollama, Groq (via env vars), or deterministic offline fallback."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Callable

LLMFn = Callable[[str], str]

TICKER_PAT = re.compile(r"\b([A-Z]{2,5})\b")
REV_PAT = re.compile(r"\$(\d+(?:\.\d+)?)\s*B\b", re.IGNORECASE)


def call_ollama(prompt: str, host: str, model: str, timeout: int = 30) -> str:
    url = f"{host.rstrip('/')}/api/generate"
    payload = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return str(body.get("response", ""))


def call_groq(prompt: str, api_key: str, model: str = "llama-3.1-8b-instant", timeout: int = 30) -> str:
    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = json.dumps(
        {
            "model": model,
            "temperature": 0,
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return str(body["choices"][0]["message"]["content"])


def rule_based_fallback(prompt: str) -> str:
    """Offline extractor used when neither OLLAMA_HOST nor GROQ_API_KEY is set."""
    note_match = re.search(r"NOTE:\s*(.+)", prompt)
    note = note_match.group(1) if note_match else prompt
    lower = note.lower()

    skip = {"NOTE", "JSON", "Q1", "Q2", "Q3", "Q4"}
    ticker = "UNK"
    for m in TICKER_PAT.findall(note):
        if m not in skip:
            ticker = m
            break

    rev_match = REV_PAT.search(note)
    revenue_b = float(rev_match.group(1)) if rev_match else None

    if "beat" in lower or "strong" in lower:
        event_type, sentiment = "earnings_beat", "bullish"
    elif "fell" in lower or "miss" in lower or "cut" in lower:
        event_type, sentiment = "earnings_miss", "bearish"
    else:
        event_type, sentiment = "guidance_update", "neutral"

    if "raised" in lower:
        guidance = "raised"
    elif "cut" in lower or "lowered" in lower:
        guidance = "lowered"
    elif "unchanged" in lower or "maintained" in lower:
        guidance = "maintained"
    else:
        guidance = "unknown"

    return json.dumps(
        {
            "ticker": ticker,
            "event_type": event_type,
            "sentiment": sentiment,
            "revenue_b": revenue_b,
            "guidance": guidance,
            "confidence": 0.85,
        }
    )


def get_default_llm() -> tuple[LLMFn, str]:
    """Pick Ollama, Groq, or offline rule fallback based on env vars."""
    ollama_host = os.environ.get("OLLAMA_HOST")
    if ollama_host:
        model = os.environ.get("OLLAMA_MODEL", "llama3.2")
        return (lambda prompt: call_ollama(prompt, ollama_host, model)), f"ollama:{model}"

    groq_key = os.environ.get("GROQ_API_KEY")
    if groq_key:
        model = os.environ.get("GROQ_MODEL", "llama-3.1-8b-instant")
        return (lambda prompt: call_groq(prompt, groq_key, model)), f"groq:{model}"

    return rule_based_fallback, "offline-fallback"
