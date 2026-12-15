"""Find numbers in text and normalise them to (kind, value, tolerance).

kind: 'amt' (money or counts), 'pct' (percent), 'pp' (percentage points).
tolerance = half of the last digit the writer showed, so "$85.8 billion"
covers 85.75B..85.85B (rounding is allowed, changing the number is not).
"""
import re
from dataclasses import dataclass

UNITS = {
    "percentage points": ("pp", 1), "percentage point": ("pp", 1),
    "basis points": ("pp", 0.01), "basis point": ("pp", 0.01), "bps": ("pp", 0.01),
    "points": ("pp", 1), "point": ("pp", 1), "pts": ("pp", 1), "pp": ("pp", 1),
    "percent": ("pct", 1), "%": ("pct", 1),
    "billion": ("amt", 1e9), "bn": ("amt", 1e9),
    "million": ("amt", 1e6), "mn": ("amt", 1e6),
    "thousand": ("amt", 1e3),
}
_unit_alt = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
NUM_RE = re.compile(
    r"(?<![\w.$])(?P<cur>\$)?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s*(?P<unit>" + _unit_alt + r")(?![a-z]))?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Qty:
    raw: str
    kind: str
    value: float
    tol: float


def extract(text: str) -> list[Qty]:
    out = []
    for m in NUM_RE.finditer(text):
        num, unit, cur = m.group("num"), (m.group("unit") or "").lower(), m.group("cur")
        base = float(num.replace(",", ""))
        if not unit and not cur and "," not in num and "." not in num and 1900 <= base <= 2100:
            continue  # a year, not a fact
        kind, mult = UNITS.get(unit, ("amt", 1))
        decimals = len(num.split(".")[1]) if "." in num else 0
        tol = 0.5 * 10 ** -decimals * mult
        out.append(Qty(m.group(0).strip(), kind, base * mult, tol))
    return out
