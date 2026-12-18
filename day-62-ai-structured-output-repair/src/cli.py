"""CLI for structured JSON extraction, validation, and benchmark eval."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from src.eval import run_eval
from src.llm import get_default_llm
from src.parser import extract_json
from src.repair import extract_with_repair
from src.schema import validate_event


def _load_note(note_or_id: str) -> str:
    sample_path = Path(__file__).resolve().parent.parent / "data" / "sample_notes.json"
    if sample_path.exists():
        notes = json.loads(sample_path.read_text(encoding="utf-8"))
        for item in notes:
            if item["id"] == note_or_id:
                return str(item["text"])
    return note_or_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Structured JSON output validator + repair loop")
    parser.add_argument("--eval", action="store_true", help="Run benchmark eval (exit 2 if < 0.9)")
    sub = parser.add_subparsers(dest="cmd")

    p_ext = sub.add_parser("extract", help="Extract & validate an earnings event from a note or id (n1..n4)")
    p_ext.add_argument("note", help="Sample note id (e.g. n1) or raw note text")
    p_ext.add_argument("--max-retries", type=int, default=2)

    p_val = sub.add_parser("validate", help="Clean and validate a raw LLM output string")
    p_val.add_argument("raw", help="Raw text containing JSON")

    args = parser.parse_args(argv)

    if args.eval:
        metrics = run_eval()
        print(json.dumps(metrics, indent=2))
        if metrics["repair_pass_rate"] < 0.9 or metrics["fail_closed_rate"] < 1.0:
            return 2
        return 0

    if args.cmd == "validate":
        parsed, parse_err = extract_json(args.raw)
        if parse_err is not None:
            print(json.dumps({"ok": False, "errors": [parse_err]}, indent=2))
            return 2
        event, errors = validate_event(parsed)
        if errors or event is None:
            print(json.dumps({"ok": False, "errors": errors}, indent=2))
            return 2
        print(json.dumps({"ok": True, "event": asdict(event)}, indent=2))
        return 0

    if args.cmd == "extract":
        note = _load_note(args.note)
        llm_fn, backend = get_default_llm()
        result = extract_with_repair(note, llm_fn, max_retries=args.max_retries)
        payload = {
            "ok": result.ok,
            "backend": backend,
            "attempts": result.attempt_count,
            "event": asdict(result.event) if result.event else None,
            "last_errors": result.attempts[-1].errors if result.attempts else [],
        }
        print(json.dumps(payload, indent=2))
        return 0 if result.ok else 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
