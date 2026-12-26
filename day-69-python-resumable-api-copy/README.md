# Day 69 - Python: API copy that can resume

Many APIs send data one page at a time. This tool copies every page into SQLite. If it stops halfway, the next run continues from the last saved page.

```mermaid
flowchart TD
  A[Read the bookmark] --> B[Get one page]
  B --> C{Page OK?}
  C -- No --> E[Stop with an error<br/>Saved pages stay]
  C -- Yes --> D[Save rows + bookmark<br/>in one transaction]
  D --> F{More pages?}
  F -- Yes --> B
  F -- No --> G[Finished]
```

## How it works
1. Each page includes a `next_cursor`, which points to the next page. `null` means the end.
2. The tool saves that cursor as a bookmark.
3. The rows and the bookmark are saved together, or not at all.
4. The next run starts from the bookmark.
5. The key is `(ticker, trade_date)`, so copying a page twice makes no duplicates.

## Run (Python 3.11+)
```bash
pip install -r requirements.txt
python copy_api.py --stop-after 2
python copy_api.py
python -m pytest -q
```

The first command pretends to crash after 2 pages. The second copies the rest. The practice API starts by itself, and its prices are made up.

Exit codes: `0` finished, `1` stopped early, `2` API error.

## Good to know
- A finished copy stays finished. Use `--restart` to copy from page 1 again.
- Some APIs expire old cursors. If a resume fails for that reason, use `--restart`.
- `--url` works only with APIs that use this page format. For another API, change `fetch_page`.
- Run one copy at a time for each database file.

## Try this
`fetch_page` gives up on the first error. Make it try up to 3 times, with a short wait between tries. Then write a test where the first try fails and the second works.
