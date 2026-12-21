"""Rolling volatility & max drawdown Gold table reference engine + CLI."""

from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path

TRADING_DAYS_PER_YEAR = 252


@dataclass(frozen=True)
class PriceRow:
    ticker: str
    trade_date: str
    close: float
    ingested_at: str = ""


@dataclass(frozen=True)
class RiskRow:
    ticker: str
    trade_date: str
    close: float
    daily_return: float | None
    running_peak: float
    drawdown: float
    max_drawdown: float
    days_underwater: int
    rolling_vol_ann: float | None
    risk_flag: str


def dedupe_prices(rows: list[PriceRow]) -> list[PriceRow]:
    """Keep the latest ingested_at row per (ticker, trade_date)."""
    latest: dict[tuple[str, str], PriceRow] = {}
    for row in rows:
        if row.close <= 0:
            raise ValueError(
                f"Invalid non-positive close {row.close} for {row.ticker} on {row.trade_date}"
            )
        key = (row.ticker.strip().upper(), row.trade_date.strip())
        normalized = PriceRow(
            ticker=key[0],
            trade_date=key[1],
            close=float(row.close),
            ingested_at=row.ingested_at.strip(),
        )
        prev = latest.get(key)
        if prev is None or normalized.ingested_at >= prev.ingested_at:
            latest[key] = normalized
    return list(latest.values())


def load_prices(csv_path: str | Path) -> list[PriceRow]:
    """Load Silver price rows from CSV."""
    rows: list[PriceRow] = []
    with Path(csv_path).open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for raw in reader:
            rows.append(
                PriceRow(
                    ticker=raw["ticker"],
                    trade_date=raw["trade_date"],
                    close=float(raw["close"]),
                    ingested_at=raw.get("ingested_at", ""),
                )
            )
    return dedupe_prices(rows)


def compute_risk_metrics(
    rows: list[PriceRow],
    vol_window: int = 5,
    dd_alert: float = -0.15,
    vol_alert: float = 0.40,
) -> list[RiskRow]:
    """Compute per-ticker drawdown, days underwater, and rolling annualized volatility."""
    if vol_window < 2:
        raise ValueError("vol_window must be >= 2 for sample standard deviation")
    if dd_alert > 0:
        raise ValueError("dd_alert must be <= 0 (e.g. -0.15 for -15%)")

    clean_rows = dedupe_prices(rows)
    by_ticker: dict[str, list[PriceRow]] = defaultdict(list)
    for row in clean_rows:
        by_ticker[row.ticker].append(row)

    results: list[RiskRow] = []
    ann_factor = math.sqrt(TRADING_DAYS_PER_YEAR)

    for ticker in sorted(by_ticker):
        series = sorted(by_ticker[ticker], key=lambda r: r.trade_date)
        prev_close: float | None = None
        running_peak = 0.0
        max_drawdown = 0.0
        days_underwater = 0
        ret_window: deque[float] = deque(maxlen=vol_window)

        for row in series:
            daily_return: float | None = None
            if prev_close is not None:
                daily_return = (row.close - prev_close) / prev_close
                ret_window.append(daily_return)

            if row.close >= running_peak:
                running_peak = row.close
                days_underwater = 0
            else:
                days_underwater += 1

            drawdown = (row.close - running_peak) / running_peak
            if drawdown < max_drawdown:
                max_drawdown = drawdown

            rolling_vol_ann: float | None = None
            if len(ret_window) == vol_window:
                rolling_vol_ann = statistics.stdev(ret_window) * ann_factor

            breached = drawdown <= dd_alert or (
                rolling_vol_ann is not None and rolling_vol_ann >= vol_alert
            )
            risk_flag = "ALERT" if breached else "OK"

            results.append(
                RiskRow(
                    ticker=ticker,
                    trade_date=row.trade_date,
                    close=row.close,
                    daily_return=daily_return,
                    running_peak=running_peak,
                    drawdown=drawdown,
                    max_drawdown=max_drawdown,
                    days_underwater=days_underwater,
                    rolling_vol_ann=rolling_vol_ann,
                    risk_flag=risk_flag,
                )
            )
            prev_close = row.close

    return results


def latest_by_ticker(rows: list[RiskRow]) -> list[RiskRow]:
    """Return the most recent RiskRow per ticker."""
    latest: dict[str, RiskRow] = {}
    for r in rows:
        latest[r.ticker] = r
    return [latest[t] for t in sorted(latest)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute Gold drawdown & rolling annualized volatility metrics."
    )
    parser.add_argument("prices_csv", help="Path to Silver prices CSV")
    parser.add_argument("--window", type=int, default=5, help="Rolling vol window (default: 5)")
    parser.add_argument(
        "--dd-alert",
        type=float,
        default=-0.15,
        help="Drawdown alert threshold, e.g. -0.15 for -15%% (default: -0.15)",
    )
    parser.add_argument(
        "--vol-alert",
        type=float,
        default=0.40,
        help="Annualized vol alert threshold, e.g. 0.40 for 40%% (default: 0.40)",
    )
    args = parser.parse_args(argv)

    prices = load_prices(args.prices_csv)
    risk_rows = compute_risk_metrics(
        prices,
        vol_window=args.window,
        dd_alert=args.dd_alert,
        vol_alert=args.vol_alert,
    )

    summary = latest_by_ticker(risk_rows)
    print(f"{'TICKER':<8} {'DATE':<12} {'CLOSE':>8} {'DD':>8} {'MAX_DD':>8} {'UNDERW':>7} {'VOL_ANN':>9} {'FLAG':>6}")
    print("-" * 74)
    has_alert = False
    for r in summary:
        vol_str = f"{r.rolling_vol_ann * 100:7.1f}%" if r.rolling_vol_ann is not None else "    NULL"
        if r.risk_flag == "ALERT":
            has_alert = True
        print(
            f"{r.ticker:<8} {r.trade_date:<12} {r.close:8.2f} "
            f"{r.drawdown * 100:7.1f}% {r.max_drawdown * 100:7.1f}% "
            f"{r.days_underwater:7d} {vol_str:>9} {r.risk_flag:>6}"
        )

    return 2 if has_alert else 0


if __name__ == "__main__":
    sys.exit(main())
