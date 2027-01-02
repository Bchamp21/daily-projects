import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_local  # noqa: E402


def row(con, ticker, day):
    con.row_factory = sqlite3.Row
    return con.execute("SELECT * FROM breakout_signals WHERE ticker=? AND trade_date=?",
                       (ticker, day)).fetchone()


def tiny_csv(tmp_path, last_close, last_high, last_volume):
    """21 flat days (high 101, low 99, volume 100), then one test day."""
    lines = ["ticker,trade_date,open,high,low,close,volume,ingested_at"]
    for d in range(1, 22):
        lines.append(f"TST,2026-01-{d:02d},100,101,99,100,100,2026-01-{d:02d} 18:00:00")
    lines.append(f"TST,2026-01-22,100,{last_high},99,{last_close},{last_volume},2026-01-22 18:00:00")
    p = tmp_path / "tiny.csv"
    p.write_text("\n".join(lines) + "\n")
    return p


def test_one_row_per_day_and_20_warmup_days():
    con = run_local.build()
    assert con.execute("SELECT COUNT(*) FROM breakout_signals").fetchone()[0] == 171  # 3 x 57
    warm = dict(con.execute("SELECT ticker, COUNT(*) FROM breakout_signals"
                            " WHERE signal IS NULL GROUP BY ticker").fetchall())
    assert warm == {"AAPL": 20, "MSFT": 20, "NVDA": 20}


def test_breakout_uses_prior_days_not_today(tmp_path):
    # today's own high (105) must not hide the breakout: prior high is 101
    con = run_local.build(tiny_csv(tmp_path, last_close=104, last_high=105, last_volume=100))
    r = row(con, "TST", "2026-01-22")
    assert r["prior_20d_high"] == 101 and r["signal"] == "BREAKOUT"
    assert r["volume_confirmed"] == 0


def test_volume_confirmation(tmp_path):
    con = run_local.build(tiny_csv(tmp_path, last_close=104, last_high=105, last_volume=150))
    assert row(con, "TST", "2026-01-22")["volume_confirmed"] == 1  # 150 >= 1.5 x 100


def test_breakdown_and_none(tmp_path):
    con = run_local.build(tiny_csv(tmp_path, last_close=98, last_high=100, last_volume=100))
    assert row(con, "TST", "2026-01-22")["signal"] == "BREAKDOWN"
    con = run_local.build(tiny_csv(tmp_path, last_close=100.5, last_high=101, last_volume=100))
    assert row(con, "TST", "2026-01-22")["signal"] == "NONE"


def test_bad_duplicate_copy_is_ignored():
    con = run_local.build()
    r = row(con, "AAPL", "2026-10-30")
    assert r["close"] < 999 and r["signal"] != "BREAKOUT"


def test_checks_all_zero():
    checks = run_local.run_checks(run_local.build())
    assert set(checks) == {"one_row_per_ticker_day", "warmup_rows_have_no_signal", "signal_matches_prices"}
    assert all(v == 0 for v in checks.values())
