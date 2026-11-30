"""Run a tiny 'stock pipeline' 3 times with JSON logs, then summarize them.
python3 demo.py            -> writes demo.log and prints the report
FAIL=1 python3 demo.py     -> the last run's transform step fails"""
import logging
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from jsonlog import run_context, setup, step  # noqa: E402
import log_report  # noqa: E402

log = logging.getLogger("pipeline")


def pipeline(i: int, fail: bool):
    with run_context(job="stock_daily", env=os.getenv("APP_ENV", "dev")) as rid:
        log.info("run_start", extra={"event": "run_start", "conn": "postgres://u:x@db/market password=hunter2"})
        with step("extract"):
            time.sleep(random.uniform(0.01, 0.03))
            log.info("rows read", extra={"rows": 500 + i})
        try:
            with step("transform"):
                time.sleep(random.uniform(0.02, 0.05))
                if fail:
                    raise ValueError("close price is negative for AAPL")
            with step("load"):
                time.sleep(random.uniform(0.01, 0.02))
        except ValueError:
            log.error("run_failed", extra={"event": "run_end", "status": "error"})
            return rid
        log.info("run_ok", extra={"event": "run_end", "status": "ok"})
        return rid


if __name__ == "__main__":
    path = os.path.join(os.path.dirname(__file__) or ".", "demo.log")
    with open(path, "w", encoding="utf-8") as f:
        setup(os.getenv("LOG_LEVEL", "INFO"), stream=f)
        for i in range(3):
            pipeline(i, fail=bool(os.getenv("FAIL")) and i == 2)
    print(open(path).readline().strip()[:220], "...\n")
    sys.exit(log_report.main([path]))
