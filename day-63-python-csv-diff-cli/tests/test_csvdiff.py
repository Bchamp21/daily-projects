from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from csvdiff import InputValidationError, diff_csv

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def write_csv(path: Path, text: str) -> Path:
    path.write_text(text.strip() + "\n", encoding="utf-8")
    return path


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT / "src")}
    return subprocess.run(
        [sys.executable, "-m", "csvdiff", *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=PROJECT_ROOT,
    )


def test_identical_snapshots_have_no_changes(tmp_path: Path) -> None:
    content = """
    ticker,trade_date,close
    AAPL,2026-12-18,228.50
    MSFT,2026-12-18,430.10
    """
    old_p = write_csv(tmp_path / "old.csv", content)
    new_p = write_csv(tmp_path / "new.csv", content)

    report = diff_csv(old_p, new_p, key_cols=["ticker", "trade_date"])
    assert not report.has_changes
    assert report.unchanged_count == 2


def test_detects_added_removed_changed_and_unchanged(tmp_path: Path) -> None:
    old_p = write_csv(
        tmp_path / "old.csv",
        """
        ticker,trade_date,close,volume
        AAPL,2026-12-18,228.50,41000000
        MSFT,2026-12-18,430.10,22000000
        NVDA,2026-12-18,138.40,65000000
        """,
    )
    new_p = write_csv(
        tmp_path / "new.csv",
        """
        ticker,trade_date,close,volume
        AAPL,2026-12-18,228.50,41000000
        MSFT,2026-12-18,432.75,22000000
        AMZN,2026-12-18,214.00,31000000
        """,
    )

    report = diff_csv(old_p, new_p, key_cols=["ticker", "trade_date"])
    assert report.has_changes
    assert report.unchanged_count == 1
    assert [r["ticker"] for r in report.added_rows] == ["AMZN"]
    assert [r["ticker"] for r in report.removed_rows] == ["NVDA"]
    assert len(report.changed_rows) == 1
    assert report.changed_rows[0].key == ("MSFT", "2026-12-18")
    assert report.changed_rows[0].changes[0].column == "close"
    assert report.changed_rows[0].changes[0].old == "430.10"
    assert report.changed_rows[0].changes[0].new == "432.75"


def test_ignore_cols_skips_timestamp_noise(tmp_path: Path) -> None:
    old_p = write_csv(
        tmp_path / "old.csv",
        """
        ticker,close,updated_at
        AAPL,228.50,2026-12-18T17:00:00Z
        """,
    )
    new_p = write_csv(
        tmp_path / "new.csv",
        """
        ticker,close,updated_at
        AAPL,228.50,2026-12-18T18:30:00Z
        """,
    )

    report = diff_csv(old_p, new_p, key_cols=["ticker"], ignore_cols=["updated_at"])
    assert not report.has_changes
    assert report.unchanged_count == 1


def test_numeric_tolerance_ignores_float_noise_only(tmp_path: Path) -> None:
    old_p = write_csv(
        tmp_path / "old.csv",
        """
        ticker,close,note
        GOOG,185.20,ok
        MSFT,430.10,ok
        """,
    )
    new_p = write_csv(
        tmp_path / "new.csv",
        """
        ticker,close,note
        GOOG,185.204,ok
        MSFT,430.25,ok
        """,
    )

    report = diff_csv(old_p, new_p, key_cols=["ticker"], tol=0.01)
    assert report.unchanged_count == 1
    assert [rc.key for rc in report.changed_rows] == [("MSFT",)]


def test_non_numeric_values_still_diff_with_tolerance(tmp_path: Path) -> None:
    old_p = write_csv(tmp_path / "old.csv", "ticker,status\nAAPL,OPEN\n")
    new_p = write_csv(tmp_path / "new.csv", "ticker,status\nAAPL,HALTED\n")

    report = diff_csv(old_p, new_p, key_cols=["ticker"], tol=0.01)
    assert len(report.changed_rows) == 1
    assert report.changed_rows[0].changes[0].new == "HALTED"


def test_detects_schema_column_add_and_remove(tmp_path: Path) -> None:
    old_p = write_csv(tmp_path / "old.csv", "ticker,close,legacy\nAAPL,228.50,x\n")
    new_p = write_csv(tmp_path / "new.csv", "ticker,close,currency\nAAPL,228.50,USD\n")

    report = diff_csv(old_p, new_p, key_cols=["ticker"])
    assert report.has_changes
    assert report.added_cols == ("currency",)
    assert report.removed_cols == ("legacy",)
    assert report.unchanged_count == 1


def test_rejects_duplicate_primary_key(tmp_path: Path) -> None:
    old_p = write_csv(
        tmp_path / "old.csv",
        """
        ticker,close
        AAPL,228.50
        AAPL,229.00
        """,
    )
    new_p = write_csv(tmp_path / "new.csv", "ticker,close\nAAPL,228.50\n")

    with pytest.raises(InputValidationError, match="duplicate key"):
        diff_csv(old_p, new_p, key_cols=["ticker"])


def test_rejects_missing_key_column(tmp_path: Path) -> None:
    old_p = write_csv(tmp_path / "old.csv", "symbol,close\nAAPL,228.50\n")
    new_p = write_csv(tmp_path / "new.csv", "ticker,close\nAAPL,228.50\n")

    with pytest.raises(InputValidationError, match="missing key column"):
        diff_csv(old_p, new_p, key_cols=["ticker"])


def test_cli_exit_codes_and_json_output(tmp_path: Path) -> None:
    # Exit 1 when sample snapshots differ (with --ignore and --tol)
    res_diff = run_cli(
        "data/old_prices.csv",
        "data/new_prices.csv",
        "--key",
        "ticker,trade_date",
        "--ignore",
        "updated_at",
        "--tol",
        "0.01",
        "--json",
    )
    assert res_diff.returncode == 1
    payload = json.loads(res_diff.stdout)
    assert payload["summary"] == {"added": 1, "removed": 1, "changed": 1, "unchanged": 2}

    # Exit 0 when identical
    same = write_csv(tmp_path / "same.csv", "ticker,close\nAAPL,100\n")
    res_same = run_cli(str(same), str(same), "--key", "ticker")
    assert res_same.returncode == 0

    # Exit 2 on invalid input (missing key column)
    res_bad = run_cli(str(same), str(same), "--key", "missing_col")
    assert res_bad.returncode == 2
    assert "ERROR:" in res_bad.stderr
