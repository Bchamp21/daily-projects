"""Backfill 5 days, crash on day 3, resume, then re-run (no duplicates)."""
import random
from datetime import date

from src.backfill import connect, run_backfill

CRASH = {"on": True}


def read_day(d: date) -> list[dict]:
    if CRASH["on"] and d.day == 3:
        raise ConnectionError("source timeout")
    rnd = random.Random(d.toordinal())
    return [{"ticker": tk, "ts": f"{d}T{h:02d}:00", "price": round(100 + rnd.random() * 5, 2),
             "qty": rnd.randint(1, 100)} for tk in ("AAPL", "MSFT") for h in range(9, 16)]


conn = connect()
s, e = date(2026, 11, 1), date(2026, 11, 5)
print("run 1:", run_backfill(conn, read_day, s, e))
CRASH["on"] = False
print("run 2 (resume):", run_backfill(conn, read_day, s, e))
print("run 3 (force):", run_backfill(conn, read_day, s, e, force=True))
print("gold rows:", conn.execute("SELECT COUNT(*) FROM gold_daily").fetchone()[0], "(5 days x 2 tickers = 10)")
