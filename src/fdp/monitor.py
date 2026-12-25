"""Monitoring: turn what the platform recorded about itself into a short list of incidents.

An incident is identified by its cause, so running the monitor again does not open it twice, and it
closes by itself once the cause is gone.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from fdp.load import now_utc
from fdp.warehouse import Warehouse

MAX_HOURS_WITHOUT_CHECK = 48
MAX_LABEL_DENSITY_CHANGE = 0.30
SLOW_FACTOR = 3.0
SLOW_MIN_SECONDS = 5.0


@dataclass(frozen=True)
class Signal:
    kind: str
    severity: str
    object_name: str
    detail: str
    cause: str  # what makes this incident different from the previous one of the same kind

    @property
    def incident_id(self) -> str:
        key = f"{self.kind}|{self.object_name}|{self.cause}"
        return hashlib.sha256(key.encode()).hexdigest()[:12]


def load_signals(warehouse: Warehouse) -> list[Signal]:
    rows = warehouse.execute(
        f"""
        with last_check as (
            select *, row_number() over (partition by table_name order by checked_at desc) as rank_
            from ops.load_audit
        ),
        last_load as (
            select *, row_number() over (partition by table_name order by checked_at desc) as rank_
            from ops.load_audit where status = 'loaded'
        )
        select last_check.table_name, last_check.status, last_check.file_sha256,
               last_check.reason, last_load.reason as drift, last_load.file_sha256 as served_sha,
               last_check.checked_at < cast(? as timestamp)
                   - interval '{MAX_HOURS_WITHOUT_CHECK} hours' as stale
        from last_check
        left join last_load
            on last_check.table_name = last_load.table_name and last_load.rank_ = 1
        where last_check.rank_ = 1
        order by last_check.table_name
        """,
        (now_utc(),),
    )
    signals = []
    for row in rows:
        table = f"raw.{row['table_name']}"
        if row["status"] == "rejected":
            signals.append(
                Signal("rejected_file", "high", table, row["reason"], row["file_sha256"])
            )
        elif row["drift"]:
            signals.append(Signal("schema_drift", "low", table, row["drift"], row["served_sha"]))
        if row["stale"]:
            detail = f"no successful check for {MAX_HOURS_WITHOUT_CHECK} hours"
            signals.append(Signal("stale_source", "medium", table, detail, "stale"))
    return signals


def dbt_signals(warehouse: Warehouse) -> list[Signal]:
    rows = warehouse.execute(
        """
        with last_run as (
            select invocation_id from ops.dbt_results order by finished_at desc limit 1
        )
        select node_id, resource_type, status, failures, message
        from ops.dbt_results
        where invocation_id = (select invocation_id from last_run)
            and status in ('fail', 'error', 'runtime error', 'warn')
        order by node_id
        """
    )
    signals = []
    for row in rows:
        tested = row["resource_type"] in {"test", "unit_test"}
        kind = "failed_test" if tested and row["status"] != "error" else "failed_model"
        severity = "low" if row["status"] == "warn" else "high"
        detail = row["message"] or f"{row['failures']} rows"
        signals.append(Signal(kind, severity, row["node_id"], detail, row["status"]))

    slow = warehouse.execute(
        f"""
        with timed as (
            select node_id, execution_s,
                   row_number() over (partition by node_id order by finished_at desc) as rank_
            from ops.dbt_results
            where resource_type = 'model' and status = 'success'
        ),
        history as (
            select node_id, median(execution_s) as usual_s
            from timed where rank_ between 2 and 11 group by node_id having count(*) >= 5
        )
        select timed.node_id, timed.execution_s, history.usual_s
        from timed inner join history on timed.node_id = history.node_id
        where timed.rank_ = 1
            and timed.execution_s > {SLOW_MIN_SECONDS}
            and timed.execution_s > history.usual_s * {SLOW_FACTOR}
        order by timed.node_id
        """
    )
    for row in slow:
        detail = f"{row['execution_s']:.1f}s, usually {row['usual_s']:.1f}s"
        signals.append(Signal("slow_model", "medium", row["node_id"], detail, "slow"))
    return signals


def _reference_density(warehouse: Warehouse, source_key: str) -> float | None:
    rows = warehouse.execute(
        """select labels_per_ingredient as density from ops.source_metrics
           where source_key = ? and is_reference order by measured_at desc limit 1""",
        (source_key,),
    )
    return rows[0]["density"] if rows else None


def density_signals(warehouse: Warehouse) -> list[Signal]:
    """A source whose labels per ingredient jump has probably changed its format.

    Each point is compared with the last normal one (`is_reference`), not simply with the previous
    one: otherwise the return to normal after an incident would raise an alert too.
    """
    rows = warehouse.execute(
        """select source_key, count(distinct ingredient_key) as ingredients, count(*) as labels
           from intermediate.int_labels group by source_key order by source_key"""
    )
    signals = []
    for row in rows:
        density = round(row["labels"] / row["ingredients"], 3)
        reference = _reference_density(warehouse, row["source_key"])
        change = density / reference - 1 if reference else 0.0
        normal = abs(change) <= MAX_LABEL_DENSITY_CHANGE
        if not normal:
            detail = f"{reference:.2f} to {density:.2f} descriptors per ingredient ({change:+.0%})"
            cause = f"{reference}>{density}"
            signals.append(Signal("label_density", "high", row["source_key"], detail, cause))
        _store_point(warehouse, row, density, normal)
    return signals


def _store_point(warehouse: Warehouse, row: dict, density: float, normal: bool) -> None:
    """Store a point only when the numbers moved, so that daily runs do not pile up rows."""
    last = warehouse.execute(
        """select ingredients, labels from ops.source_metrics
           where source_key = ? order by measured_at desc limit 1""",
        (row["source_key"],),
    )
    if last and (last[0]["ingredients"], last[0]["labels"]) == (row["ingredients"], row["labels"]):
        return
    point = {**row, "labels_per_ingredient": density, "is_reference": normal}
    warehouse.insert("ops.source_metrics", {**point, "measured_at": now_utc()})


def accept(warehouse: Warehouse, source_key: str) -> None:
    """A person confirms that the new level of a source is real: it becomes the reference."""
    warehouse.execute(
        """update ops.source_metrics set is_reference = true
           where source_key = ? and measured_at = (
               select max(measured_at) from ops.source_metrics where source_key = ?)""",
        (source_key, source_key),
    )


def monitor(warehouse: Warehouse) -> list[dict]:
    """Refresh ops.incidents and return the open ones."""
    signals = load_signals(warehouse) + dbt_signals(warehouse) + density_signals(warehouse)
    found = {signal.incident_id: signal for signal in signals}
    known = {
        row["incident_id"]
        for row in warehouse.execute("select incident_id from ops.incidents where status = 'open'")
    }
    for incident_id in found.keys() - known:
        signal = found[incident_id]
        warehouse.insert(
            "ops.incidents",
            {
                "incident_id": incident_id,
                "kind": signal.kind,
                "severity": signal.severity,
                "object_name": signal.object_name,
                "detail": signal.detail,
                "status": "open",
                "opened_at": now_utc(),
            },
        )
    for incident_id in known - found.keys():
        warehouse.execute(
            """update ops.incidents set status = 'resolved', resolved_at = cast(? as timestamp)
               where incident_id = ? and status = 'open'""",
            (now_utc(), incident_id),
        )
    return open_incidents(warehouse)


def open_incidents(warehouse: Warehouse) -> list[dict]:
    return warehouse.execute(
        """select incident_id, kind, severity, object_name, detail, opened_at
           from ops.incidents where status = 'open'
           order by case severity when 'high' then 1 when 'medium' then 2 else 3 end,
                    kind, object_name"""
    )
