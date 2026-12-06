import math
from datetime import date

import pytest

from stockrisk import (annualized_vol, daily_returns, load_prices,
                       max_drawdown, sharpe, summarize)
from stockrisk.metrics import PriceError


def series(*closes):
    return [(date(2026, 1, i + 1), c) for i, c in enumerate(closes)]


def test_simple_and_log_returns():
    assert daily_returns([100, 110, 99]) == pytest.approx([0.10, -0.10])
    assert daily_returns([100, 110], log=True) == pytest.approx([math.log(1.1)])


def test_max_drawdown_peak_trough_recovery():
    dd = max_drawdown(series(100, 120, 90, 95, 130))
    assert dd.depth == pytest.approx(-0.25)
    assert (dd.peak, dd.trough, dd.recovered) == (date(2026, 1, 2), date(2026, 1, 3), date(2026, 1, 5))


def test_drawdown_not_recovered_and_picks_worst():
    dd = max_drawdown(series(100, 90, 100, 110, 70, 80))
    assert dd.depth == pytest.approx(70 / 110 - 1)
    assert dd.peak == date(2026, 1, 4) and dd.recovered is None


def test_only_rising_has_zero_drawdown():
    dd = max_drawdown(series(1, 2, 3))
    assert dd.depth == 0.0 and dd.peak is None


def test_vol_and_sharpe():
    r = [0.01, -0.01, 0.01, -0.01]
    assert annualized_vol(r) == pytest.approx(0.011547 * math.sqrt(252), rel=1e-3)
    assert sharpe(r) == pytest.approx(0.0)
    assert sharpe([0.01, 0.01, 0.01]) == 0.0  # zero stdev guarded
    assert sharpe([0.02, 0.0, 0.01], rf_annual=0.0) > 0


def test_load_reports_all_errors(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("date,close\n2026-01-01,10\n2026-01-01,11\nxx,5\n2026-01-03,-2\n")
    with pytest.raises(PriceError) as e:
        load_prices(str(p))
    msg = str(e.value)
    assert "duplicate" in msg and "unparseable" in msg and "> 0" in msg


def test_load_sorts_rows(tmp_path):
    p = tmp_path / "p.csv"
    p.write_text("date,close\n2026-01-03,3\n2026-01-01,1\n2026-01-02,2\n")
    assert [c for _, c in load_prices(str(p))] == [1, 2, 3]


def test_summarize_sample_file():
    s = summarize(load_prices("data/prices.csv"), rf_annual=0.04)
    assert s["days"] == 15 and s["total_return"] == pytest.approx(0.083)
    assert s["max_drawdown"] == pytest.approx(93.5 / 104.5 - 1, abs=1e-4)
    assert s["dd_peak"] == "2026-11-04" and s["dd_recovered"] == "2026-11-13"
