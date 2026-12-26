import sqlite3
import threading

import pytest

import copy_api
from copy_api import ApiError, copy_all, fetch_page, main, open_db
from fake_api import make_server

PAGES = {
    None: ([("AAPL", "2026-01-05", 100.0)], "p2"),
    "p2": ([("AAPL", "2026-01-06", 101.0)], "p3"),
    "p3": ([("AAPL", "2026-01-07", 102.0)], None),
}


@pytest.fixture
def db():
    connection = open_db(":memory:")
    yield connection
    connection.close()


def count(db):
    return db.execute("SELECT COUNT(*) FROM prices").fetchone()[0]


def test_copies_every_page(db):
    assert copy_all(db, "s", PAGES.get) == (3, True)
    assert count(db) == 3


def test_resume_asks_only_for_the_missing_page(db):
    assert copy_all(db, "s", PAGES.get, stop_after=2) == (2, False)
    asked = []

    def fetch(cursor):
        asked.append(cursor)
        return PAGES[cursor]

    assert copy_all(db, "s", fetch) == (1, True)
    assert asked == ["p3"]
    assert count(db) == 3


def test_failed_page_keeps_earlier_pages(db):
    def fetch(cursor):
        if cursor == "p2":
            raise ApiError("down")
        return PAGES[cursor]

    with pytest.raises(ApiError):
        copy_all(db, "s", fetch)
    assert count(db) == 1
    assert copy_all(db, "s", PAGES.get) == (2, True)


def test_rows_roll_back_if_bookmark_fails(db):
    db.execute("""CREATE TRIGGER boom BEFORE INSERT ON progress
                  BEGIN SELECT RAISE(ABORT, 'boom'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        copy_all(db, "s", PAGES.get)
    assert count(db) == 0


def test_repeated_cursor_is_an_error(db):
    with pytest.raises(ApiError, match="repeated"):
        copy_all(db, "s", lambda cursor: ([], "same"))


def test_finished_copy_does_nothing(db):
    copy_all(db, "s", PAGES.get)
    assert copy_all(db, "s", PAGES.get) == (0, True)


@pytest.mark.parametrize("body", [
    "not json",
    '{"items": []}',
    '{"items": [], "next_cursor": 5}',
    '{"items": [{"ticker": "AAPL"}], "next_cursor": null}',
])
def test_bad_page_is_rejected(monkeypatch, body):
    import io
    monkeypatch.setattr(copy_api, "urlopen", lambda *a, **k: io.StringIO(body))
    with pytest.raises(ApiError):
        fetch_page("http://example.test/prices", None)


def test_reads_the_practice_api_over_http():
    server = make_server()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/prices"
        rows, cursor = fetch_page(url, "6")
        assert rows == [("AAPL", "2026-01-08", 102.0)]
        assert cursor is None
    finally:
        server.shutdown()
        server.server_close()


def test_cli_crash_resume_restart(tmp_path, capsys):
    path = str(tmp_path / "test.db")
    assert main(["--db", path, "--stop-after", "2"]) == 1
    assert "2 pages this run, 4 rows" in capsys.readouterr().out
    assert main(["--db", path]) == 0
    assert "2 pages this run, 7 rows" in capsys.readouterr().out
    assert main(["--db", path, "--restart"]) == 0
    assert "4 pages this run, 7 rows" in capsys.readouterr().out
