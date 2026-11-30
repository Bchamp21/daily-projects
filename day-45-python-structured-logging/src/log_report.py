"""Summarize JSON-lines logs: per-step runs, errors, p50/p95 duration.
Usage: python src/log_report.py app.log [--run RUN_ID]   (exit 1 if any step failed)"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile (p in 0..100)."""
    if not values:
        return 0.0
    s = sorted(values)
    k = max(1, math.ceil(p / 100 * len(s)))
    return s[k - 1]


def parse(lines):
    good, bad = [], 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                good.append(obj)
            else:
                bad += 1
        except json.JSONDecodeError:
            bad += 1
    return good, bad


def summarize(records, run_id: str | None = None) -> dict:
    steps = defaultdict(lambda: {"runs": 0, "errors": 0, "durations": []})
    runs = set()
    for r in records:
        if run_id and r.get("run_id") != run_id:
            continue
        if r.get("run_id"):
            runs.add(r["run_id"])
        if r.get("event") != "step_end":
            continue
        s = steps[r.get("step", "?")]
        s["runs"] += 1
        if r.get("status") == "error":
            s["errors"] += 1
        if isinstance(r.get("duration_ms"), (int, float)):
            s["durations"].append(float(r["duration_ms"]))
    out = {}
    for name, s in steps.items():
        out[name] = {
            "runs": s["runs"],
            "errors": s["errors"],
            "p50_ms": percentile(s["durations"], 50),
            "p95_ms": percentile(s["durations"], 95),
        }
    return {"run_ids": sorted(runs), "steps": out}


def render(summary: dict, bad_lines: int = 0) -> str:
    rows = ["step        runs  errors  p50_ms   p95_ms", "-" * 42]
    for name, s in sorted(summary["steps"].items()):
        rows.append(f"{name:<11} {s['runs']:>4}  {s['errors']:>6}  {s['p50_ms']:>7.1f}  {s['p95_ms']:>7.1f}")
    rows.append(f"runs: {len(summary['run_ids'])}  unparseable lines: {bad_lines}")
    return "\n".join(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("logfile")
    ap.add_argument("--run")
    a = ap.parse_args(argv)
    with open(a.logfile, encoding="utf-8") as f:
        recs, bad = parse(f)
    summ = summarize(recs, a.run)
    print(render(summ, bad))
    return 1 if any(s["errors"] for s in summ["steps"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
