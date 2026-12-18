"""Clean and extract a JSON object from messy LLM text."""

from __future__ import annotations

import json
import re
from typing import Any

FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)
TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")


def _find_balanced_object(text: str) -> str | None:
    """Return the first balanced {...} substring, respecting quoted strings."""
    start = text.find("{")
    if start == -1:
        return None

    depth = 0
    in_string = False
    escape = False

    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]

    return None


def extract_json(raw_text: str) -> tuple[Any | None, str | None]:
    """Extract and parse a JSON object from raw LLM output.

    Steps:
      1. If wrapped in a markdown code fence, unwrap it.
      2. Locate the first balanced {...} object (drops chatty preamble/postscript).
      3. Strip trailing commas before } or ].
      4. Parse with json.loads.

    Returns (parsed_obj, None) on success or (None, error_message) on failure.
    """
    if not raw_text or not raw_text.strip():
        return None, "empty response"

    candidate = raw_text.strip()
    fence_match = FENCE_RE.search(candidate)
    if fence_match:
        candidate = fence_match.group(1).strip()

    obj_text = _find_balanced_object(candidate)
    if obj_text is None:
        return None, "no JSON object found in response"

    cleaned = TRAILING_COMMA_RE.sub(r"\1", obj_text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON: {exc.msg} (pos {exc.pos})"

    return parsed, None
