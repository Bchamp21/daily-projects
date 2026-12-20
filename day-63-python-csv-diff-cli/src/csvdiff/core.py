from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


class InputValidationError(ValueError):
    """Raised when a CSV snapshot fails key or schema validation."""


@dataclass(frozen=True)
class FieldChange:
    column: str
    old: str
    new: str


@dataclass(frozen=True)
class RowChange:
    key: tuple[str, ...]
    changes: tuple[FieldChange, ...]


@dataclass(frozen=True)
class DiffReport:
    key_cols: tuple[str, ...]
    added_cols: tuple[str, ...]
    removed_cols: tuple[str, ...]
    added_rows: tuple[dict[str, str], ...]
    removed_rows: tuple[dict[str, str], ...]
    changed_rows: tuple[RowChange, ...]
    unchanged_count: int

    @property
    def has_changes(self) -> bool:
        return bool(
            self.added_cols
            or self.removed_cols
            or self.added_rows
            or self.removed_rows
            or self.changed_rows
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "key_cols": list(self.key_cols),
            "has_changes": self.has_changes,
            "summary": {
                "added": len(self.added_rows),
                "removed": len(self.removed_rows),
                "changed": len(self.changed_rows),
                "unchanged": self.unchanged_count,
            },
            "schema": {
                "added_cols": list(self.added_cols),
                "removed_cols": list(self.removed_cols),
            },
            "added_rows": list(self.added_rows),
            "removed_rows": list(self.removed_rows),
            "changed_rows": [
                {
                    "key": dict(zip(self.key_cols, rc.key)),
                    "changes": [
                        {"column": c.column, "old": c.old, "new": c.new}
                        for c in rc.changes
                    ],
                }
                for rc in self.changed_rows
            ],
        }


def load_indexed(
    path: Path, key_cols: tuple[str, ...]
) -> tuple[list[str], dict[tuple[str, ...], dict[str, str]]]:
    """Load a CSV into a dict keyed by key_cols in O(n) time, rejecting duplicate keys."""
    if not key_cols:
        raise InputValidationError("At least one key column is required.")
    if not path.exists():
        raise InputValidationError(f"File not found: {path}")

    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise InputValidationError(f"{path.name}: missing CSV header row.")
        headers = [h.strip() for h in reader.fieldnames]
        missing = [k for k in key_cols if k not in headers]
        if missing:
            raise InputValidationError(
                f"{path.name}: missing key column(s): {', '.join(missing)}"
            )

        indexed: dict[tuple[str, ...], dict[str, str]] = {}
        for line_no, raw_row in enumerate(reader, start=2):
            row = {
                k.strip(): (v.strip() if v is not None else "")
                for k, v in raw_row.items()
                if k is not None
            }
            key = tuple(row[k] for k in key_cols)
            if any(part == "" for part in key):
                raise InputValidationError(
                    f"{path.name} line {line_no}: blank value in key {key_cols}"
                )
            if key in indexed:
                raise InputValidationError(
                    f"{path.name} line {line_no}: duplicate key {key}"
                )
            indexed[key] = row

    return headers, indexed


def values_equal(old_val: str, new_val: str, tol: float | None = None) -> bool:
    """Compare two cell strings, allowing numeric tolerance when both parse as floats."""
    a = old_val.strip()
    b = new_val.strip()
    if a == b:
        return True
    if tol is not None:
        try:
            fa, fb = float(a), float(b)
        except ValueError:
            return False
        if math.isfinite(fa) and math.isfinite(fb):
            return abs(fa - fb) <= tol
    return False


def diff_csv(
    old_path: Path,
    new_path: Path,
    key_cols: Iterable[str],
    ignore_cols: Iterable[str] = (),
    tol: float | None = None,
) -> DiffReport:
    """Compare two CSV snapshots by primary key and return a structured DiffReport."""
    keys = tuple(c.strip() for c in key_cols if c.strip())
    ignored = {c.strip() for c in ignore_cols if c.strip()}
    if tol is not None and tol < 0:
        raise InputValidationError("Tolerance --tol must be >= 0.")

    old_headers, old_rows = load_indexed(old_path, keys)
    new_headers, new_rows = load_indexed(new_path, keys)

    old_set = {c for c in old_headers if c not in ignored}
    new_set = {c for c in new_headers if c not in ignored}
    added_cols = tuple(c for c in new_headers if c in (new_set - old_set))
    removed_cols = tuple(c for c in old_headers if c in (old_set - new_set))
    compare_cols = [
        c for c in new_headers if c in old_set and c not in keys and c not in ignored
    ]

    added_keys = sorted(new_rows.keys() - old_rows.keys())
    removed_keys = sorted(old_rows.keys() - new_rows.keys())
    common_keys = sorted(old_rows.keys() & new_rows.keys())

    changed_rows: list[RowChange] = []
    unchanged = 0

    for key in common_keys:
        old_r = old_rows[key]
        new_r = new_rows[key]
        diffs = tuple(
            FieldChange(column=col, old=old_r.get(col, ""), new=new_r.get(col, ""))
            for col in compare_cols
            if not values_equal(old_r.get(col, ""), new_r.get(col, ""), tol=tol)
        )
        if diffs:
            changed_rows.append(RowChange(key=key, changes=diffs))
        else:
            unchanged += 1

    return DiffReport(
        key_cols=keys,
        added_cols=added_cols,
        removed_cols=removed_cols,
        added_rows=tuple(new_rows[k] for k in added_keys),
        removed_rows=tuple(old_rows[k] for k in removed_keys),
        changed_rows=tuple(changed_rows),
        unchanged_count=unchanged,
    )


def format_report(report: DiffReport) -> str:
    """Render a short human-readable summary of a DiffReport."""
    lines = [
        f"Key: {', '.join(report.key_cols)}",
        (
            f"Summary: +{len(report.added_rows)} added, "
            f"-{len(report.removed_rows)} removed, "
            f"~{len(report.changed_rows)} changed, "
            f"={report.unchanged_count} unchanged"
        ),
    ]
    if report.added_cols:
        lines.append(f"Schema +cols: {', '.join(report.added_cols)}")
    if report.removed_cols:
        lines.append(f"Schema -cols: {', '.join(report.removed_cols)}")

    for row in report.added_rows:
        key_str = "/".join(row[k] for k in report.key_cols)
        lines.append(f"  + {key_str}: {row}")
    for row in report.removed_rows:
        key_str = "/".join(row[k] for k in report.key_cols)
        lines.append(f"  - {key_str}: {row}")
    for rc in report.changed_rows:
        key_str = "/".join(rc.key)
        parts = [f"{c.column}: {c.old} -> {c.new}" for c in rc.changes]
        lines.append(f"  ~ {key_str}: {', '.join(parts)}")

    if not report.has_changes:
        lines.append("No differences found.")
    return "\n".join(lines)
