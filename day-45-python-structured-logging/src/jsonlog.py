"""Structured JSON logging: one JSON object per line, with a run/correlation id
carried by contextvars (works across threads started inside a context and asyncio tasks),
step timing, and secret redaction. Standard library only."""
from __future__ import annotations

import contextvars
import functools
import json
import logging
import re
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

_run_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("run_id", default=None)
_fields: contextvars.ContextVar[dict] = contextvars.ContextVar("fields", default={})

SECRET_KEYS = re.compile(r"(pass(word)?|secret|token|api[_-]?key|authorization)", re.I)
# key=value or key: value inside free text
SECRET_INLINE = re.compile(
    r"(?i)\b(password|passwd|secret|token|api[_-]?key)(\s*[=:]\s*)([^\s,;\"']+)"
)
MASK = "****"
URL_CRED = re.compile(r"(://[^:/@\s]+:)([^@\s]+)(@)")

# attributes every LogRecord has; anything else came from extra=
_STD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}


def redact(value):
    """Mask secrets in nested dicts/lists and inline 'password=...' text."""
    if isinstance(value, dict):
        return {k: (MASK if SECRET_KEYS.search(str(k)) else redact(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        value = URL_CRED.sub(lambda m: m.group(1) + MASK + m.group(3), value)
        return SECRET_INLINE.sub(lambda m: m.group(1) + m.group(2) + MASK, value)
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        rid = _run_id.get()
        if rid:
            out["run_id"] = rid
        out.update(_fields.get())
        for k, v in vars(record).items():
            if k not in _STD and not k.startswith("_"):
                out[k] = v
        if record.exc_info:
            out["error"] = record.exc_info[0].__name__
            out["stack"] = self.formatException(record.exc_info)
        return json.dumps(redact(out), default=str)


def setup(level: str = "INFO", stream=None) -> logging.Logger:
    root = logging.getLogger()
    for h in list(root.handlers):
        root.removeHandler(h)
    h = logging.StreamHandler(stream or sys.stdout)
    h.setFormatter(JsonFormatter())
    root.addHandler(h)
    root.setLevel(level.upper())
    return root


@contextmanager
def run_context(run_id: str | None = None, **fields):
    """Everything logged inside gets this run_id and extra fields."""
    rid = run_id or _run_id.get() or uuid.uuid4().hex[:12]
    t1 = _run_id.set(rid)
    t2 = _fields.set({**_fields.get(), **fields})
    try:
        yield rid
    finally:
        _fields.reset(t2)
        _run_id.reset(t1)


@contextmanager
def step(name: str, logger: logging.Logger | None = None, **fields):
    """Log step_start / step_end with duration_ms and status; re-raise errors."""
    log = logger or logging.getLogger("pipeline")
    with run_context(step=name, **fields):
        t0 = time.perf_counter()
        log.info("step_start", extra={"event": "step_start"})
        try:
            yield
        except Exception:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            log.exception("step_end", extra={"event": "step_end", "status": "error", "duration_ms": ms})
            raise
        ms = round((time.perf_counter() - t0) * 1000, 2)
        log.info("step_end", extra={"event": "step_end", "status": "ok", "duration_ms": ms})


def timed(name: str | None = None):
    """Decorator version of step()."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            with step(name or fn.__name__):
                return fn(*a, **kw)
        return wrapper
    return deco
