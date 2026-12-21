"""Unit & CLI tests for Day 64 rolling volatility & max drawdown Gold metrics."""

from __future__ import annotations

import math
import statistics
from pathlib import Path

import pytest

from src.risk_metrics import PriceRow, compute_risk_metrics, load_prices, main

DATA_CSV = Path(__file__).resolve().parent.parent / "data" / "prices.csv"


def test_drawdown_peak_and_recovery() -> None:
    rows = [
        PriceRow("MSFT", "2026-10-01", 100.0),
        PriceRow("MSFT", "2026-10-02", 90.0),   # -10% dd, 1 day underwater
        PriceRow("MSFT", "2026-10-03", 80.0),   # -20% dd, 2 days underwater
        PriceRow("MSFT", "2026-10-04", 95.0),   # -5% dd, 3 days underwater, max_dd stays -20%
        PriceRow("MSFT", "2026-10-05", 105.0),  # new peak -> dd=0, days_underwater=0
    ]
    out = compute_risk_metrics(rows, vol_window=3, dd_alert=-0.15, vol_alert=5.0)

    assert [r.running_peak for r in out] == [100.0, 100.0, 100.0, 100.0, 105.0]
    assert [round(r.drawdown, 4) for r in out] == [0.0, -0.1, -0.2, -0.05, 0.0]
    assert [round(r.max_drawdown, 4) for r in out] == [0.0, -0.1, -0.2, -0.2, -0.2]
    assert [r.days_underwater for r in out] == [0, 1, 2, 3, 0]
    assert out[2].risk_flag == "ALERT"
    assert out[4].risk_flag == "OK"


def test_rolling_volatility_warmup_and_math() -> None:
    closes = [100.0, 102.0, 101.0, 104.0, 103.0]
    rows = [PriceRow("AAPL", f"2026-10-0{i + 1}", c) for i, c in enumerate(closes)]
    out = compute_risk_metrics(rows, vol_window=3, dd_alert=-0.50, vol_alert=10.0)

    # First day has no return; days 2 and 3 have only 1 and 2 returns -> NULL warm-up
    assert out[0].daily_return is None
    assert out[0].rolling_vol_ann is None
    assert out[1].rolling_vol_ann is None
    assert out[2].rolling_vol_ann is None

    # Day 4 has 3 returns: r1, r2, r3
    r1 = (102.0 - 100.0) / 100.0
    r2 = (101.0 - 102.0) / 102.0
    r3 = (104.0 - 101.0) / 101.0
    expected_vol = statistics.stdev([r1, r2, r3]) * math.sqrt(252)
    assert out[3].rolling_vol_ann == pytest.approx(expected_vol, rel=1e-9)

    # Day 5 shifts the window to [r2, r3, r4]
    r4 = (103.0 - 104.0) / 104.0
    expected_vol_5 = statistics.stdev([r2, r3, r4]) * math.sqrt(252)
    assert out[4].rolling_vol_ann == pytest.approx(expected_vol_5, rel=1e-9)


def test_ticker_isolation() -> None:
    rows = [
        PriceRow("AAA", "2026-10-01", 100.0),
        PriceRow("BBB", "2026-10-01", 500.0),
        PriceRow("AAA", "2026-10-02", 110.0),
        PriceRow("BBB", "2026-10-02", 400.0),
    ]
    out = compute_risk_metrics(rows, vol_window=2)
    aaa = [r for r in out if r.ticker == "AAA"]
    bbb = [r for r in out if r.ticker == "BBB"]

    assert aaa[-1].running_peak == 110.0
    assert aaa[-1].drawdown == 0.0
    assert bbb[-1].running_peak == 500.0
    assert bbb[-1].drawdown == pytest.approx(-0.20)


def test_dedupe_keeps_latest_ingested_at() -> None:
    rows = [
        PriceRow("NVDA", "2026-10-05", 118.0, "2026-10-05T21:00:00Z"),
        PriceRow("NVDA", "2026-10-05", 115.0, "2026-10-05T22:00:00Z"),
        PriceRow("NVDA", "2026-10-05", 120.0, "2026-10-05T20:00:00Z"),
    ]
    out = compute_risk_metrics(rows, vol_window=2)
    assert len(out) == 1
    assert out[0].close == 115.0


def test_non_positive_price_rejected() -> None:
    with pytest.raises(ValueError, match="non-positive"):
        compute_risk_metrics([PriceRow("BAD", "2026-10-01", 0.0)], vol_window=2)


def test_constant_prices_zero_vol_and_zero_drawdown() -> None:
    rows = [PriceRow("FLAT", f"2026-10-0{i + 1}", 50.0) for i in range(4)]
    out = compute_risk_metrics(rows, vol_window=3)
    assert all(r.drawdown == 0.0 for r in out)
    assert all(r.days_underwater == 0 for r in out)
    assert out[-1].rolling_vol_ann == 0.0


def test_cli_exit_codes() -> None:
    # Default sample data has NVDA down -20% from 125 -> 100, triggering exit 2
    assert len(load_prices(DATA_CSV)) == 21
    assert main([str(DATA_CSV), "--window", "5", "--dd-alert", "-0.15", "--vol-alert", "0.40"]) == 2
    # Relaxed thresholds -> exit 0
    assert main([str(DATA_CSV), "--window", "5", "--dd-alert", "-0.50", "--vol-alert", "2.00"]) == 0
