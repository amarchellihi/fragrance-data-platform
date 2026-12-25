"""Settings and source registry. Everything environment-specific comes from env variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml


def project_root() -> Path:
    return Path(os.environ.get("FDP_HOME", Path(__file__).resolve().parents[2]))


@dataclass(frozen=True)
class Settings:
    target: str  # duckdb | snowflake
    landing_dir: Path
    duckdb_path: Path
    dbt_dir: Path
    reports_dir: Path


def settings() -> Settings:
    root = project_root()
    data = Path(os.environ.get("FDP_DATA_DIR", root / "data"))
    target = os.environ.get("FDP_TARGET", "duckdb")
    if target not in {"duckdb", "snowflake"}:
        raise ValueError(f"FDP_TARGET must be 'duckdb' or 'snowflake', got {target!r}")
    return Settings(
        target=target,
        landing_dir=data / "landing",
        duckdb_path=data / "fdp.duckdb",
        dbt_dir=root / "dbt",
        reports_dir=Path(os.environ.get("FDP_REPORTS_DIR", root / "reports")),
    )


@dataclass(frozen=True)
class SourceFile:
    table: str
    path: str
    required: tuple[str, ...]
    columns: tuple[str, ...]
    min_rows: int


@dataclass(frozen=True)
class Registry:
    base_url: str
    releases: dict[str, str]
    files: dict[str, SourceFile]

    @property
    def latest(self) -> str:
        return max(self.releases)


@lru_cache
def registry() -> Registry:
    raw = yaml.safe_load(Path(__file__).with_name("sources.yml").read_text(encoding="utf-8"))
    files = {
        table: SourceFile(
            table=table,
            path=spec["path"],
            required=tuple(spec["required"]),
            columns=tuple(spec["columns"]),
            min_rows=spec["min_rows"],
        )
        for table, spec in raw["files"].items()
    }
    return Registry(raw["base_url"], raw["releases"], files)
