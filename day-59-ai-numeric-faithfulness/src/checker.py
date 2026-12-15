"""Check every number in a summary against the source document.

SUPPORTED   - a source number of the same kind, within rounding
DERIVED     - computable from two source numbers: % growth, $ difference,
              or percentage-point gap between two percents
UNSUPPORTED - none of the above -> likely hallucinated
"""
import re
from dataclasses import dataclass
from itertools import permutations

from .numbers import Qty, extract


@dataclass
class Finding:
    raw: str
    status: str
    evidence: str


def _close(q: Qty, v: float) -> bool:
    return abs(abs(v) - q.value) <= q.tol + 1e-9 * max(1.0, q.value)


def _derived(src: list[Qty]):
    """(kind, value, explanation) for every pairwise derivation."""
    amts = [s for s in src if s.kind == "amt"]
    pcts = [s for s in src if s.kind == "pct"]
    for a, b in permutations(amts, 2):
        if a.value:
            yield "pct", (b.value - a.value) / a.value * 100, f"growth {a.raw} -> {b.raw}"
        if b.value > a.value:
            yield "amt", b.value - a.value, f"{b.raw} - {a.raw}"
    for a, b in permutations(pcts, 2):
        if a.value > b.value:
            yield "pp", a.value - b.value, f"{a.raw} - {b.raw}"


def check(summary: str, source: str) -> list[Finding]:
    src = extract(source)
    derived = list(_derived(src))
    findings = []
    for q in extract(summary):
        hit = next((s for s in src if s.kind == q.kind and _close(q, s.value)), None)
        if hit:
            findings.append(Finding(q.raw, "SUPPORTED", f"source says {hit.raw}"))
            continue
        d = next((d for d in derived if d[0] == q.kind and _close(q, d[1])), None)
        if d:
            findings.append(Finding(q.raw, "DERIVED", f"{d[2]} = {d[1]:,.4g}"))
        else:
            findings.append(Finding(q.raw, "UNSUPPORTED", "no source number or derivation matches"))
    return findings


def naive_check(summary: str, source: str) -> list[Finding]:
    """Baseline: a number is OK only if its exact text appears in the source."""
    return [Finding(q.raw, "SUPPORTED" if q.raw in source else "UNSUPPORTED", "exact text")
            for q in extract(summary)]


def repair(summary: str, source: str) -> str:
    """Drop sentences that contain any unsupported number."""
    sentences = re.split(r"(?<=[.!?])\s+", summary.strip())
    keep = [s for s in sentences
            if all(f.status != "UNSUPPORTED" for f in check(s, source))]
    return " ".join(keep)
