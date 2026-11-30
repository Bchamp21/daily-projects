import asyncio
import io
import json
import logging
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from jsonlog import redact, run_context, setup, step, timed  # noqa: E402
import log_report as lr  # noqa: E402


@pytest.fixture
def buf():
    b = io.StringIO()
    setup("DEBUG", stream=b)
    yield b
    logging.getLogger().handlers.clear()


def lines(b):
    return [json.loads(x) for x in b.getvalue().splitlines() if x.strip()]


def test_one_json_object_per_line_with_extra_fields(buf):
    logging.getLogger("t").info("hello", extra={"rows": 3})
    (rec,) = lines(buf)
    assert rec["msg"] == "hello" and rec["rows"] == 3 and rec["level"] == "INFO"
    assert rec["ts"].endswith("+00:00")


def test_run_id_and_fields_attach_and_reset(buf):
    log = logging.getLogger("t")
    with run_context("abc123", job="j1"):
        log.info("inside")
    log.info("outside")
    a, b = lines(buf)
    assert a["run_id"] == "abc123" and a["job"] == "j1"
    assert "run_id" not in b and "job" not in b


def test_nested_context_keeps_parent_run_id(buf):
    with run_context("r1"):
        with run_context(step="x"):
            logging.getLogger("t").info("m")
    (rec,) = lines(buf)
    assert rec["run_id"] == "r1" and rec["step"] == "x"


def test_asyncio_tasks_do_not_leak_run_ids(buf):
    log = logging.getLogger("t")

    async def job(rid):
        with run_context(rid):
            await asyncio.sleep(0.01)
            log.info("done")

    async def main():
        await asyncio.gather(job("A"), job("B"))

    asyncio.run(main())
    assert sorted(r["run_id"] for r in lines(buf) if r["logger"] == "t") == ["A", "B"]


def test_step_logs_duration_and_status_ok(buf):
    with run_context("r"):
        with step("load"):
            pass
    start, end = lines(buf)
    assert start["event"] == "step_start" and end["status"] == "ok"
    assert end["step"] == "load" and end["duration_ms"] >= 0


def test_step_error_logged_and_reraised(buf):
    with pytest.raises(KeyError):
        with step("transform"):
            raise KeyError("x")
    end = lines(buf)[-1]
    assert end["status"] == "error" and end["level"] == "ERROR"
    assert end["error"] == "KeyError" and "Traceback" in end["stack"]


def test_timed_decorator(buf):
    @timed()
    def extract():
        return 42

    assert extract() == 42
    assert lines(buf)[-1]["step"] == "extract"


def test_redaction_keys_and_inline_text(buf):
    logging.getLogger("t").info(
        "connect password=hunter2 ok",
        extra={"api_key": "sk-123", "cfg": {"db_password": "p", "host": "h"}, "headers": [{"Authorization": "Bearer z"}]},
    )
    raw = buf.getvalue()
    assert "hunter2" not in raw and "sk-123" not in raw and "Bearer z" not in raw
    rec = lines(buf)[0]
    assert rec["cfg"]["host"] == "h" and rec["cfg"]["db_password"] == "****"
    assert rec["msg"] == "connect password=**** ok"


def test_redact_url_password():
    assert redact("postgres://u:hunter2@db/market") == "postgres://u:****@db/market"


def test_redact_leaves_normal_values():
    assert redact({"ticker": "AAPL", "n": 5}) == {"ticker": "AAPL", "n": 5}


def test_level_filtering():
    b = io.StringIO()
    setup("WARNING", stream=b)
    logging.getLogger("t").info("hidden")
    logging.getLogger("t").warning("shown")
    assert [r["msg"] for r in lines(b)] == ["shown"]
    logging.getLogger().handlers.clear()


def test_percentile_nearest_rank():
    v = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    assert lr.percentile(v, 50) == 50
    assert lr.percentile(v, 95) == 100
    assert lr.percentile([], 95) == 0.0


def test_report_counts_errors_and_skips_bad_lines(tmp_path):
    p = tmp_path / "a.log"
    recs = [
        {"run_id": "r1", "event": "step_end", "step": "load", "status": "ok", "duration_ms": 10},
        {"run_id": "r2", "event": "step_end", "step": "load", "status": "error", "duration_ms": 30},
        {"run_id": "r2", "event": "step_start", "step": "load"},
    ]
    p.write_text("\n".join(json.dumps(r) for r in recs) + "\nnot json\n[1,2]\n")
    good, bad = lr.parse(p.read_text().splitlines())
    assert bad == 2
    s = lr.summarize(good)
    assert s["steps"]["load"] == {"runs": 2, "errors": 1, "p50_ms": 10, "p95_ms": 30}
    assert s["run_ids"] == ["r1", "r2"]
    assert lr.summarize(good, "r1")["steps"]["load"]["errors"] == 0
    assert lr.main([str(p)]) == 1
    assert lr.main([str(p), "--run", "r1"]) == 0
