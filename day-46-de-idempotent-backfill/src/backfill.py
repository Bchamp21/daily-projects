"""Idempotent, resumable backfill of daily Gold OHLCV partitions.

Local stand-in for Delta 'replaceWhere': each trade_date partition is
deleted + re-inserted inside ONE transaction, so re-running never duplicates.
A checkpoint table lets a crashed backfill resume where it stopped.
"""
from __future__ import annotations

import sqlite3
import uuid
from datetime import date, timedelta
from typing import Callable, Iterable

DDL = """
CREATE TABLE IF NOT EXISTS gold_daily (
  ticker TEXT NOT NULL, trade_date TEXT NOT NULL,
  open REAL, high REAL, low REAL, close REAL, volume INTEGER,
  PRIMARY KEY (ticker, trade_date));
CREATE TABLE IF NOT EXISTS backfill_log (
  trade_date TEXT PRIMARY KEY, status TEXT NOT NULL,
  rows INTEGER, run_id TEXT, error TEXT);
"""


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.executescript(DDL)
    return conn


def date_range(start: date, end: date) -> list[date]:
    """Inclusive list of days; end before start is an error."""
    if end < start:
        raise ValueError(f"end {end} is before start {start}")
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def plan(conn, start: date, end: date, force: bool = False) -> list[date]:
    """Dates still to do. Already 'done' partitions are skipped unless force."""
    days = date_range(start, end)
    if force:
        return days
    done = {r[0] for r in conn.execute(
        "SELECT trade_date FROM backfill_log WHERE status='done'")}
    return [d for d in days if d.isoformat() not in done]


def aggregate(ticks: Iterable[dict]) -> list[tuple]:
    """Tick rows (ticker, ts, price, qty) -> one OHLCV row per ticker.
    Ticks are sorted by ts so open/close are correct even if input is shuffled."""
    by: dict[str, list[dict]] = {}
    for t in ticks:
        by.setdefault(t["ticker"], []).append(t)
    out = []
    for tk, rows in sorted(by.items()):
        rows.sort(key=lambda r: r["ts"])
        prices = [r["price"] for r in rows]
        out.append((tk, rows[0]["price"], max(prices), min(prices),
                    rows[-1]["price"], sum(r["qty"] for r in rows)))
    return out


def overwrite_partition(conn, day: date, rows: list[tuple]) -> int:
    """replaceWhere trade_date = day : delete + insert atomically."""
    d = day.isoformat()
    with conn:  # one transaction: commit on success, rollback on error
        conn.execute("DELETE FROM gold_daily WHERE trade_date = ?", (d,))
        conn.executemany(
            "INSERT INTO gold_daily VALUES (?,?,?,?,?,?,?)",
            [(tk, d, o, h, l, c, v) for tk, o, h, l, c, v in rows])
    return len(rows)


def run_backfill(conn, read_day: Callable[[date], list[dict]],
                 start: date, end: date, force: bool = False,
                 stop_on_error: bool = True) -> dict:
    run_id = uuid.uuid4().hex[:8]
    todo = plan(conn, start, end, force)
    summary = {"run_id": run_id, "planned": len(todo), "done": 0,
               "failed": [], "rows": 0,
               "skipped": len(date_range(start, end)) - len(todo)}
    for day in todo:
        try:
            n = overwrite_partition(conn, day, aggregate(read_day(day)))
            status, err = "done", None
            summary["done"] += 1
            summary["rows"] += n
        except Exception as e:  # noqa: BLE001 - log and decide
            n, status, err = 0, "failed", f"{type(e).__name__}: {e}"
            summary["failed"].append(day.isoformat())
        with conn:
            conn.execute("INSERT OR REPLACE INTO backfill_log VALUES (?,?,?,?,?)",
                         (day.isoformat(), status, n, run_id, err))
        if status == "failed" and stop_on_error:
            break
    return summary
