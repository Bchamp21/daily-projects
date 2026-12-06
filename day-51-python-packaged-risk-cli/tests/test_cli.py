import json

from stockrisk.cli import main


def test_cli_json_ok(capsys):
    assert main(["data/prices.csv", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["dd_trough"] == "2026-11-09"


def test_cli_drawdown_breach_exit_2(capsys):
    assert main(["data/prices.csv", "--max-dd", "0.05"]) == 2
    assert "BREACH" in capsys.readouterr().err


def test_cli_within_limit(capsys):
    assert main(["data/prices.csv", "--max-dd", "0.20"]) == 0


def test_cli_bad_file_exit_1(tmp_path, capsys):
    p = tmp_path / "x.csv"
    p.write_text("date,close\n2026-01-01,0\n")
    assert main([str(p)]) == 1
    assert "ERROR" in capsys.readouterr().err
    assert main([str(tmp_path / "missing.csv")]) == 1
