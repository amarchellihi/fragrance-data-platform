"""Checks on the Snowflake scripts that do not need an account."""

import re
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "snowflake"
GRANTS = (SCRIPTS / "03_roles.sql").read_text(encoding="utf-8").lower()
STATEMENTS = [s.strip() for s in re.sub(r"--.*", "", GRANTS).split(";") if s.strip()]


def privileges(role: str) -> list[str]:
    return [s for s in STATEMENTS if s.startswith("grant") and s.endswith(f"to role {role}")]


def test_the_agent_can_only_read():
    for statement in privileges("fdp_agent"):
        assert re.match(r"grant (usage|select) on", statement), statement


def test_the_analyst_only_sees_the_marts():
    schemas = {m for s in privileges("fdp_analyst") for m in re.findall(r"schema \w+\.(\w+)", s)}
    assert schemas == {"marts"}


def test_only_the_loader_can_write_to_raw():
    writers = [
        s for s in STATEMENTS if ".raw " in f"{s} " and re.search(r"insert|update|create|delete", s)
    ]
    assert writers
    assert all(s.endswith("to role fdp_loader") for s in writers)


def test_no_role_gets_all_privileges():
    assert "grant all" not in GRANTS


def test_both_environments_get_the_same_grants():
    dev = sorted(s.replace("fdp_dev", "db") for s in STATEMENTS if "fdp_dev" in s)
    prod = sorted(s.replace("fdp_prod", "db") for s in STATEMENTS if "fdp_prod" in s)
    assert dev == prod


def test_every_warehouse_is_capped_and_suspends_itself():
    sql = (SCRIPTS / "02_warehouses_and_cost.sql").read_text(encoding="utf-8").lower()
    names = re.findall(r"create warehouse if not exists (\w+)", sql)
    assert len(names) == 3
    assert sql.count("auto_suspend = 60") == len(names)
    for name in names:
        assert f"alter warehouse {name} set resource_monitor" in sql
