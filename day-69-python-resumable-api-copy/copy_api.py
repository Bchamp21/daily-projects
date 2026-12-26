"""Copy every page of an API into SQLite, and resume after a crash."""
import argparse
import json
import sqlite3
import sys
import threading
from http.client import HTTPException
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import urlopen

from fake_api import make_server


class ApiError(Exception):
    """The API failed or sent a page we can't trust."""


def fetch_page(url, cursor):
    """Get one page. Return (rows, next_cursor)."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise ApiError("the URL must start with http:// or https://")
    query = parse_qsl(parts.query)
    if cursor is not None:
        query.append(("cursor", cursor))
    page_url = urlunsplit(parts._replace(query=urlencode(query)))
    try:
        with urlopen(page_url, timeout=10) as response:
            page = json.load(response)
    except (OSError, HTTPException, ValueError) as error:
        raise ApiError(f"could not read the page: {error}") from error

    # A missing next_cursor must not look like "the last page".
    if not isinstance(page, dict) or "items" not in page or "next_cursor" not in page:
        raise ApiError("page needs 'items' and 'next_cursor'")
    next_cursor = page["next_cursor"]
    if next_cursor is not None and (not isinstance(next_cursor, str) or not next_cursor):
        raise ApiError("next_cursor must be text or null")
    try:
        rows = [(r["ticker"], r["trade_date"], float(r["close"])) for r in page["items"]]
    except (KeyError, TypeError, ValueError) as error:
        raise ApiError(f"bad row in page: {error!r}") from error
    return rows, next_cursor


def open_db(path):
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS prices (
            ticker TEXT NOT NULL, trade_date TEXT NOT NULL, close REAL NOT NULL,
            PRIMARY KEY (ticker, trade_date)
        );
        CREATE TABLE IF NOT EXISTS progress (
            source TEXT PRIMARY KEY, next_cursor TEXT, done INTEGER NOT NULL
        );
    """)
    return db


def save_page(db, source, rows, next_cursor):
    """Save the rows AND the bookmark together, or save neither."""
    with db:
        db.executemany(
            """INSERT INTO prices VALUES (?, ?, ?)
               ON CONFLICT (ticker, trade_date) DO UPDATE SET close = excluded.close""",
            rows,
        )
        db.execute(
            """INSERT INTO progress VALUES (?, ?, ?)
               ON CONFLICT (source) DO UPDATE
               SET next_cursor = excluded.next_cursor, done = excluded.done""",
            (source, next_cursor, int(next_cursor is None)),
        )


def copy_all(db, source, fetch, stop_after=None):
    """Copy pages until the end. Return (pages_copied, finished)."""
    saved = db.execute(
        "SELECT next_cursor, done FROM progress WHERE source = ?", (source,)
    ).fetchone()
    cursor, done = saved if saved else (None, 0)
    seen = {cursor}
    pages = 0
    while not done:
        if pages == stop_after:
            return pages, False
        rows, next_cursor = fetch(cursor)
        if next_cursor is not None and next_cursor in seen:
            raise ApiError(f"the API repeated cursor {next_cursor!r}")
        save_page(db, source, rows, next_cursor)
        pages += 1
        print(f"Saved {len(rows)} rows. Bookmark: {next_cursor or 'end'}")
        seen.add(next_cursor)
        cursor, done = next_cursor, next_cursor is None
    return pages, True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="API address (default: built-in practice API)")
    parser.add_argument("--db", default="prices.db")
    parser.add_argument("--stop-after", type=int, help="pretend to crash after N pages")
    parser.add_argument("--restart", action="store_true", help="start again from page 1")
    args = parser.parse_args(argv)

    source = args.url or "practice"
    server = None
    db = open_db(args.db)
    try:
        url = args.url
        if url is None:
            server = make_server()
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/prices"
        if args.restart:
            with db:
                db.execute("DELETE FROM progress WHERE source = ?", (source,))
        pages, finished = copy_all(db, source, lambda c: fetch_page(url, c), args.stop_after)
        total = db.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
        status = "Finished" if finished else "Stopped early"
        print(f"{status}: {pages} pages this run, {total} rows in the table")
        return 0 if finished else 1
    except ApiError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    finally:
        db.close()
        if server:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    sys.exit(main())
