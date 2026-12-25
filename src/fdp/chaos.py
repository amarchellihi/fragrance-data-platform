"""Break a source on purpose, to check that the platform sees it and protects its consumers."""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from pathlib import Path

from fdp.config import registry
from fdp.extract import extract, landing_path

Rows = list[dict[str, str]]


def _truncate(rows: Rows) -> Rows:
    return rows[: len(rows) // 2]


def _drop_column(rows: Rows) -> Rows:
    return [{k: v for k, v in row.items() if k != "Descriptors"} for row in rows]


def _new_separator(rows: Rows) -> Rows:
    return [{**row, "Descriptors": row["Descriptors"].replace(";", "|")} for row in rows]


SCENARIOS: dict[str, tuple[str, str, Callable[[Rows], Rows]]] = {
    "truncated-file": (
        "goodscents_behavior",
        "half of the rows are missing: the file is rejected",
        _truncate,
    ),
    "missing-column": (
        "goodscents_behavior",
        "a required column disappeared: the file is rejected",
        _drop_column,
    ),
    "new-separator": (
        "goodscents_behavior",
        "valid file, but lists are written a|b instead of a;b: only the content checks can see it",
        _new_separator,
    ),
}


def break_source(scenario: str) -> tuple[str, str]:
    """Write a damaged copy of the latest file to the landing zone. Return (release, table)."""
    table, _, damage = SCENARIOS[scenario]
    latest = registry().latest
    extract(latest, [table])
    content = landing_path(latest, table).read_text(encoding="utf-8-sig")
    rows = damage(list(csv.DictReader(io.StringIO(content))))
    release = f"chaos-{scenario}"
    target: Path = landing_path(release, table)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return release, table
