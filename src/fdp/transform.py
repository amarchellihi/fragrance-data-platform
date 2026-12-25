"""Transform: run dbt, then keep its results in the warehouse so they can be monitored."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from fdp.config import settings
from fdp.load import now_utc
from fdp.warehouse import Warehouse, connect


def dbt_env() -> dict[str, str]:
    config = settings()
    return {
        **os.environ,
        "FDP_TARGET": config.target,
        "FDP_DUCKDB_PATH": str(config.duckdb_path.resolve()),
    }


def run_dbt(*args: str) -> int:
    dbt_dir = str(settings().dbt_dir)
    command = [sys.executable, "-c", "from dbt.cli.main import cli; cli()", *args]
    command += ["--project-dir", dbt_dir, "--profiles-dir", dbt_dir]
    return subprocess.run(command, env=dbt_env(), cwd=dbt_dir, check=False).returncode


def record_results(warehouse: Warehouse, path: Path | None = None) -> int:
    """Copy target/run_results.json to ops.dbt_results. Recording the same run twice is a no-op."""
    path = path or settings().dbt_dir / "target" / "run_results.json"
    content = json.loads(path.read_text(encoding="utf-8"))
    invocation = content["metadata"]["invocation_id"]
    if warehouse.execute(
        "select 1 as found from ops.dbt_results where invocation_id = ? limit 1", (invocation,)
    ):
        return 0
    finished = now_utc()
    for result in content["results"]:
        warehouse.insert(
            "ops.dbt_results",
            {
                "invocation_id": invocation,
                "node_id": result["unique_id"],
                "resource_type": result["unique_id"].split(".")[0],
                "status": str(result["status"]),
                "execution_s": result["execution_time"],
                "failures": result.get("failures"),
                "message": (result.get("message") or "")[:500],
                "finished_at": finished,
            },
        )
    return len(content["results"])


def transform(full_refresh: bool = False) -> bool:
    """Return True when every model and test passed."""
    code = run_dbt("build", *(["--full-refresh"] if full_refresh else []))
    with connect() as warehouse:
        record_results(warehouse)
    return code == 0
