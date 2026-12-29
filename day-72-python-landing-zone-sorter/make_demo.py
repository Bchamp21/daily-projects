"""Make a demo landing zone with good, duplicate and bad files."""
import sys
from pathlib import Path

H = "ticker,trade_date,open,high,low,close,volume\n"
FILES = {
    "prices_MSFT_20261228.csv": H + "MSFT,2026-12-28,480,485,478,483,1000\n",
    "prices_AAPL_20261228.csv": H + "AAPL,2026-12-28,250,252,249,251,2000\n",
    "copy_of_msft.csv":         H + "MSFT,2026-12-28,480,485,478,483,1000\n",
    "prices_MSFT_20261229.csv": H + "MSFT,2026-12-28,480,485,478,483,1000\n",
    "prices_NVDA_20261399.csv": H + "NVDA,2026-13-99,1,1,1,1,1\n",
    "prices_TSLA_20261228.csv": "symbol,date,price\nTSLA,2026-12-28,400\n",
}

def make(root: Path) -> None:
    inbox = root / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    for name, text in FILES.items():
        (inbox / name).write_text(text, encoding="utf-8")

if __name__ == "__main__":
    make(Path(sys.argv[1] if len(sys.argv) > 1 else "demo_zone"))
    print("demo files written")
