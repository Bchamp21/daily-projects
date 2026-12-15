"""Make a summary: Ollama if OLLAMA_HOST is set, else extractive fallback."""
import json
import os
import re
import urllib.request

from .numbers import extract


def extractive(source: str, n: int = 2) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", source.strip())
    return " ".join([s for s in sentences if extract(s)][:n])


def llm(source: str) -> str | None:
    host = os.environ.get("OLLAMA_HOST")
    if not host:
        return None
    body = json.dumps({
        "model": os.environ.get("OLLAMA_MODEL", "llama3.2"),
        "prompt": "Summarise in 2 sentences, keep the key numbers:\n" + source,
        "stream": False,
    }).encode()
    req = urllib.request.Request(host.rstrip("/") + "/api/generate", body,
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r).get("response", "").strip() or None
    except Exception:
        return None


def summarize(source: str) -> tuple[str, str]:
    text = llm(source)
    return (text, "ollama") if text else (extractive(source), "extractive")
