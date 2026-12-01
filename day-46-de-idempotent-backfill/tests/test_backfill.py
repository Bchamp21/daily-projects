import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.backfill import (aggregate, connect, date_range, overwrite_partition,  # noqa: E402
                          plan, run_backfill)

D1, D3 = date(2026, 11, 1), date(2026, 11, 3)


def ticks(d, price=100.0):
    return [{"ticker": "AAPL", "ts": f"{d}T10:00", "price": price, "qty": 10},
            {"ticker": "AAPL", "ts": f"{d}T09:00", "price": price - 1, "qty": 5},
            {"ticker": "MSFT", "ts": f"{d}T09:30", "price": 300.0, "qty": 1}]


def count(conn):
    return conn.execute("SELECT COUNT(*) FROM gold_daily").fetchone()[0]


def test_date_range_inclusive_and_bad_order():
    assert len(date_range(D1, D3)) == 3
    with pytest.raises(ValueError):
        date_range(D3, D1)


def test_aggregate_orders_by_ts():
    rows = dict((r[0], r) for r in aggregate(ticks(D1)))
    assert rows["AAPL"] == ("AAPL", 99.0, 100.0, 99.0, 100.0, 15)


def test_rerun_is_idempotent():
    conn = connect()
    run_backfill(conn, ticks, D1, D3)
    run_backfill(conn, ticks, D1, D3, force=True)
    assert count(conn) == 6


def test_overwrite_replaces_only_that_day():
    conn = connect()
    run_backfill(conn, ticks, D1, D3)
    overwrite_partition(conn, D1, aggregate(ticks(D1, price=200.0)))
    closes = dict(conn.execute(
        "SELECT trade_date, close FROM gold_daily WHERE ticker='AAPL'"))
    assert closes["2026-11-01"] == 200.0 and closes["2026-11-02"] == 100.0


def test_crash_then_resume_skips_done_days():
    conn = connect()
    calls = []

    def flaky(d):
        calls.append(d)
        if d == date(2026, 11, 2):
            raise ConnectionError("timeout")
        return ticks(d)

    s1 = run_backfill(conn, flaky, D1, D3)
    assert s1["done"] == 1 and s1["failed"] == ["2026-11-02"]
    assert plan(conn, D1, D3) == [date(2026, 11, 2), D3]
    s2 = run_backfill(conn, ticks, D1, D3)
    assert s2["skipped"] == 1 and s2["done"] == 2 and count(conn) == 6


def test_failed_write_rolls_back_partition():
    conn = connect()
    run_backfill(conn, ticks, D1, D1)
    bad = [("AAPL", 1, 1, 1, 1, 1), ("AAPL", 2, 2, 2, 2, 2)]  # duplicate PK
    with pytest.raises(Exception):
        overwrite_partition(conn, D1, bad)
    assert count(conn) == 2  # old data still there


def test_continue_on_error_mode():
    conn = connect()

    def bad_day2(d):
        if d.day == 2:
            raise RuntimeError("x")
        return ticks(d)

    s = run_backfill(conn, bad_day2, D1, D3, stop_on_error=False)
    assert s["done"] == 2 and s["failed"] == ["2026-11-02"]
    status = dict(conn.execute("SELECT trade_date, status FROM backfill_log"))
    assert status["2026-11-02"] == "failed"
