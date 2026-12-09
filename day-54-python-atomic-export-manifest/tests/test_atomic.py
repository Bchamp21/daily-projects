import os

import pytest

from safeexport import atomic_write


def test_writes_new_file(tmp_path):
    p = atomic_write(tmp_path / "a" / "x.csv", b"hello")
    assert p.read_bytes() == b"hello"


def test_crash_keeps_old_file_and_no_tmp_left(tmp_path, monkeypatch):
    target = tmp_path / "x.csv"
    target.write_bytes(b"old good data")

    def boom(src, dst):
        raise OSError("disk died mid-rename")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        atomic_write(target, b"new data")
    assert target.read_bytes() == b"old good data"
    assert [p.name for p in tmp_path.iterdir()] == ["x.csv"]  # temp file cleaned up


def test_overwrite_replaces_whole_file(tmp_path):
    t = tmp_path / "x.csv"
    atomic_write(t, b"a much longer first version")
    atomic_write(t, b"short")
    assert t.read_bytes() == b"short"
