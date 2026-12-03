from datetime import date

import pytest

from tradecal import check, load_rows, runs
from tradecal.cli import main


def write(tmp_path, text):
    p = tmp_path / "prices.csv"
    p.write_text(text)
    return p


def test_check_finds_missing_closed_and_dupes():
    rows = {"MSFT": [date(2026, 11, 23), date(2026, 11, 24), date(2026, 11, 26),
                     date(2026, 11, 27), date(2026, 11, 27)]}
    (r,) = check(rows)
    assert r.missing == [date(2026, 11, 25)]
    assert r.closed_day_rows == [(date(2026, 11, 26), "Thanksgiving")]
    assert r.duplicates == [date(2026, 11, 27)]
    assert not r.ok


def test_holiday_is_not_a_gap():
    rows = {"AAPL": [date(2026, 11, 25), date(2026, 11, 27)]}
    assert check(rows)[0].ok


def test_runs_span_weekends():
    days = [date(2026, 11, 20), date(2026, 11, 23), date(2026, 11, 25)]
    assert runs(days) == [(date(2026, 11, 20), date(2026, 11, 23)),
                          (date(2026, 11, 25), date(2026, 11, 25))]


def test_start_end_window_finds_leading_gap():
    (r,) = check({"AAPL": [date(2026, 11, 3)]}, start=date(2026, 11, 2), end=date(2026, 11, 3))
    assert r.missing == [date(2026, 11, 2)]


def test_load_rows_errors(tmp_path):
    with pytest.raises(ValueError, match="columns"):
        load_rows(write(tmp_path, "symbol,day\nAAPL,2026-11-02\n"))
    with pytest.raises(ValueError, match="line 3"):
        load_rows(write(tmp_path, "ticker,date\nAAPL,2026-11-02\nAAPL,11/03/2026\n"))


def test_cli_exit_codes(tmp_path, capsys):
    good = write(tmp_path, "ticker,date\naapl,2026-11-25\naapl,2026-11-27\n")
    assert main(["gaps", str(good)]) == 0
    assert "AAPL" in capsys.readouterr().out
    bad = write(tmp_path, "ticker,date\nAAPL,2026-11-23\nAAPL,2026-11-27\n")
    assert main(["gaps", str(bad)]) == 1
    assert "2026-11-24..2026-11-25" in capsys.readouterr().out
    assert main(["gaps", str(tmp_path / "nope.csv")]) == 2


def test_cli_is_open_and_add(capsys):
    main(["is-open", "2026-11-26"])
    assert "CLOSED (Thanksgiving)" in capsys.readouterr().out
    main(["add", "2026-11-25", "1"])
    assert capsys.readouterr().out.strip() == "2026-11-27"
