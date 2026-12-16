from datetime import date
from pathlib import Path

import pytest

from ohlc import Bar, BadBar, to_weekly
from ohlc.__main__ import main

DATA = Path(__file__).parents[1] / "data" / "daily.csv"


def bar(day, o, h, l, c, v=100, t="AAPL"):
    return Bar(t, date.fromisoformat(day), o, h, l, c, v)


def test_one_week_rollup():
    w = to_weekly([bar("2026-12-07", 10, 12, 9, 11), bar("2026-12-09", 11, 15, 10, 14, 50)])
    assert w == [bar("2026-12-07", 10, 15, 9, 14, 150)]


def test_duplicate_day_last_row_wins():
    w = to_weekly([bar("2026-12-08", 10, 12, 9, 11, 100), bar("2026-12-08", 10, 12, 9, 11.5, 120)])
    assert w[0].close == 11.5 and w[0].volume == 120


def test_new_year_week_stays_together():
    # Dec 31 2026 (Thu) and Jan 1 2027 (Fri) are both ISO week 53 of 2026
    w = to_weekly([bar("2026-12-31", 10, 11, 9, 10), bar("2027-01-01", 10, 12, 9, 12)])
    assert len(w) == 1 and w[0].close == 12


def test_bad_bar_rejected():
    with pytest.raises(BadBar):
        bar("2026-12-07", 10, 9, 8, 9.5)  # high below open


def test_cli_counts_bad_row_and_exit_code(capsys):
    assert main([str(DATA)]) == 1  # MSFT 12-16 has high < open
    out, err = capsys.readouterr()
    assert "BAD line 11" in err
    assert "AAPL,2026-12-07,190.0,197.0,189.2,196.5,4650" in out
    assert main([str(DATA), "--max-bad", "1"]) == 0
