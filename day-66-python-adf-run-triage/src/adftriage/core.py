"""Find the first real failure in one Azure Data Factory (ADF) pipeline run."""
from dataclasses import dataclass
from datetime import datetime
import re

# These activities only hold or start other work. Their error is usually an echo.
WRAPPERS = {"ForEach", "IfCondition", "Switch", "Until", "ExecutePipeline"}

# (category, words to look for, first thing to check). The first match wins.
RULES = [
    ("SCHEMA", r"invalid column name|column .*not found|mapping", "Compare source and sink columns, then the Copy mapping."),
    ("AUTH", r"login failed|unauthorized|forbidden|\b401\b|\b403\b", "Check the linked service identity and its permissions."),
    ("THROTTLED", r"too many requests|throttl|\b429\b", "Lower parallel copies, or add a retry with a wait."),
    ("NETWORK", r"cannot connect|timed? ?out|timeout", "Check firewall rules and that the integration runtime is online."),
    ("NOT_FOUND", r"does not exist|not found|\b404\b", "Check the path or table name and the run parameters."),
]


class BadInput(ValueError):
    """The file is not a complete list of activity runs."""


@dataclass
class Triage:
    status: str  # OK, FAILED or IN_PROGRESS
    root: str = ""
    category: str = ""
    message: str = ""
    next_step: str = ""
    echoes: tuple = ()
    skipped: tuple = ()
    recovered: tuple = ()


def load_runs(payload):
    """Accept the ADF response ({"value": [...]}) or a plain list."""
    if isinstance(payload, dict) and payload.get("continuationToken"):
        raise BadInput("more pages exist; download all activity runs first")
    runs = payload.get("value") if isinstance(payload, dict) else payload
    if not isinstance(runs, list) or not runs:
        raise BadInput("expected a non-empty list of activity runs")
    for i, run in enumerate(runs):
        if not isinstance(run, dict):
            raise BadInput(f"run {i} is not an object")
        for field in ("activityName", "activityType", "status", "activityRunStart"):
            if not run.get(field):
                raise BadInput(f"run {i} is missing {field}")
        for field in ("activityRunStart", "activityRunEnd"):
            try:
                if run.get(field):
                    _time(run[field])
            except (TypeError, ValueError, AttributeError):
                raise BadInput(f"run {i} has a bad {field}") from None
    return runs


def _time(text):
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        raise ValueError("time zone is missing")
    return value


def ended(run):
    return _time(run.get("activityRunEnd") or run["activityRunStart"])


def last_attempts(runs):
    """Keep the newest try of each activity. Loop items stay separate."""
    latest, failed_before = {}, set()
    for run in sorted(runs, key=lambda r: _time(r["activityRunStart"])):
        key = (run["activityName"], run.get("iterationHash") or "")
        if key in latest and latest[key]["status"] == "Failed":
            failed_before.add(key)
        latest[key] = run
    recovered = [k[0] for k in failed_before if latest[k]["status"] == "Succeeded"]
    return list(latest.values()), tuple(sorted(set(recovered)))


def error_text(run):
    error = run.get("error") or {}
    return f"{error.get('errorCode', '')} {error.get('message', '')}".strip()


def classify(text):
    for category, pattern, step in RULES:
        if re.search(pattern, text, re.IGNORECASE):
            return category, step
    return "UNKNOWN", "Read the full message, then open this activity's input and output."


def triage(runs):
    latest, recovered = last_attempts(runs)
    failed = sorted((r for r in latest if r["status"] == "Failed"), key=ended)
    skipped = tuple(r["activityName"] for r in latest if r["status"] == "Skipped")

    if not failed:
        done = all(r["status"] in {"Succeeded", "Skipped"} for r in latest)
        return Triage("OK" if done else "IN_PROGRESS", skipped=skipped, recovered=recovered)

    # Prefer an activity that did the work over a wrapper that repeats its error.
    workers = [r for r in failed if r["activityType"] not in WRAPPERS]
    root = (workers or failed)[0]

    category, step = classify(error_text(root))
    if root["activityType"] == "ExecutePipeline":
        child = (root.get("output") or {}).get("pipelineRunId", "see its output")
        category, step = "CHILD_PIPELINE", f"Open the child pipeline run: {child}"

    return Triage(
        "FAILED", root["activityName"], category, error_text(root), step,
        echoes=tuple(r["activityName"] for r in failed if r is not root),
        skipped=skipped, recovered=recovered,
    )
