"""Structured extraction with validation and targeted self-repair retries."""

from __future__ import annotations

from dataclasses import dataclass, field

from src.llm import LLMFn
from src.parser import extract_json
from src.schema import (
    ALLOWED_EVENTS,
    ALLOWED_GUIDANCE,
    ALLOWED_SENTIMENTS,
    EarningsEvent,
    validate_event,
)


@dataclass(frozen=True)
class AttemptLog:
    attempt: int
    raw_output: str
    errors: list[str]


@dataclass(frozen=True)
class RepairResult:
    ok: bool
    event: EarningsEvent | None
    attempts: list[AttemptLog] = field(default_factory=list)

    @property
    def attempt_count(self) -> int:
        return len(self.attempts)


def build_initial_prompt(note: str) -> str:
    return (
        "Extract an earnings event as ONE JSON object with these exact keys:\n"
        "- ticker: 1-5 uppercase letters\n"
        f"- event_type: one of {list(ALLOWED_EVENTS)}\n"
        f"- sentiment: one of {list(ALLOWED_SENTIMENTS)}\n"
        "- revenue_b: number in billions or null\n"
        f"- guidance: one of {list(ALLOWED_GUIDANCE)}\n"
        "- confidence: number between 0.0 and 1.0\n"
        "Return ONLY raw JSON with no markdown or commentary.\n"
        f"NOTE: {note}"
    )


def build_repair_prompt(note: str, bad_output: str, errors: list[str]) -> str:
    error_lines = "\n".join(f"- {err}" for err in errors)
    return (
        "Your previous JSON output failed validation. Fix EVERY error listed below "
        "and return ONLY one valid JSON object.\n"
        f"ERRORS:\n{error_lines}\n"
        f"PREVIOUS OUTPUT:\n{bad_output}\n"
        f"NOTE: {note}"
    )


def extract_with_repair(
    note: str,
    llm_fn: LLMFn,
    max_retries: int = 2,
) -> RepairResult:
    """Call LLM, clean/parse JSON, validate schema, and retry with error feedback.

    Fails closed (ok=False, event=None) if still invalid after 1 + max_retries attempts.
    """
    attempts: list[AttemptLog] = []
    prompt = build_initial_prompt(note)

    for attempt_num in range(1, max_retries + 2):
        raw = llm_fn(prompt)
        parsed, parse_err = extract_json(raw)
        if parse_err is not None:
            errors = [parse_err]
        else:
            event, val_errors = validate_event(parsed)
            if not val_errors and event is not None:
                attempts.append(AttemptLog(attempt=attempt_num, raw_output=raw, errors=[]))
                return RepairResult(ok=True, event=event, attempts=attempts)
            errors = val_errors

        attempts.append(AttemptLog(attempt=attempt_num, raw_output=raw, errors=errors))
        prompt = build_repair_prompt(note, raw, errors)

    return RepairResult(ok=False, event=None, attempts=attempts)
