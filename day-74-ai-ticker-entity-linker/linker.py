"""Day 74 AI: link company names in news text to stock tickers.

Fast rules first. Words that can mean something else ("Apple", "Amazon",
"Meta", "Tesla") need proof from nearby words. An optional local LLM is
asked only when the rules can't decide. Any LLM error means "no link".
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass, asdict
from typing import Callable, Optional

ALIASES: dict[str, list[str]] = {
    "AAPL": ["Apple", "Apple Inc", "iPhone maker"],
    "MSFT": ["Microsoft"],
    "NVDA": ["Nvidia"],
    "AMZN": ["Amazon", "Amazon.com"],
    "GOOGL": ["Alphabet", "Google"],
    "META": ["Meta", "Meta Platforms", "Facebook"],
    "TSLA": ["Tesla"],
    "JPM": ["JPMorgan", "JPMorgan Chase", "JP Morgan"],
}
# One-word names that are also everyday words or people.
AMBIGUOUS = {"apple", "amazon", "meta", "tesla"}
FINANCE_CUES = {
    "shares", "stock", "stocks", "earnings", "revenue", "sales", "quarter",
    "quarterly", "analysts", "ceo", "investors", "guidance", "profit", "aws",
    "iphone", "ads", "nasdaq", "deliveries",
}
NEGATIVE_CUES = {"rainforest", "river", "pie", "juice", "tree", "nikola", "coil", "orchard"}
WINDOW = 6

TOKEN = re.compile(r"\$?[A-Za-z][A-Za-z0-9.&'\u2019-]*")


@dataclass
class Link:
    ticker: str
    surface: str
    start: int
    reason: str  # cashtag | symbol | name | name+cue | llm


def _norm(tok: str) -> str:
    tok = re.sub(r"['\u2019]s$", "", tok)  # Nvidia's -> Nvidia
    return tok.rstrip(".").lower()


# alias words (lowercased tuple) -> ticker
PHRASES = {tuple(_norm(w) for w in name.split()): t for t, names in ALIASES.items() for name in names}
MAX_LEN = max(len(p) for p in PHRASES)


def ollama_judge(sentence: str, surface: str, ticker: str) -> bool:
    """Ask a local model. Only an answer starting with 'yes' counts."""
    prompt = (f"Sentence: {sentence}\nDoes '{surface}' here mean the company with stock "
              f"ticker {ticker}? Answer only yes or no.")
    body = json.dumps({"model": os.environ.get("OLLAMA_MODEL", "llama3.2"),
                       "prompt": prompt, "stream": False}).encode()
    req = urllib.request.Request("http://localhost:11434/api/generate", body,
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["response"].strip().lower().startswith("yes")


def link(text: str, judge: Optional[Callable[[str, str, str], bool]] = None) -> list[Link]:
    toks = [(m.group(), m.start(), _norm(m.group())) for m in TOKEN.finditer(text)]
    out: list[Link] = []
    i = 0
    while i < len(toks):
        raw, start, low = toks[i]
        sym = raw.rstrip(".")
        if sym.startswith("$") and sym[1:].upper() in ALIASES:
            out.append(Link(sym[1:].upper(), sym, start, "cashtag")); i += 1; continue
        if sym in ALIASES:  # bare AAPL, must be upper case
            out.append(Link(sym, sym, start, "symbol")); i += 1; continue
        for n in range(min(MAX_LEN, len(toks) - i), 0, -1):  # longest name first
            key = tuple(t[2] for t in toks[i:i + n])
            if key not in PHRASES:
                continue
            ticker = PHRASES[key]
            surface = text[start:toks[i + n - 1][1] + len(toks[i + n - 1][0])]
            reason = _check(key, raw, toks, i, n, text, surface, ticker, judge)
            if reason:
                out.append(Link(ticker, surface, start, reason))
            i += n - 1
            break
        i += 1
    return out


def _check(key, raw, toks, i, n, text, surface, ticker, judge) -> Optional[str]:
    if not (n == 1 and key[0] in AMBIGUOUS):
        return "name"
    if not raw[0].isupper():          # "an apple", "meta discussion"
        return None
    near = {t[2] for t in toks[max(0, i - WINDOW): i + n + WINDOW]}
    if near & NEGATIVE_CUES:          # "Amazon rainforest", "Nikola Tesla"
        return None
    if near & FINANCE_CUES:           # "Apple shares"
        return "name+cue"
    if judge is None:                 # can't tell -> don't link
        return None
    try:
        return "llm" if judge(text, surface, ticker) else None
    except Exception:
        return None                   # fail closed


def tickers(text: str, judge=None) -> set[str]:
    return {l.ticker for l in link(text, judge)}


def naive_tickers(text: str) -> set[str]:
    """Baseline: any alias word anywhere, any case."""
    low = text.lower()
    return {t for t, names in ALIASES.items()
            for name in names + [t] if re.search(r"\b" + re.escape(name.lower()) + r"\b", low)}


GOLD = [
    ("Apple shares rose 3% after earnings.", {"AAPL"}),
    ("I ate an apple and a banana.", set()),
    ("The Amazon rainforest lost trees this year.", set()),
    ("Amazon stock fell after AWS revenue missed.", {"AMZN"}),
    ("Nvidia's chips power Microsoft data centers.", {"NVDA", "MSFT"}),
    ("$TSLA jumped while JP Morgan analysts cut targets.", {"TSLA", "JPM"}),
    ("Google parent Alphabet reported revenue growth.", {"GOOGL"}),
    ("This meta discussion is about meta-learning.", set()),
    ("Meta Platforms said Facebook ad prices climbed.", {"META"}),
    ("Apple Inc and Amazon.com both reported record quarter sales.", {"AAPL", "AMZN"}),
    ("Nikola Tesla invented the induction motor.", set()),
    ("Tesla deliveries beat forecasts and the stock jumped.", {"TSLA"}),
]


def score(fn) -> dict:
    tp = fp = fn_ = 0
    for text, gold in GOLD:
        got = fn(text)
        tp += len(got & gold); fp += len(got - gold); fn_ += len(gold - got)
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn_) if tp + fn_ else 1.0
    return {"precision": round(p, 2), "recall": round(r, 2), "false_links": fp}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Link company names in text to tickers.")
    ap.add_argument("text", nargs="?", help="sentence to tag (default: demo set)")
    ap.add_argument("--eval", action="store_true", help="compare with naive matching")
    ap.add_argument("--ollama", action="store_true", help="ask a local LLM on unclear names")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    judge = ollama_judge if a.ollama else None
    if a.eval:
        naive, ours = score(naive_tickers), score(lambda t: tickers(t, judge))
        print(f"naive : {naive}\nlinker: {ours}")
        return 0 if ours["precision"] >= 0.9 else 2
    texts = [a.text] if a.text else [t for t, _ in GOLD]
    for t in texts:
        links = link(t, judge)
        if a.json:
            print(json.dumps({"text": t, "links": [asdict(l) for l in links]}))
        else:
            tags = ", ".join(f"{l.surface}->{l.ticker} ({l.reason})" for l in links) or "-"
            print(f"{t}\n   {tags}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
