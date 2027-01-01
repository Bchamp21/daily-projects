"""Day 75 - tiny SQL linter for pipeline repos.

Usage: python sqllint.py PATH [PATH ...]   (files or folders of .sql)
Exit codes: 0 = clean or warnings only, 1 = at least one error, 2 = bad path.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

ERROR, WARN = "error", "warn"


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    rule: str
    level: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line} {self.rule} {self.level}: {self.message}"


def mask(sql: str) -> str:
    """Blank out comments and string contents, keeping length and newlines.

    Then rules never fire on '-- select *' in a comment or 'delete' inside a string,
    and every position still maps to the same line number.
    """
    out = list(sql)
    i, n = 0, len(sql)
    while i < n:
        two = sql[i:i + 2]
        if two == "--":                       # line comment
            while i < n and sql[i] != "\n":
                out[i] = " "
                i += 1
        elif two == "/*":                     # block comment
            end = sql.find("*/", i + 2)
            end = n if end == -1 else end + 2
            for j in range(i, end):
                if sql[j] != "\n":
                    out[j] = " "
            i = end
        elif sql[i] == "'":                   # string literal ('' is an escaped quote)
            i += 1
            while i < n:
                if sql[i] == "'" and sql[i + 1:i + 2] == "'":
                    out[i] = out[i + 1] = " "
                    i += 2
                elif sql[i] == "'":
                    i += 1
                    break
                else:
                    if sql[i] != "\n":
                        out[i] = " "
                    i += 1
        else:
            i += 1
    return "".join(out)


def statements(masked: str):
    """Yield (start_offset, text) for each statement split on ';'."""
    start = 0
    for part in masked.split(";"):
        if part.strip():
            lead = len(part) - len(part.lstrip())
            yield start + lead, part.strip()
        start += len(part) + 1


SECRET = re.compile(r"(password|pwd|secret|api_key|token)\s*=\s*'[^']+'", re.I)
SELECT_STAR = re.compile(r"\bselect\s+(distinct\s+)?\*", re.I)


def lint_text(sql: str, file: str = "<sql>") -> list[Finding]:
    m = mask(sql)
    raw_lines = sql.splitlines()
    found: list[Finding] = []

    def add(pos: int, rule: str, level: str, msg: str) -> None:
        line = sql.count("\n", 0, pos) + 1
        text = raw_lines[line - 1] if line <= len(raw_lines) else ""
        if f"lint: ignore={rule}" in text:
            return
        found.append(Finding(file, line, rule, level, msg))

    for hit in SELECT_STAR.finditer(m):
        add(hit.start(), "L001", WARN, "SELECT * - list the columns so schema changes don't break you")
    for pos, stmt in statements(m):
        low = stmt.lower()
        first = low.split(None, 1)[0]
        if first == "delete" and not re.search(r"\bwhere\b", low):
            add(pos, "L002", ERROR, "DELETE without WHERE deletes every row")
        if first == "update" and not re.search(r"\bwhere\b", low):
            add(pos, "L003", ERROR, "UPDATE without WHERE changes every row")
        if re.match(r"drop\s+table\s+(?!if\s+exists)", low):
            add(pos, "L004", WARN, "DROP TABLE without IF EXISTS fails on a rerun")
    for hit in SECRET.finditer(sql):           # on raw text: secrets live inside strings
        if m[hit.start()] != " ":              # skip matches inside comments
            add(hit.start(), "L005", ERROR, "hard-coded secret - read it from a secret scope / env var")
    return sorted(found, key=lambda f: (f.line, f.rule))


def sql_files(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(p.rglob("*.sql"))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(p)
    return files


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print(__doc__)
        return 2
    try:
        files = sql_files(args)
    except FileNotFoundError as e:
        print(f"path not found: {e}", file=sys.stderr)
        return 2
    findings = [f for path in files for f in lint_text(path.read_text(encoding="utf-8"), str(path))]
    for f in findings:
        print(f)
    errors = sum(f.level == ERROR for f in findings)
    print(f"{len(files)} file(s), {errors} error(s), {len(findings) - errors} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
