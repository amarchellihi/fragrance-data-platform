"""Dagster: the same steps as the command line, as a graph of assets with a daily schedule.

dagster dev -m fdp.orchestration
"""

import os

from dagster import (
    AssetExecutionContext,
    AssetKey,
    AssetSpec,
    Backoff,
    Config,
    DefaultScheduleStatus,
    Definitions,
    Failure,
    MaterializeResult,
    RetryPolicy,
    ScheduleDefinition,
    asset,
    define_asset_job,
    in_process_executor,
    multi_asset,
)
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets

from fdp.config import registry, settings
from fdp.extract import extract
from fdp.load import load
from fdp.monitor import monitor
from fdp.report import write_report
from fdp.transform import dbt_env, record_results
from fdp.warehouse import connect

os.environ.update({k: v for k, v in dbt_env().items() if k.startswith("FDP_")})
project = DbtProject(project_dir=settings().dbt_dir, profiles_dir=settings().dbt_dir)
if not project.manifest_path.exists():
    project.preparer.prepare(project)


class IngestConfig(Config):
    release: str = registry().latest


@multi_asset(
    specs=[AssetSpec(AssetKey(["raw", table]), group_name="raw") for table in registry().files],
    retry_policy=RetryPolicy(max_retries=3, delay=30, backoff=Backoff.EXPONENTIAL),
)
def raw_files(context: AssetExecutionContext, config: IngestConfig):
    """Extract and load. A rejected file does not stop the others: the monitor reports it."""
    extract(config.release)
    with connect("loader") as warehouse:
        results = load(warehouse, config.release)
    for result in results:
        context.log.info("%s: %s (%s rows)", result.table, result.status, result.rows)
        yield MaterializeResult(
            asset_key=AssetKey(["raw", result.table]),
            metadata={
                "status": result.status,
                "rows": result.rows,
                "reason": result.reason or "",
            },
        )


@dbt_assets(manifest=project.manifest_path, project=project)
def dbt_models(context: AssetExecutionContext, dbt: DbtCliResource):
    run = dbt.cli(["build"], context=context, raise_on_error=False)
    yield from run.stream()
    with connect() as warehouse:
        record_results(warehouse, run.target_path / "run_results.json")


@asset(
    deps=[raw_files, AssetKey(["marts", "mart_ingredient_profile"]),
          AssetKey(["marts", "mart_source_agreement"])],
    group_name="ops",
)  # fmt: skip
def platform_health() -> MaterializeResult:
    """Refresh incidents and the health page. Fails, so that Dagster alerts, on a serious one."""
    with connect() as warehouse:
        incidents = monitor(warehouse)
        report = write_report(warehouse)
    serious = [row for row in incidents if row["severity"] == "high"]
    if serious:
        raise Failure(f"{len(serious)} serious incident(s): {serious[0]['detail']}")
    return MaterializeResult(metadata={"incidents": len(incidents), "report": str(report)})


daily = define_asset_job("daily_refresh", selection="*")

defs = Definitions(
    assets=[raw_files, dbt_models, platform_health],
    jobs=[daily],
    schedules=[
        ScheduleDefinition(
            job=daily,
            cron_schedule="0 5 * * *",
            execution_timezone="Europe/Paris",
            default_status=DefaultScheduleStatus.STOPPED,
        )
    ],
    resources={"dbt": DbtCliResource(project_dir=project)},
    # DuckDB accepts one writer at a time.
    executor=in_process_executor,
)
