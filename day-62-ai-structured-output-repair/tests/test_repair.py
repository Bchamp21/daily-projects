"""Unit and integration tests for JSON extraction, validation, repair loop, and CLI."""

from __future__ import annotations

import json

from src.cli import main
from src.eval import run_eval
from src.parser import extract_json
from src.repair import extract_with_repair
from src.schema import validate_event


def test_extract_json_strips_fences_preamble_and_trailing_comma():
    raw = """Sure, here you go:
```json
{
  "ticker": "AAPL",
  "event_type": "earnings_beat",
  "sentiment": "bullish",
  "revenue_b": 94.9,
  "guidance": "raised",
  "confidence": 0.9,
}
```
Let me know if you need anything else!"""
    parsed, err = extract_json(raw)
    assert err is None
    assert parsed["ticker"] == "AAPL"
    assert parsed["revenue_b"] == 94.9


def test_extract_json_handles_braces_inside_strings():
    raw = 'Result: {"ticker": "MSFT", "note": "kept {guidance} flat"}'
    parsed, err = extract_json(raw)
    assert err is None
    assert parsed["note"] == "kept {guidance} flat"


def test_validate_event_collects_all_errors_at_once():
    bad = {
        "ticker": "apple",
        "event_type": "moon",
        "sentiment": "super_bullish",
        "revenue_b": "94.9",
        "guidance": "up",
        "confidence": 1.5,
    }
    event, errors = validate_event(bad)
    assert event is None
    assert len(errors) == 6


def test_validate_event_rejects_bool_as_number():
    bad = {
        "ticker": "AAPL",
        "event_type": "earnings_beat",
        "sentiment": "bullish",
        "revenue_b": True,
        "guidance": "raised",
        "confidence": False,
    }
    event, errors = validate_event(bad)
    assert event is None
    assert len(errors) == 2


def test_repair_loop_fixes_errors_with_targeted_feedback():
    prompts_seen: list[str] = []
    replies = [
        '{"ticker":"nvda","event_type":"earnings_beat","sentiment":"bullish","revenue_b":35.1,"guidance":"raised","confidence":95}',
        '{"ticker":"NVDA","event_type":"earnings_beat","sentiment":"bullish","revenue_b":35.1,"guidance":"raised","confidence":0.95}',
    ]

    def fake_llm(prompt: str) -> str:
        prompts_seen.append(prompt)
        return replies[len(prompts_seen) - 1]

    res = extract_with_repair("NVDA beat with $35.1B.", fake_llm, max_retries=2)
    assert res.ok is True
    assert res.attempt_count == 2
    assert res.event is not None
    assert res.event.ticker == "NVDA"
    assert res.event.confidence == 0.95
    # Second prompt must include the exact errors from attempt 1
    assert "ticker must be 1-5 uppercase letters" in prompts_seen[1]
    assert "confidence must be between 0.0 and 1.0" in prompts_seen[1]


def test_repair_loop_fails_closed_after_max_retries():
    calls = 0

    def always_bad(_prompt: str) -> str:
        nonlocal calls
        calls += 1
        return "Sorry, I am a language model."

    res = extract_with_repair("TSLA note", always_bad, max_retries=2)
    assert res.ok is False
    assert res.event is None
    assert calls == 3  # 1 initial + 2 retries
    assert res.attempt_count == 3


def test_eval_shows_clear_gain_over_naive():
    metrics = run_eval()
    assert metrics["naive_pass_rate"] < 0.3
    assert metrics["repair_pass_rate"] == 1.0
    assert metrics["fail_closed_rate"] == 1.0


def test_cli_exit_codes(capsys):
    # Valid JSON with fence -> exit 0
    rc = main(
        [
            "validate",
            '```json {"ticker":"AAPL","event_type":"earnings_beat","sentiment":"bullish","revenue_b":94.9,"guidance":"raised","confidence":0.9} ```',
        ]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True

    # Invalid JSON -> exit 2
    rc = main(["validate", '{"ticker":"bad"}'])
    assert rc == 2
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False

    # Offline extract -> exit 0
    rc = main(["extract", "n1"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert out["event"]["ticker"] == "AAPL"

    # Eval gate -> exit 0
    rc = main(["--eval"])
    assert rc == 0
