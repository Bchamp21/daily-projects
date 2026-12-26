"""A tiny practice API. It serves made-up prices, two rows per page."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

ROWS = [
    {"ticker": ticker, "trade_date": f"2026-01-0{day}", "close": close}
    for ticker, day, close in [
        ("AAPL", 5, 100.0), ("MSFT", 5, 200.0),
        ("AAPL", 6, 101.5), ("MSFT", 6, 198.0),
        ("AAPL", 7, 103.0), ("MSFT", 7, 201.0),
        ("AAPL", 8, 102.0),
    ]
]
PAGE_SIZE = 2


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        query = parse_qs(urlsplit(self.path).query)
        start = int(query.get("cursor", ["0"])[0])
        end = start + PAGE_SIZE
        page = {
            "items": ROWS[start:end],
            "next_cursor": str(end) if end < len(ROWS) else None,
        }
        body = json.dumps(page).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # keep the terminal quiet


def make_server():
    """Port 0 asks the computer for any free port."""
    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)
