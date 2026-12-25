"""Load: check each landed file against its contract, then append it to RAW.

Three outcomes, all written to ops.load_audit:
  skipped   the file is identical to the one currently served
  rejected  the contract is broken: RAW is not touched, consumers keep the last good version
  loaded    appended to RAW as one batch (with a reason when the schema drifted)
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from fdp.config import SourceFile, registry
from fdp.extract import landing_path
from fdp.warehouse import Warehouse, temp_ndjson

MAX_ROW_DROP = 0.20


@dataclass(frozen=True)
class LoadResult:
    table: str
    status: str
    rows: int
    reason: str | None


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(sep=" ")


def check_contract(
    spec: SourceFile, header: list[str], row_count: int, previous_rows: int | None
) -> tuple[bool, str | None]:
    """Return (accepted, reason). A reason on an accepted file is a warning."""
    missing = [column for column in spec.required if column not in header]
    if missing:
        return False, f"missing required columns: {', '.join(missing)}"
    if row_count < spec.min_rows:
        return False, f"{row_count} rows, below the floor of {spec.min_rows}"
    if previous_rows and row_count < previous_rows * (1 - MAX_ROW_DROP):
        return False, f"{row_count} rows, was {previous_rows} in the previous batch"
    added = [column for column in header if column not in spec.columns]
    removed = [column for column in spec.columns if column not in header]
    if added or removed:
        return True, f"schema drift: added {added or 'nothing'}, removed {removed or 'nothing'}"
    return True, None


def load_file(warehouse: Warehouse, release: str, table: str) -> LoadResult:
    started = time.perf_counter()
    spec = registry().files[table]
    content = landing_path(release, table).read_bytes()
    sha = hashlib.sha256(content).hexdigest()
    batch_id = uuid.uuid4().hex

    current = warehouse.execute(
        """select file_sha256, row_count from ops.load_audit
           where table_name = ? and status = 'loaded' order by checked_at desc limit 1""",
        (table,),
    )
    previous_rows = current[0]["row_count"] if current else None
    rows: list[dict[str, str]] = []
    if current and current[0]["file_sha256"] == sha:
        status, reason, row_count = "skipped", None, previous_rows
    else:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        rows = list(reader)
        row_count = len(rows)
        header = list(reader.fieldnames or [])
        accepted, reason = check_contract(spec, header, row_count, previous_rows)
        status = "loaded" if accepted else "rejected"

    loaded_at = now_utc()
    if status == "loaded":
        ndjson = temp_ndjson()
        try:
            with ndjson.open("w", encoding="utf-8") as out:
                for number, record in enumerate(rows, start=1):
                    line = {"record": record, "row_number": number}
                    out.write(json.dumps(line, ensure_ascii=False) + "\n")
            warehouse.load_ndjson(
                table,
                ndjson,
                {
                    "batch_id": batch_id,
                    "release": release,
                    "file_sha256": sha,
                    "loaded_at": loaded_at,
                },
            )
        finally:
            ndjson.unlink(missing_ok=True)

    warehouse.insert(
        "ops.load_audit",
        {
            "batch_id": batch_id,
            "table_name": table,
            "release": release,
            "file_sha256": sha,
            "row_count": row_count,
            "status": status,
            "reason": reason,
            "duration_s": round(time.perf_counter() - started, 3),
            "checked_at": loaded_at,
        },
    )
    return LoadResult(table, status, row_count, reason)


def load(warehouse: Warehouse, release: str, tables: list[str] | None = None) -> list[LoadResult]:
    warehouse.init()
    return [load_file(warehouse, release, table) for table in tables or list(registry().files)]
