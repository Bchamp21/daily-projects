import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_local  # noqa: E402


def candle(con, ticker, month):
    con.row_factory = sqlite3.Row
    return con.execute("SELECT * FROM monthly_candles WHERE ticker=? AND month=?",
                       (ticker, month)).fetchone()


def daily(con, ticker, month):
    return con.execute(
        "SELECT trade_date, open, high, low, close FROM prices p WHERE ticker=? AND substr(trade_date,1,7)=?"
        " AND ingested_at = (SELECT MAX(ingested_at) FROM prices q"
        "  WHERE q.ticker=p.ticker AND q.trade_date=p.trade_date) ORDER BY trade_date",
        (ticker, month)).fetchall()


def test_one_row_per_ticker_month():
    con = run_local.build()
    assert con.execute("SELECT COUNT(*) FROM monthly_candles").fetchone()[0] == 9  # 3 tickers x 3 months


def test_open_is_first_day_close_is_last_day():
    con = run_local.build()
    days = daily(con, "MSFT", "2026-11")
    c = candle(con, "MSFT", "2026-11")
    assert c["open"] == days[0][1]
    assert c["close"] == days[-1][4]
    assert c["high"] == max(d[2] for d in days)
    assert c["low"] == min(d[3] for d in days)
    assert c["trading_days"] == len(days)


def test_bad_duplicate_copy_is_ignored():
    con = run_local.build()
    c = candle(con, "AAPL", "2026-10")
    assert c["high"] < 999 and c["close"] < 999  # the corrected later copy wins


def test_return_pct_and_first_month_null():
    con = run_local.build()
    oct_, nov = candle(con, "NVDA", "2026-10"), candle(con, "NVDA", "2026-11")
    assert oct_["return_pct"] is None
    assert nov["return_pct"] == round(100 * (nov["close"] - oct_["close"]) / oct_["close"], 2)


def test_only_latest_month_is_partial():
    con = run_local.build()
    flags = dict(con.execute("SELECT month, MAX(is_partial) FROM monthly_candles GROUP BY month").fetchall())
    assert flags == {"2026-10": 0, "2026-11": 0, "2026-12": 1}


def test_checks_all_zero():
    con = run_local.build()
    checks = run_local.run_checks(con)
    assert set(checks) == {"one_row_per_ticker_month", "candle_shape_ok", "no_missing_open_close"}
    assert all(v == 0 for v in checks.values())
