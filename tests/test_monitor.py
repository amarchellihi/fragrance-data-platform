from fdp.load import load, now_utc
from fdp.monitor import accept, dbt_signals, density_signals, monitor


def set_labels(warehouse, per_ingredient: int) -> None:
    warehouse.execute("create schema if not exists intermediate")
    warehouse.execute(
        f"""create or replace table intermediate.int_labels as
            select 'demo' as source_key, i as ingredient_key
            from range(10) as a (i), range({per_ingredient}) as b (j)"""
    )


def test_a_rejected_file_opens_one_incident_that_closes_by_itself(warehouse, one_source):
    set_labels(warehouse, 4)
    one_source("r1")
    one_source("bad", "Stimulus,Labels\n1,a\n2,b\n3,c\n")
    load(warehouse, "r1")
    assert monitor(warehouse) == []

    load(warehouse, "bad")
    first = monitor(warehouse)
    assert [row["kind"] for row in first] == ["rejected_file"]
    assert [row["incident_id"] for row in monitor(warehouse)] == [first[0]["incident_id"]]

    load(warehouse, "r1")
    assert monitor(warehouse) == []
    history = warehouse.execute("select status, resolved_at from ops.incidents")
    assert len(history) == 1
    assert history[0]["status"] == "resolved"
    assert history[0]["resolved_at"] is not None


def test_a_change_of_format_is_seen_and_the_recovery_is_not_an_incident(warehouse):
    set_labels(warehouse, 4)
    assert density_signals(warehouse) == []
    set_labels(warehouse, 1)
    assert [s.kind for s in density_signals(warehouse)] == ["label_density"]
    assert len(density_signals(warehouse)) == 1, "still open while the cause is there"
    set_labels(warehouse, 4)
    assert density_signals(warehouse) == []


def test_a_person_can_accept_a_new_level(warehouse):
    set_labels(warehouse, 4)
    density_signals(warehouse)
    set_labels(warehouse, 8)
    assert density_signals(warehouse)
    accept(warehouse, "demo")
    assert density_signals(warehouse) == []


def test_a_slow_model_is_compared_with_its_own_past(warehouse):
    def record(day: int, seconds: float) -> None:
        warehouse.insert(
            "ops.dbt_results",
            {
                "invocation_id": f"run{day}",
                "node_id": "model.x",
                "resource_type": "model",
                "status": "success",
                "execution_s": seconds,
                "finished_at": f"2026-01-{day:02d} 05:00:00",
            },
        )

    for day in range(1, 7):
        record(day, 4.0)
    assert dbt_signals(warehouse) == []
    record(7, 20.0)
    assert [s.kind for s in dbt_signals(warehouse)] == ["slow_model"]


def test_a_source_that_nobody_checks_becomes_stale(warehouse):
    set_labels(warehouse, 1)
    row = {"batch_id": "b", "table_name": "demo", "file_sha256": "s", "status": "loaded"}
    warehouse.insert("ops.load_audit", {**row, "checked_at": "2020-01-01 00:00:00"})
    assert [r["kind"] for r in monitor(warehouse)] == ["stale_source"]
    warehouse.insert("ops.load_audit", {**row, "status": "skipped", "checked_at": now_utc()})
    assert monitor(warehouse) == []
