"""Benchmark: naive json.loads vs extract + validate + targeted repair loop."""

from __future__ import annotations

import json
from dataclasses import dataclass

from src.repair import extract_with_repair
from src.schema import validate_event


@dataclass(frozen=True)
class EvalCase:
    name: str
    note: str
    responses: list[str]
    expect_ok: bool


CASES: list[EvalCase] = [
    EvalCase(
        name="clean_json",
        note="AAPL beat Q4 estimates with $94.9B revenue and raised guidance.",
        responses=[
            '{"ticker":"AAPL","event_type":"earnings_beat","sentiment":"bullish","revenue_b":94.9,"guidance":"raised","confidence":0.92}'
        ],
        expect_ok=True,
    ),
    EvalCase(
        name="markdown_fenced",
        note="MSFT posted $65.6B revenue and maintained guidance.",
        responses=[
            '```json\n{"ticker":"MSFT","event_type":"earnings_beat","sentiment":"bullish","revenue_b":65.6,"guidance":"maintained","confidence":0.88}\n```'
        ],
        expect_ok=True,
    ),
    EvalCase(
        name="preamble_and_trailing_comma",
        note="NVDA delivered $35.1B revenue and raised outlook.",
        responses=[
            'Sure! Here is the extracted event:\n{"ticker":"NVDA","event_type":"earnings_beat","sentiment":"bullish","revenue_b":35.1,"guidance":"raised","confidence":0.95,}\nHope that helps!'
        ],
        expect_ok=True,
    ),
    EvalCase(
        name="bad_enum_fixed_on_retry",
        note="INTC revenue fell to $13.3B and cut guidance.",
        responses=[
            '{"ticker":"INTC","event_type":"earnings_miss","sentiment":"very_negative","revenue_b":13.3,"guidance":"lowered","confidence":0.8}',
            '{"ticker":"INTC","event_type":"earnings_miss","sentiment":"bearish","revenue_b":13.3,"guidance":"lowered","confidence":0.8}',
        ],
        expect_ok=True,
    ),
    EvalCase(
        name="string_number_and_lowercase_ticker_fixed_on_retry",
        note="AMZN revenue hit $158.9B and raised guidance.",
        responses=[
            '{"ticker":"amzn","event_type":"earnings_beat","sentiment":"bullish","revenue_b":"158.9","guidance":"raised","confidence":0.9}',
            '{"ticker":"AMZN","event_type":"earnings_beat","sentiment":"bullish","revenue_b":158.9,"guidance":"raised","confidence":0.9}',
        ],
        expect_ok=True,
    ),
    EvalCase(
        name="confidence_out_of_range_fixed_on_retry",
        note="GOOGL beat estimates with $88.3B revenue.",
        responses=[
            '{"ticker":"GOOGL","event_type":"earnings_beat","sentiment":"bullish","revenue_b":88.3,"guidance":"unknown","confidence":95}',
            '{"ticker":"GOOGL","event_type":"earnings_beat","sentiment":"bullish","revenue_b":88.3,"guidance":"unknown","confidence":0.95}',
        ],
        expect_ok=True,
    ),
    EvalCase(
        name="truncated_json_fixed_on_second_retry",
        note="META reported $40.6B revenue and maintained guidance.",
        responses=[
            '{"ticker":"META","event_type":"earnings_beat"',
            '{"ticker":"META","event_type":"earnings_beat","sentiment":"bullish","revenue_b":40.6,"guidance":"steady","confidence":0.85}',
            '{"ticker":"META","event_type":"earnings_beat","sentiment":"bullish","revenue_b":40.6,"guidance":"maintained","confidence":0.85}',
        ],
        expect_ok=True,
    ),
    EvalCase(
        name="unrecoverable_garbage_fails_closed",
        note="TSLA held an analyst day with no revenue numbers.",
        responses=[
            "I cannot output JSON right now.",
            "Still just plain text, sorry.",
            "No JSON here either.",
        ],
        expect_ok=False,
    ),
]


def _naive_parse_and_validate(raw: str) -> bool:
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return False
    event, errors = validate_event(parsed)
    return event is not None and not errors


def run_eval() -> dict[str, float | int]:
    """Compare naive single-shot json.loads against the repair loop."""
    recoverable = [c for c in CASES if c.expect_ok]
    unrecoverable = [c for c in CASES if not c.expect_ok]

    naive_recovered = 0
    repair_recovered = 0
    fail_closed_ok = 0

    for case in CASES:
        if case.expect_ok and _naive_parse_and_validate(case.responses[0]):
            naive_recovered += 1

        idx = 0

        def fake_llm(_prompt: str) -> str:
            nonlocal idx
            resp = case.responses[min(idx, len(case.responses) - 1)]
            idx += 1
            return resp

        res = extract_with_repair(case.note, fake_llm, max_retries=2)
        if case.expect_ok and res.ok:
            repair_recovered += 1
        elif not case.expect_ok and not res.ok:
            fail_closed_ok += 1

    return {
        "total_cases": len(CASES),
        "recoverable_cases": len(recoverable),
        "naive_pass_rate": round(naive_recovered / len(recoverable), 2),
        "repair_pass_rate": round(repair_recovered / len(recoverable), 2),
        "fail_closed_rate": round(fail_closed_ok / len(unrecoverable), 2),
    }
