from datetime import datetime, timedelta
from pathlib import Path

import pytest

from src.cli import main
from src.monitor import (BLOCKED, BREACH, OK, WARN, TableSLA, TableStats, check_freshness,
                         check_volume, evaluate, exit_code, robust_z, topo_order)

NOW = datetime(2026, 12, 3, 18, 0)
HIST = [100, 102, 98, 101, 99, 100]


def stats(lag_min=5, rows=100, history=HIST):
    return TableStats(NOW - timedelta(minutes=lag_min), rows, list(history))


def test_fresh_table_ok():
    s, _, lag = check_freshness(TableSLA("t", 30), stats(10), NOW)
    assert s == OK and lag == 10


def test_stale_table_breach():
    s, reason, _ = check_freshness(TableSLA("t", 30), stats(31), NOW)
    assert s == BREACH and "stale" in reason


def test_never_written_breach():
    s, reason, _ = check_freshness(TableSLA("t", 30), TableStats(None, 0, []), NOW)
    assert s == BREACH and "no commits" in reason


def test_future_commit_warns_clock_skew():
    s, reason, _ = check_freshness(TableSLA("t", 30), stats(-10), NOW)
    assert s == WARN and "skew" in reason


def test_robust_z_ignores_one_outlier_in_history():
    # history has one huge day; mean/std would hide a drop, median/MAD doesn't
    history = [100, 101, 99, 100, 5000, 100]
    assert robust_z(50, history) < -3.5


def test_flat_history_any_change_is_infinite():
    assert robust_z(6, [5, 5, 5]) == float("inf")
    assert robust_z(5, [5, 5, 5]) == 0.0


def test_volume_drop_and_spike_warn():
    sla = TableSLA("t", 30)
    s, r, _ = check_volume(sla, stats(rows=40))
    assert s == WARN and "drop" in r
    s, r, _ = check_volume(sla, stats(rows=400))
    assert s == WARN and "spike" in r
    assert check_volume(sla, stats(rows=101))[0] == OK


def test_below_floor_is_breach():
    assert check_volume(TableSLA("t", 30, min_rows=50), stats(rows=10))[0] == BREACH


def test_short_history_skips_volume_check():
    s, r, z = check_volume(TableSLA("t", 30), stats(rows=999, history=[100, 100]))
    assert s == WARN and "skipped" in r and z is None


def test_upstream_breach_marks_downstream_blocked_not_breach():
    slas = {
        "bronze": TableSLA("bronze", 30),
        "silver": TableSLA("silver", 60, depends_on=["bronze"]),
        "gold": TableSLA("gold", 90, depends_on=["silver"]),
    }
    st = {"bronze": stats(45), "silver": stats(75), "gold": stats(100)}
    res = {r.table: r for r in evaluate(slas, st, NOW)}
    assert res["bronze"].status == BREACH
    assert res["silver"].status == BLOCKED and "bronze" in res["silver"].reasons[0]
    assert res["gold"].status == BLOCKED  # blocked propagates down the chain


def test_downstream_own_breach_when_upstream_healthy():
    slas = {"bronze": TableSLA("bronze", 30), "silver": TableSLA("silver", 60, depends_on=["bronze"])}
    res = {r.table: r for r in evaluate(slas, {"bronze": stats(5), "silver": stats(90)}, NOW)}
    assert res["silver"].status == BREACH


def test_missing_stats_is_breach():
    res = evaluate({"t": TableSLA("t", 30)}, {}, NOW)
    assert res[0].status == BREACH


def test_topo_order_upstream_first_and_cycle_detected():
    slas = {"gold": TableSLA("gold", 1, depends_on=["silver"]),
            "silver": TableSLA("silver", 1, depends_on=["bronze"]),
            "bronze": TableSLA("bronze", 1)}
    assert topo_order(slas) == ["bronze", "silver", "gold"]
    with pytest.raises(ValueError, match="cycle"):
        topo_order({"a": TableSLA("a", 1, depends_on=["b"]), "b": TableSLA("b", 1, depends_on=["a"])})
    with pytest.raises(ValueError, match="unknown"):
        topo_order({"a": TableSLA("a", 1, depends_on=["zzz"])})


def test_exit_codes():
    slas = {"t": TableSLA("t", 30)}
    assert exit_code(evaluate(slas, {"t": stats()}, NOW)) == 0
    assert exit_code(evaluate(slas, {"t": stats(rows=400)}, NOW)) == 1
    assert exit_code(evaluate(slas, {"t": stats(99)}, NOW)) == 2


def test_cli_on_sample_snapshot(capsys):
    snap = Path(__file__).parent.parent / "sample_snapshot.json"
    code = main([str(snap)])
    out = capsys.readouterr().out
    assert code == 2
    assert "market.silver.ticks" in out and "BREACH" in out
    assert "BLOCKED_UPSTREAM" in out          # gold blocked by silver
    assert "volume drop" in out               # news_sentiment 3 rows vs ~40


def test_cli_usage():
    assert main([]) == 64
