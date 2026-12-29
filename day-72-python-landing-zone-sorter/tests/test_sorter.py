import json
from pathlib import Path

import pytest

from make_demo import make
from sorter import check_name, main, sort_inbox


def by_file(results):
    return {r["file"]: r for r in results}


def test_check_name():
    assert check_name("prices_MSFT_20261228.csv") == ("MSFT", "2026-12-28")
    assert "bad name" in check_name("msft.csv")
    assert check_name("prices_NVDA_20261399.csv") == "bad date in name"


def test_demo_sorting(tmp_path):
    make(tmp_path)
    r = by_file(sort_inbox(tmp_path))
    assert r["prices_AAPL_20261228.csv"]["status"] == "accepted"
    assert r["prices_MSFT_20261228.csv"]["status"] == "accepted"
    assert r["copy_of_msft.csv"]["status"] == "rejected"          # bad name wins
    assert r["prices_MSFT_20261229.csv"]["status"] == "duplicate"   # same bytes, new name
    assert r["prices_NVDA_20261399.csv"]["reason"] == "bad date in name"
    assert "bad header" in r["prices_TSLA_20261228.csv"]["reason"]
    assert (tmp_path / "accepted/2026-12-28/prices_MSFT_20261228.csv").exists()
    assert not any((tmp_path / "inbox").iterdir())


def test_resend_same_content_is_duplicate(tmp_path):
    make(tmp_path)
    sort_inbox(tmp_path)
    src = tmp_path / "accepted/2026-12-28/prices_MSFT_20261228.csv"
    (tmp_path / "inbox" / src.name).write_bytes(src.read_bytes())  # source resends it
    r = sort_inbox(tmp_path)
    assert r[0]["status"] == "duplicate"
    assert (tmp_path / "duplicate" / src.name).exists()


def test_changed_content_same_name_is_kept_not_overwritten(tmp_path):
    make(tmp_path)
    sort_inbox(tmp_path)
    name = "prices_MSFT_20261228.csv"
    (tmp_path / "inbox" / name).write_text(
        "ticker,trade_date,open,high,low,close,volume\nMSFT,2026-12-28,480,486,478,484,1100\n")
    r = sort_inbox(tmp_path)
    assert r[0]["status"] == "accepted"
    assert (tmp_path / "accepted/2026-12-28/prices_MSFT_20261228.1.csv").exists()


def test_manifest_has_one_line_per_file(tmp_path):
    make(tmp_path)
    sort_inbox(tmp_path)
    lines = (tmp_path / "manifest.jsonl").read_text().splitlines()
    assert len(lines) == 6
    assert all(len(json.loads(l)["sha256"]) == 64 for l in lines)


def test_exit_codes(tmp_path, capsys):
    assert main([str(tmp_path / "nope")]) == 2
    make(tmp_path)
    assert main([str(tmp_path)]) == 1      # some files rejected
    for f in (tmp_path / "inbox").iterdir():
        f.unlink()
    good = tmp_path / "inbox" / "prices_IBM_20261228.csv"
    good.write_text("ticker,trade_date,open,high,low,close,volume\nIBM,2026-12-28,1,1,1,1,1\n")
    assert main([str(tmp_path)]) == 0
