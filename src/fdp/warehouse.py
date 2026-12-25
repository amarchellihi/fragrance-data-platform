"""One small interface, two engines.

DuckDB is the default: the whole platform runs on a laptop and in CI, at no cost.
Snowflake is the target engine: same RAW layout, same dbt models, loaded with PUT + COPY INTO.
"""

from __future__ import annotations

import os
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from fdp.config import settings

# On Snowflake, each step connects with its own role and its own warehouse (see snowflake/).
SNOWFLAKE_ACCESS = {
    "loader": ("FDP_LOADER", "FDP_LOAD_WH"),
    "transformer": ("FDP_TRANSFORMER", "FDP_TRANSFORM_WH"),
    "agent": ("FDP_AGENT", "FDP_READ_WH"),
}

OPS_DDL = [
    """create table if not exists ops.load_audit (
        batch_id varchar, table_name varchar, release varchar, file_sha256 varchar,
        row_count integer, status varchar, reason varchar, duration_s double, checked_at timestamp
    )""",
    """create table if not exists ops.dbt_results (
        invocation_id varchar, node_id varchar, resource_type varchar, status varchar,
        execution_s double, failures integer, message varchar, finished_at timestamp
    )""",
    """create table if not exists ops.source_metrics (
        source_key varchar, ingredients integer, labels integer, labels_per_ingredient double,
        is_reference boolean, measured_at timestamp
    )""",
    """create table if not exists ops.incidents (
        incident_id varchar, kind varchar, severity varchar, object_name varchar,
        detail varchar, status varchar, opened_at timestamp, resolved_at timestamp
    )""",
]


class Warehouse(ABC):
    @abstractmethod
    def execute(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]: ...

    @abstractmethod
    def load_ndjson(self, table: str, ndjson: Path, meta: dict[str, str]) -> None:
        """Append `{"record": {...}, "row_number": n}` lines to raw.<table>, with load metadata."""

    @abstractmethod
    def close(self) -> None: ...

    def insert(self, table: str, row: dict[str, Any]) -> None:
        marks = ", ".join("?" for _ in row)
        self.execute(
            f"insert into {table} ({', '.join(row)}) values ({marks})", tuple(row.values())
        )

    def init(self) -> None:
        """Create the monitoring tables. Called by the loader, which runs first."""
        for statement in OPS_DDL:
            self.execute(statement)

    def __enter__(self) -> Warehouse:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


class DuckDBWarehouse(Warehouse):
    def __init__(self, path: Path, read_only: bool = False):
        import duckdb

        path.parent.mkdir(parents=True, exist_ok=True)
        self.con = duckdb.connect(str(path), read_only=read_only)
        if read_only:
            # Used by the triage agent: no file or network access from SQL, and no way back.
            self.con.execute("set enable_external_access = false")
            self.con.execute("set lock_configuration = true")

    def init(self) -> None:
        self.execute("create schema if not exists raw")
        self.execute("create schema if not exists ops")
        super().init()

    def execute(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        cursor = self.con.execute(sql, params)
        if not cursor.description:
            return []
        names = [column[0].lower() for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    def load_ndjson(self, table: str, ndjson: Path, meta: dict[str, str]) -> None:
        self.execute(
            f"""create table if not exists raw.{table} (
                record json, _row_number integer, _batch_id varchar, _release varchar,
                _file_sha256 varchar, _loaded_at timestamp)"""
        )
        self.execute(
            f"""insert into raw.{table}
                select record, row_number, ?, ?, ?, cast(? as timestamp)
                from read_json(?, format = 'newline_delimited',
                               columns = {{'record': 'JSON', 'row_number': 'INTEGER'}})""",
            (*_meta(meta), str(ndjson)),
        )

    def close(self) -> None:
        self.con.close()


class SnowflakeWarehouse(Warehouse):
    def __init__(self, access: str):
        import snowflake.connector

        role, warehouse = SNOWFLAKE_ACCESS[access]
        options: dict[str, Any] = {
            "account": os.environ["SNOWFLAKE_ACCOUNT"],
            "user": os.environ["SNOWFLAKE_USER"],
            "database": os.environ.get("SNOWFLAKE_DATABASE", "FDP_DEV"),
            "role": role,
            "warehouse": warehouse,
            "session_parameters": {"QUERY_TAG": "fdp"},
        }
        # Key-pair authentication for service users; a password only makes sense in a sandbox.
        if key := os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH"):
            options["private_key_file"] = key
        else:
            options["password"] = os.environ["SNOWFLAKE_PASSWORD"]
        self.con = snowflake.connector.connect(**options)

    def execute(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        cursor = self.con.cursor()
        if params:
            cursor.execute(sql.replace("?", "%s"), params)
        else:
            cursor.execute(sql)
        if not cursor.description:
            return []
        names = [column[0].lower() for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    def load_ndjson(self, table: str, ndjson: Path, meta: dict[str, str]) -> None:
        batch = meta["batch_id"]
        self.execute(
            f"""create table if not exists raw.{table} (
                record variant, _row_number integer, _batch_id varchar, _release varchar,
                _file_sha256 varchar, _loaded_at timestamp_ntz)"""
        )
        self.execute("create stage if not exists raw.landing")
        self.execute(f"create or replace temporary table raw.{table}__incoming (line variant)")
        self.execute(
            f"put 'file://{ndjson.as_posix()}' @raw.landing/{table}/{batch} overwrite=true"
        )
        self.execute(
            f"""copy into raw.{table}__incoming from @raw.landing/{table}/{batch}
                file_format = (type = json)"""
        )
        self.execute(
            f"""insert into raw.{table}
                select line:record, line:row_number::integer, ?, ?, ?, ?::timestamp_ntz
                from raw.{table}__incoming""",
            _meta(meta),
        )
        self.execute(f"drop table raw.{table}__incoming")

    def close(self) -> None:
        self.con.close()


def _meta(meta: dict[str, str]) -> tuple[str, str, str, str]:
    return meta["batch_id"], meta["release"], meta["file_sha256"], meta["loaded_at"]


def connect(access: str = "transformer") -> Warehouse:
    """`access` is loader, transformer or agent. The agent can only read, on both engines."""
    config = settings()
    if config.target == "snowflake":
        return SnowflakeWarehouse(access)
    return DuckDBWarehouse(config.duckdb_path, read_only=access == "agent")


def temp_ndjson() -> Path:
    handle, name = tempfile.mkstemp(suffix=".ndjson")
    os.close(handle)
    return Path(name)
