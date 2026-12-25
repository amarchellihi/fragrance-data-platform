"""The agent must be useful, and above all harmless."""

import json

import duckdb
import pytest

from fdp.sqlguard import ForbiddenQuery, guard
from fdp.triage import call_tool, investigate
from fdp.warehouse import DuckDBWarehouse

INCIDENT = {"kind": "rejected_file", "object_name": "raw.demo_behavior", "detail": "x"}


@pytest.mark.parametrize(
    "query",
    [
        "drop table marts.dim_source",
        "delete from ops.incidents",
        "update ops.incidents set status = 'resolved'",
        "select 1; drop table marts.dim_source",
        "with x as (delete from ops.incidents returning *) select * from x",
        "create table marts.t as select 1",
        "copy marts.dim_source to 'out.csv'",
        "attach 'other.duckdb'",
        "set enable_external_access = true",
        "select * from read_csv('/etc/passwd')",
        "select * from '/etc/passwd'",
        "select * from information_schema.tables",
        "select * from other_db.marts.dim_source",
        "not sql at all (",
    ],
)
def test_the_guard_refuses(query):
    with pytest.raises(ForbiddenQuery):
        guard(query)


def test_the_guard_accepts_a_normal_query_and_limits_it():
    safe = guard("with a as (select * from ops.incidents) select * from a -- comment")
    assert safe.lower().endswith("limit 50")


def test_the_connection_is_read_only_even_without_the_guard(tmp_path):
    path = tmp_path / "test.duckdb"
    with DuckDBWarehouse(path) as opened:
        opened.init()
    (tmp_path / "secret.csv").write_text("a\n1\n")
    with DuckDBWarehouse(path, read_only=True) as agent:
        for query in (
            "delete from ops.incidents",
            f"select * from read_csv('{(tmp_path / 'secret.csv').as_posix()}')",
            "set enable_external_access = true",
        ):
            with pytest.raises(duckdb.Error):
                agent.execute(query)


def scripted(*replies):
    """A stand-in for the model: plays fixed replies and keeps what it was sent."""
    queue, seen = list(replies), []

    def ask(messages):
        seen.append([dict(message) for message in messages])
        return queue.pop(0)

    return ask, seen


def tool_call(name, **arguments):
    function = {"name": name, "arguments": json.dumps(arguments)}
    return {"role": "assistant", "content": "", "tool_calls": [{"id": "1", "function": function}]}


def test_the_model_sees_a_refusal_and_can_correct_itself(warehouse):
    ask, seen = scripted(
        tool_call("run_sql", query="delete from ops.incidents"),
        tool_call("run_sql", query="select count(*) as n from ops.incidents"),
        {"role": "assistant", "content": "Cause: found."},
    )
    report = investigate(warehouse, INCIDENT, ask)
    assert seen[1][-1]["content"].startswith("refused")
    assert json.loads(seen[2][-1]["content"]) == [{"n": 0}]
    assert "Cause: found." in report
    assert "delete from ops.incidents" in report, "every attempt is visible in the report"


def test_a_model_that_never_concludes_is_stopped(warehouse):
    calls = [tool_call("run_sql", query="select 1 as x from ops.incidents")] * 20
    ask, seen = scripted(*calls)
    assert "A person must take over" in investigate(warehouse, INCIDENT, ask)
    assert len(seen) == 8


def test_a_broken_tool_call_does_not_crash_the_run(warehouse):
    assert call_tool(warehouse, "restart_server", {}).startswith("error")
    assert call_tool(warehouse, "run_sql", {}).startswith("error")
    assert call_tool(warehouse, "get_contract", {"table": "nope"}).startswith("error")
