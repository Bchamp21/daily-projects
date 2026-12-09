import json
from pathlib import Path

from safeexport import export_partitions, verify
from safeexport.cli import main
from safeexport.export import load_rows

DATA = Path(__file__).parent.parent / "data" / "prices.csv"


def exported(tmp_path):
    out = tmp_path / "out"
    export_partitions(load_rows(DATA), out)
    return out


def test_export_layout_and_manifest(tmp_path):
    out = exported(tmp_path)
    m = json.loads((out / "_manifest.json").read_text())
    assert sorted(m["files"]) == [f"date=2026-12-0{d}/part-000.csv" for d in (1, 2, 3)]
    assert m["total_rows"] == 7
    assert m["files"]["date=2026-12-03/part-000.csv"]["rows"] == 3
    assert (out / "_SUCCESS").exists()


def test_rerun_is_deterministic(tmp_path):
    a = export_partitions(load_rows(DATA), tmp_path / "a")
    b = export_partitions(list(reversed(load_rows(DATA))), tmp_path / "b")
    assert a == b  # same bytes, same checksums, whatever the input order


def test_verify_ok(tmp_path):
    r = verify(exported(tmp_path))
    assert r["status"] == "OK" and r["problems"] == [] and r["rows"] == 7


def test_detects_corrupt_file(tmp_path):
    out = exported(tmp_path)
    f = out / "date=2026-12-02/part-000.csv"
    f.write_text(f.read_text().replace("241.02", "999.99"))
    r = verify(out)
    assert r["status"] == "CORRUPT"
    assert r["problems"] == ["CHECKSUM date=2026-12-02/part-000.csv"]


def test_detects_missing_and_extra(tmp_path):
    out = exported(tmp_path)
    (out / "date=2026-12-01/part-000.csv").unlink()
    (out / "date=2026-12-04").mkdir()
    (out / "date=2026-12-04/part-000.csv").write_text("ticker,close\n")
    r = verify(out)
    assert r["problems"] == ["MISSING date=2026-12-01/part-000.csv",
                             "EXTRA date=2026-12-04/part-000.csv"]


def test_no_success_marker_is_incomplete(tmp_path):
    out = exported(tmp_path)
    (out / "_SUCCESS").unlink()
    assert verify(out)["status"] == "INCOMPLETE"


def test_bad_manifest_is_incomplete(tmp_path):
    out = exported(tmp_path)
    (out / "_manifest.json").write_text("{not json")
    assert verify(out)["status"] == "INCOMPLETE"


def test_cli_exit_codes(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["export", str(DATA), str(out)]) == 0
    assert main(["verify", str(out)]) == 0
    (out / "date=2026-12-03/part-000.csv").write_text("broken")
    assert main(["verify", str(out)]) == 1
    (out / "_SUCCESS").unlink()
    assert main(["verify", str(out)]) == 2
    assert "INCOMPLETE" in capsys.readouterr().out
