"""Run the Snowflake path from the files to the marts, on the fakesnow emulator.

The emulator checks the SQL dialect, PUT / COPY INTO and the dbt models. It does not know roles,
warehouses, tasks or resource monitors: those scripts are only checked statically.
"""

import pytest

fakesnow = pytest.importorskip("fakesnow")
pytest.importorskip("dbt.adapters.snowflake")
pytestmark = pytest.mark.emulator


def test_two_releases_go_through(monkeypatch):
    from dbt.cli.main import dbtRunner

    from fdp.config import settings
    from fdp.extract import extract
    from fdp.load import load
    from fdp.monitor import monitor
    from fdp.transform import record_results
    from fdp.warehouse import connect

    for name in ("ACCOUNT", "USER", "PASSWORD"):
        monkeypatch.setenv(f"SNOWFLAKE_{name}", "fake")
    monkeypatch.setenv("FDP_TARGET", "snowflake")
    monkeypatch.setenv("SNOWFLAKE_DATABASE", "FDP_DEV")
    folder = str(settings().dbt_dir)

    with fakesnow.patch():
        loader = connect("loader")
        schemas = ("raw", "ops", "staging", "intermediate", "reference", "snapshots", "marts")
        for schema in schemas:
            loader.execute(f"create schema if not exists {schema}")
        for release in ("2022-10", "2023-04"):
            extract(release)
            assert "rejected" not in {result.status for result in load(loader, release)}
            command = ["build", "--project-dir", folder, "--profiles-dir", folder]
            assert dbtRunner().invoke([*command, "--threads", "1"]).success
            record_results(loader)
            assert not [row for row in monitor(loader) if row["severity"] == "high"]
        facts = loader.execute("select count(*) as n from marts.fct_ingredient_odour")[0]["n"]
        assert facts > 40_000
