"""Command line. `fdp run` does everything; the other commands are the individual steps."""

from __future__ import annotations

import argparse
import sys

from fdp import chaos
from fdp.config import registry, settings
from fdp.extract import extract
from fdp.load import load
from fdp.monitor import accept, monitor, open_incidents
from fdp.report import write_report
from fdp.transform import transform
from fdp.triage import triage
from fdp.warehouse import connect


def _ingest(release: str, tables: list[str] | None = None) -> bool:
    if not release.startswith("chaos-"):
        extract(release, tables)
    with connect("loader") as warehouse:
        results = load(warehouse, release, tables)
    for result in results:
        if result.status != "skipped":
            print(f"  {result.status:<9}{result.table:<24}{result.rows:>6}  {result.reason or ''}")
    skipped = sum(result.status == "skipped" for result in results)
    print(f"  release {release}: {len(results) - skipped} new, {skipped} unchanged and skipped")
    return all(result.status != "rejected" for result in results)


def _monitor() -> list[dict]:
    with connect() as warehouse:
        incidents = monitor(warehouse)
    print(f"  {len(incidents)} open incident(s)")
    for row in incidents:
        print(f"  [{row['severity']}] {row['kind']} {row['object_name']}: {row['detail'][:140]}")
    return incidents


def _run(release: str) -> bool:
    loaded = _ingest(release)
    built = transform()
    _monitor()
    return loaded and built


def main(argv: list[str] | None = None) -> int:
    releases = list(registry().releases)
    parser = argparse.ArgumentParser(prog="fdp", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("run", "ingest, transform and monitor one release"),
        ("ingest", "extract and load only"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("--release", choices=releases, default=registry().latest)
    commands.add_parser("fetch", help="download every release, without loading anything")
    commands.add_parser("backfill", help="replay every release, oldest first")
    command = commands.add_parser("transform", help="run dbt build")
    command.add_argument("--full-refresh", action="store_true")
    commands.add_parser("monitor", help="refresh the list of incidents")
    command = commands.add_parser("accept", help="confirm that the new level of a source is normal")
    command.add_argument("source")
    command = commands.add_parser("triage", help="investigate the open incidents, read-only")
    command.add_argument("--llm", action="store_true", help="let a model choose the queries")
    command = commands.add_parser("chaos", help="break a source on purpose and watch")
    command.add_argument("scenario", choices=list(chaos.SCENARIOS))
    commands.add_parser("report", help="write the health page")
    args = parser.parse_args(argv)

    if args.command == "run":
        return 0 if _run(args.release) else 1
    if args.command == "ingest":
        return 0 if _ingest(args.release) else 1
    if args.command == "fetch":
        for release in sorted(releases):
            print(f"  release {release}: {len(extract(release))} files")
        return 0
    if args.command == "backfill":
        return 0 if all([_run(release) for release in sorted(releases)]) else 1
    if args.command == "transform":
        return 0 if transform(args.full_refresh) else 1
    if args.command == "monitor":
        return 1 if any(row["severity"] == "high" for row in _monitor()) else 0
    if args.command == "accept":
        with connect() as warehouse:
            accept(warehouse, args.source)
        _monitor()
        return 0
    if args.command == "triage":
        with connect("agent") as warehouse:
            report = triage(warehouse, open_incidents(warehouse), "llm" if args.llm else "playbook")
        target = settings().reports_dir / "triage.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(report, encoding="utf-8")
        print(report)
        return 0
    if args.command == "chaos":
        release, table = chaos.break_source(args.scenario)
        print(f"  {args.scenario}: {chaos.SCENARIOS[args.scenario][1]}")
        _ingest(release, [table])
        transform()
        _monitor()
        print("  Next: `fdp triage`. To recover: `fdp run`.")
        return 0
    with connect("agent") as warehouse:
        print(f"  {write_report(warehouse)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
