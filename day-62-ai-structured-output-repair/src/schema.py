"""Typed schema and validator for extracted earnings events."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

ALLOWED_EVENTS = ("earnings_beat", "earnings_miss", "guidance_update", "other")
ALLOWED_SENTIMENTS = ("bullish", "bearish", "neutral")
ALLOWED_GUIDANCE = ("raised", "lowered", "maintained", "unknown")
TICKER_RE = re.compile(r"^[A-Z]{1,5}$")


@dataclass(frozen=True)
class EarningsEvent:
    ticker: str
    event_type: str
    sentiment: str
    revenue_b: float | None
    guidance: str
    confidence: float


def validate_event(data: Any) -> tuple[EarningsEvent | None, list[str]]:
    """Validate a parsed dict against EarningsEvent rules.

    Returns (event, []) if valid, or (None, [errors...]) collecting all errors at once.
    """
    if not isinstance(data, dict):
        return None, ["root value must be a JSON object"]

    errors: list[str] = []

    # 1. ticker: required uppercase 1-5 letters
    ticker = data.get("ticker")
    if not isinstance(ticker, str) or not TICKER_RE.match(ticker):
        errors.append("ticker must be 1-5 uppercase letters (e.g. 'AAPL')")

    # 2. event_type: required enum
    event_type = data.get("event_type")
    if event_type not in ALLOWED_EVENTS:
        errors.append(f"event_type must be one of {list(ALLOWED_EVENTS)}")

    # 3. sentiment: required enum
    sentiment = data.get("sentiment")
    if sentiment not in ALLOWED_SENTIMENTS:
        errors.append(f"sentiment must be one of {list(ALLOWED_SENTIMENTS)}")

    # 4. revenue_b: optional positive number (or None)
    revenue_b = data.get("revenue_b")
    if revenue_b is not None:
        if isinstance(revenue_b, bool) or not isinstance(revenue_b, (int, float)):
            errors.append("revenue_b must be a number in billions or null")
        elif revenue_b < 0 or revenue_b > 1000:
            errors.append("revenue_b must be between 0 and 1000")

    # 5. guidance: required enum
    guidance = data.get("guidance")
    if guidance not in ALLOWED_GUIDANCE:
        errors.append(f"guidance must be one of {list(ALLOWED_GUIDANCE)}")

    # 6. confidence: required float in [0.0, 1.0]
    confidence = data.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        errors.append("confidence must be a number between 0.0 and 1.0")
    elif not (0.0 <= float(confidence) <= 1.0):
        errors.append("confidence must be between 0.0 and 1.0")

    if errors:
        return None, errors

    return (
        EarningsEvent(
            ticker=ticker,
            event_type=event_type,
            sentiment=sentiment,
            revenue_b=float(revenue_b) if revenue_b is not None else None,
            guidance=guidance,
            confidence=float(confidence),
        ),
        [],
    )
