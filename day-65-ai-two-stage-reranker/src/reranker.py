"""Stage 2: Precision cross-scorer + optional Ollama/Groq listwise LLM reranker."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from .retriever import Candidate, tokenize

TICKER_RE = re.compile(r"\b[A-Z]{1,5}\b")


@dataclass(frozen=True)
class RerankedResult:
    doc_id: str
    ticker: str
    title: str
    text: str
    stage1_rank: int
    stage1_score: float
    stage2_rank: int
    stage2_score: float
    rank_delta: int  # positive means moved UP after reranking
    signals: dict[str, float]
    backend: str


def _min_span_proximity(query_tokens: list[str], doc_tokens: list[str]) -> float:
    """Return 0..1 score for how tightly matched query terms appear together."""
    unique_q = list(dict.fromkeys(query_tokens))
    positions: dict[str, list[int]] = {t: [] for t in unique_q}
    for idx, tok in enumerate(doc_tokens):
        if tok in positions:
            positions[tok].append(idx)

    present = [t for t in unique_q if positions[t]]
    if len(present) < 2:
        return 0.5 if len(present) == 1 else 0.0

    occ = sorted((pos, term) for term in present for pos in positions[term])
    needed = len(present)
    counts: dict[str, int] = {}
    have = 0
    left = 0
    best_span = len(doc_tokens)

    for right, (r_pos, r_term) in enumerate(occ):
        counts[r_term] = counts.get(r_term, 0) + 1
        if counts[r_term] == 1:
            have += 1
        while have == needed:
            l_pos, l_term = occ[left]
            span = r_pos - l_pos + 1
            if span < best_span:
                best_span = span
            counts[l_term] -= 1
            if counts[l_term] == 0:
                have -= 1
            left += 1

    # Tightest possible span equals needed; score decays as span grows
    return round(min(1.0, needed / max(best_span, needed)), 4)


def _bigram_overlap(query_tokens: list[str], doc_tokens: list[str]) -> float:
    if len(query_tokens) < 2 or len(doc_tokens) < 2:
        return 0.0
    q_bigrams = set(zip(query_tokens, query_tokens[1:]))
    d_bigrams = set(zip(doc_tokens, doc_tokens[1:]))
    return round(len(q_bigrams & d_bigrams) / len(q_bigrams), 4)


def _subject_ticker_match(query: str, doc_ticker: str, doc_title: str) -> float:
    """Check if the ticker asked about is the actual subject of the article."""
    tickers_in_query = set(TICKER_RE.findall(query))
    if not tickers_in_query:
        return 0.5
    if doc_ticker.upper() in tickers_in_query:
        first_word = doc_title.split()[0].strip(":,.") if doc_title.split() else ""
        return 1.0 if first_word.upper() == doc_ticker.upper() else 0.85
    return 0.0


def score_cross_features(query: str, cand: Candidate) -> tuple[float, dict[str, float]]:
    """Deterministic cross-encoder-style feature scorer over (query, candidate)."""
    q_tokens = tokenize(query)
    full_tokens = tokenize(f"{cand.doc.title} {cand.doc.text}")
    title_tokens = tokenize(cand.doc.title)

    unique_q = set(q_tokens)
    coverage = len(unique_q & set(full_tokens)) / max(len(unique_q), 1)
    title_cov = len(unique_q & set(title_tokens)) / max(len(unique_q), 1)
    proximity = _min_span_proximity(q_tokens, full_tokens)
    bigram = _bigram_overlap(q_tokens, full_tokens)
    subject = _subject_ticker_match(query, cand.doc.ticker, cand.doc.title)

    score = (
        0.35 * subject
        + 0.20 * title_cov
        + 0.15 * bigram
        + 0.15 * proximity
        + 0.10 * coverage
        + 0.05 * cand.stage1_score
    )
    signals = {
        "subject": round(subject, 3),
        "title_cov": round(title_cov, 3),
        "bigram": round(bigram, 3),
        "proximity": round(proximity, 3),
        "coverage": round(coverage, 3),
    }
    return round(score, 4), signals


def parse_llm_ranking(raw_text: str, valid_ids: list[str]) -> list[str] | None:
    """Parse a JSON list of doc IDs from LLM output; return None if invalid."""
    match = re.search(r"\[[^\]]*\]", raw_text, re.DOTALL)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, list) or not all(isinstance(x, str) for x in parsed):
        return None
    valid_set = set(valid_ids)
    seen: set[str] = set()
    cleaned: list[str] = []
    for doc_id in parsed:
        if doc_id in valid_set and doc_id not in seen:
            cleaned.append(doc_id)
            seen.add(doc_id)
    if not cleaned:
        return None
    for doc_id in valid_ids:
        if doc_id not in seen:
            cleaned.append(doc_id)
    return cleaned


def _call_llm_rerank(query: str, candidates: list[Candidate]) -> tuple[list[str] | None, str]:
    """Optional Ollama or Groq listwise reranker via env vars; never commits keys."""
    ollama_host = os.environ.get("OLLAMA_HOST", "").strip()
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not ollama_host and not groq_key:
        return None, "offline"

    valid_ids = [c.doc.id for c in candidates]
    lines = [f"- {c.doc.id} [{c.doc.ticker}]: {c.doc.title} — {c.doc.text}" for c in candidates]
    prompt = (
        "Rank these news snippets from MOST to LEAST relevant to the query. "
        "Prefer articles where the queried company is the primary subject, not a passing mention. "
        'Return ONLY a JSON array of document IDs, e.g. ["d01", "d02"].\n\n'
        f"Query: {query}\n\nCandidates:\n" + "\n".join(lines)
    )

    try:
        if ollama_host:
            model = os.environ.get("OLLAMA_MODEL", "llama3.2")
            req = urllib.request.Request(
                f"{ollama_host.rstrip('/')}/api/generate",
                data=json.dumps({"model": model, "prompt": prompt, "stream": False}).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = json.loads(resp.read().decode())
            return parse_llm_ranking(body.get("response", ""), valid_ids), f"ollama:{model}"

        model = os.environ.get("GROQ_MODEL", "llama-3.1-8b-instant")
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps({
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
            }).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {groq_key}",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode())
        text = body["choices"][0]["message"]["content"]
        return parse_llm_ranking(text, valid_ids), f"groq:{model}"
    except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError):
        return None, "offline-fallback"


def rerank(
    query: str,
    candidates: list[Candidate],
    top_k: int = 3,
    use_llm: bool = True,
) -> list[RerankedResult]:
    """Rerank Stage 1 candidates using optional LLM or deterministic cross-features."""
    if not candidates:
        return []

    scored_map: dict[str, tuple[Candidate, float, dict[str, float]]] = {}
    for cand in candidates:
        s2_score, signals = score_cross_features(query, cand)
        scored_map[cand.doc.id] = (cand, s2_score, signals)

    llm_order: list[str] | None = None
    backend = "cross-features"
    if use_llm:
        llm_order, llm_backend = _call_llm_rerank(query, candidates)
        if llm_order is not None:
            backend = llm_backend
        elif llm_backend == "offline-fallback":
            backend = "cross-features (llm-fallback)"

    if llm_order is not None:
        ordered_ids = llm_order
    else:
        ordered_ids = [
            doc_id
            for doc_id, _ in sorted(
                scored_map.items(),
                key=lambda item: (-item[1][1], item[1][0].stage1_rank),
            )
        ]

    results: list[RerankedResult] = []
    for idx, doc_id in enumerate(ordered_ids[:top_k]):
        cand, s2_score, signals = scored_map[doc_id]
        s2_rank = idx + 1
        results.append(
            RerankedResult(
                doc_id=cand.doc.id,
                ticker=cand.doc.ticker,
                title=cand.doc.title,
                text=cand.doc.text,
                stage1_rank=cand.stage1_rank,
                stage1_score=cand.stage1_score,
                stage2_rank=s2_rank,
                stage2_score=s2_score,
                rank_delta=cand.stage1_rank - s2_rank,
                signals=signals,
                backend=backend,
            )
        )
    return results
