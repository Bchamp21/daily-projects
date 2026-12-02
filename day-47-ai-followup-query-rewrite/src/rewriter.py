"""Turn a follow-up question into a standalone search query.

RuleRewriter: tracks the last company and topic seen in the chat.
  - no company in the question  -> carry the last company
  - no topic in the question     -> carry the last topic (for "what about X?")
OllamaRewriter: asks a local LLM, validates the output, falls back to rules.
"""
import json
import os
import re
import urllib.request

COMPANIES = {
    "AAPL": ["apple", "aapl"],
    "MSFT": ["microsoft", "msft"],
    "NVDA": ["nvidia", "nvda"],
    "TSLA": ["tesla", "tsla"],
}
NAMES = {"AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "Nvidia", "TSLA": "Tesla"}
TOPICS = {
    "earnings": ["earnings", "results", "quarter", "quarterly", "revenue"],
    "dividend": ["dividend", "dividends", "payout", "buyback"],
    "ceo": ["ceo", "chief executive", "boss"],
    "lawsuit": ["lawsuit", "sued", "suit", "antitrust", "legal"],
}


def find_company(text):
    t = text.lower()
    for tick, aliases in COMPANIES.items():
        if any(re.search(rf"\b{a}\b", t) for a in aliases):
            return tick
    return None


def find_topic(text):
    t = text.lower()
    for topic, words in TOPICS.items():
        if any(re.search(rf"\b{w}\b", t) for w in words):
            return topic
    return None


class RuleRewriter:
    def __init__(self):
        self.company = None
        self.topic = None

    def rewrite(self, question):
        company = find_company(question)
        topic = find_topic(question)
        query = question.strip()
        if company is None and self.company:
            query += f" {NAMES[self.company]} {self.company}"   # name + ticker = stronger match
        if topic is None and self.topic:
            query += f" {self.topic}"
        elif topic and not re.search(rf"\b{topic}\b", question.lower()):
            query += f" {topic}"                             # "chief executive" -> add "ceo"
        self.company = company or self.company
        self.topic = topic or self.topic
        return query


PROMPT = """Rewrite the LAST question so it makes sense on its own.
Use the chat history to fill in the company and topic. Reply with the question only.

History:
{history}
Last question: {question}
Standalone question:"""


def valid_rewrite(text, expected_company):
    """Reject empty, rambling, or wrong-company LLM output."""
    if not text or len(text) > 200 or "\n" in text.strip():
        return False
    return expected_company is None or find_company(text) == expected_company


class OllamaRewriter:
    """LLM rewrite with a safety net: if Ollama is down or the answer fails checks, use rules."""

    def __init__(self, model=None, url=None, call=None):
        self.model = model or os.environ.get("OLLAMA_MODEL", "llama3.2")
        self.url = url or os.environ.get("OLLAMA_URL", "http://localhost:11434")
        self.call = call or self._ollama
        self.rules = RuleRewriter()
        self.history = []
        self.used_fallback = 0

    def _ollama(self, prompt):
        body = json.dumps({"model": self.model, "prompt": prompt, "stream": False,
                           "options": {"temperature": 0}}).encode()
        req = urllib.request.Request(self.url + "/api/generate", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())["response"]

    def rewrite(self, question):
        rule_q = self.rules.rewrite(question)          # always run: keeps company/topic state
        prompt = PROMPT.format(history="\n".join(self.history) or "(none)", question=question)
        self.history.append(f"User: {question}")
        try:
            out = self.call(prompt).strip().strip('"')
        except Exception:
            out = ""
        if valid_rewrite(out, self.rules.company):
            return out
        self.used_fallback += 1
        return rule_q
