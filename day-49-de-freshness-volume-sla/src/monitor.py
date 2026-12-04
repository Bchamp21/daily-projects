"""Freshness + volume SLA monitor for the stock lakehouse (Bronze -> Silver -> Gold).

Pure Python core so it is testable anywhere; jobs/monitor_job.py feeds it from Databricks.
"""
from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta

OK, WARN, BREACH, BLOCKED = "OK", "WARN", "BREACH", "BLOCKED_UPSTREAM"
SEVERITY = {OK: 0, BLOCKED: 0, WARN: 1, BREACH: 2}


@dataclass
class TableSLA:
    name: str
    max_lag_minutes: int            # freshness SLA
    min_rows: int = 1               # hard floor for today's load
    z_threshold: float = 3.5        # robust z-score limit for volume
    min_history: int = 5            # days needed before volume check counts
    depends_on: list[str] = field(default_factory=list)


@dataclass
class TableStats:
    last_commit: datetime | None    # from DESCRIBE HISTORY
    rows_today: int
    history: list[int]              # daily row counts, previous days


@dataclass
class Result:
    table: str
    status: str
    reasons: list[str]
    lag_minutes: float | None = None
    robust_z: float | None = None


def check_freshness(sla: TableSLA, stats: TableStats, now: datetime) -> tuple[str, str | None, float | None]:
    if stats.last_commit is None:
        return BREACH, "no commits found", None
    lag = (now - stats.last_commit) / timedelta(minutes=1)
    if lag < 0:
        return WARN, f"commit is {-lag:.0f} min in the future (clock skew?)", lag
    if lag > sla.max_lag_minutes:
        return BREACH, f"stale: {lag:.0f} min > SLA {sla.max_lag_minutes} min", lag
    return OK, None, lag


def robust_z(value: float, history: list[int]) -> float:
    """Median/MAD z-score: one bad day in history can't hide a new bad day."""
    med = statistics.median(history)
    mad = statistics.median(abs(x - med) for x in history)
    if mad == 0:
        return 0.0 if value == med else float("inf") * (1 if value > med else -1)
    return 0.6745 * (value - med) / mad


def check_volume(sla: TableSLA, stats: TableStats) -> tuple[str, str | None, float | None]:
    if stats.rows_today < sla.min_rows:
        return BREACH, f"rows {stats.rows_today} < floor {sla.min_rows}", None
    if len(stats.history) < sla.min_history:
        return WARN, f"only {len(stats.history)} days of history; volume check skipped", None
    z = robust_z(stats.rows_today, stats.history)
    if abs(z) > sla.z_threshold:
        direction = "drop" if z < 0 else "spike"
        return WARN, f"volume {direction}: {stats.rows_today} rows (z={z:.1f})", z
    return OK, None, z


def topo_order(slas: dict[str, TableSLA]) -> list[str]:
    order, state = [], {}

    def visit(n: str) -> None:
        if state.get(n) == 1:
            raise ValueError(f"cycle at {n}")
        if state.get(n) == 2:
            return
        state[n] = 1
        for up in slas[n].depends_on:
            if up not in slas:
                raise ValueError(f"{n} depends on unknown table {up}")
            visit(up)
        state[n] = 2
        order.append(n)

    for n in slas:
        visit(n)
    return order


def evaluate(slas: dict[str, TableSLA], stats: dict[str, TableStats], now: datetime) -> list[Result]:
    """Check every table upstream-first. If an upstream breached, a downstream
    breach is reported as BLOCKED_UPSTREAM so on-call gets ONE root-cause alert."""
    results: dict[str, Result] = {}
    for name in topo_order(slas):
        sla = slas[name]
        if name not in stats:
            results[name] = Result(name, BREACH, ["no stats collected"])
            continue
        f_status, f_reason, lag = check_freshness(sla, stats[name], now)
        v_status, v_reason, z = check_volume(sla, stats[name])
        status = max((f_status, v_status), key=SEVERITY.get)
        reasons = [r for r in (f_reason, v_reason) if r]
        bad_ups = [u for u in sla.depends_on if results[u].status in (BREACH, BLOCKED)]
        if bad_ups and status == BREACH:
            status = BLOCKED
            reasons = [f"upstream not healthy: {', '.join(bad_ups)}"] + reasons
        results[name] = Result(name, status, reasons, lag, z)
    return [results[n] for n in topo_order(slas)]


def exit_code(results: list[Result]) -> int:
    return max((SEVERITY[r.status] for r in results), default=0)


def format_report(results: list[Result]) -> str:
    lines = [f"{'table':<28}{'status':<18}detail"]
    for r in results:
        lines.append(f"{r.table:<28}{r.status:<18}{'; '.join(r.reasons) or '-'}")
    return "\n".join(lines)


def load_snapshot(path: str) -> tuple[dict[str, TableSLA], dict[str, TableStats], datetime]:
    data = json.loads(open(path, encoding="utf-8").read())
    slas = {t["name"]: TableSLA(**t) for t in data["slas"]}
    stats = {
        n: TableStats(
            datetime.fromisoformat(s["last_commit"]) if s.get("last_commit") else None,
            s["rows_today"], s.get("history", []),
        )
        for n, s in data["stats"].items()
    }
    return slas, stats, datetime.fromisoformat(data["now"])
