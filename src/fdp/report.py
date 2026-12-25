"""Health page: one static HTML file, no server, no dependency."""

from __future__ import annotations

from html import escape
from pathlib import Path

from fdp.config import settings
from fdp.load import now_utc
from fdp.monitor import open_incidents
from fdp.warehouse import Warehouse

STYLE = """
:root{--page:#f9f9f9;--card:#fff;--ink:#191919;--soft:#666;--line:#e7e7e7;--good:#006c10;
--r0:#efefef;--r1:#cce3fd;--r2:#9dc8f7;--r3:#6aabf1}
@media(prefers-color-scheme:dark){:root{--page:#0b0b0b;--card:#191919;--ink:#efefef;--soft:#9c9c9c;
--line:#303030;--good:#53c556;--r0:#262626;--r1:#0e3d7e;--r2:#1757ac;--r3:#2370cd}}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);
font:15px/1.5 system-ui,sans-serif}main{max-width:1040px;margin:auto;padding:32px 16px}
h1{font-size:24px;margin:0}h2{font-size:17px;margin:0 0 4px}p{color:var(--soft);margin:0 0 16px}
section{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:20px;
margin-top:16px;overflow-x:auto}.tiles{display:grid;gap:16px;
grid-template-columns:repeat(auto-fit,minmax(170px,1fr));margin-top:16px}
.tiles section{margin:0}.tiles b{display:block;font-size:28px;font-weight:600}
.tiles span{color:var(--soft)}table{border-collapse:collapse;width:100%}
th{font-weight:500;color:var(--soft);text-align:left}
th,td{padding:7px 10px;border-bottom:1px solid var(--line)}
.n{text-align:right;font-variant-numeric:tabular-nums}
.heat td{text-align:center;border:2px solid var(--card);font-variant-numeric:tabular-nums}
.r0{background:var(--r0)}.r1{background:var(--r1)}.r2{background:var(--r2)}.r3{background:var(--r3)}
.ok{color:var(--good)}
"""


def _table(rows: list[dict], columns: dict[str, str], numeric: tuple[str, ...] = ()) -> str:
    def css(key: str) -> str:
        return ' class="n"' if key in numeric else ""

    head = "".join(f"<th{css(k)}>{escape(label)}</th>" for k, label in columns.items())
    body = ""
    for row in rows:
        cells = (
            f"<td{css(k)}>{f'{row[k]:,}' if isinstance(row[k], int) else escape(str(row[k]))}</td>"
            for k in columns
        )
        body += f"<tr>{''.join(cells)}</tr>"
    return f"<table><tr>{head}</tr>{body}</table>"


def _heatmap(rows: list[dict]) -> str:
    names = sorted({r["source_a"] for r in rows} | {r["source_b"] for r in rows})
    pairs = {(r["source_a"], r["source_b"]): r for r in rows}
    html = "<tr><th></th>" + "".join(f"<th>{escape(n)}</th>" for n in names[1:]) + "</tr>"
    for a in names[:-1]:
        html += f"<tr><th>{escape(a)}</th>"
        for b in names[1:]:
            pair = pairs.get((a, b))
            if pair is None:
                html += "<td></td>"
                continue
            value = pair["mean_overlap"]
            step = min(3, int(value / 0.10) - 1) if value >= 0.10 else 0
            title = f"{a} and {b}: {pair['shared_ingredients']:,} shared ingredients"
            html += f'<td class="r{step}" title="{escape(title)}">{value:.0%}</td>'
        html += "</tr>"
    return f'<table class="heat">{html}</table>'


def write_report(warehouse: Warehouse, path: Path | None = None) -> Path:
    path = path or settings().reports_dir / "platform_health.html"
    sources = warehouse.execute(
        "select source_key, current_release, ingredients, odour_facts, last_loaded_at "
        "from marts.dim_source order by source_key"
    )
    totals = warehouse.execute(
        """select count(*) as ingredients,
                  sum(case when source_count > 1 then 1 else 0 end) as compared,
                  sum(case when confidence = 'confirmed' then 1 else 0 end) as confirmed
           from marts.mart_ingredient_profile"""
    )[0]
    facts = warehouse.execute("select count(*) as n from marts.fct_ingredient_odour")[0]["n"]
    tests = warehouse.execute(
        """select count(*) as total, sum(case when status = 'pass' then 1 else 0 end) as passed
           from ops.dbt_results
           where resource_type in ('test', 'unit_test') and invocation_id = (
               select invocation_id from ops.dbt_results order by finished_at desc limit 1)"""
    )[0]
    files = {
        row["status"]: int(row["n"])
        for row in warehouse.execute(
            "select status, count(*) as n from ops.load_audit group by status"
        )
    }
    agreement = warehouse.execute("select * from marts.mart_source_agreement")
    incidents = open_incidents(warehouse)
    for row in sources:
        row["last_loaded_at"] = str(row["last_loaded_at"])[:16]

    tiles = [
        (f"{int(totals['ingredients']):,}", "ingredients"),
        (f"{int(facts):,}", "odour facts"),
        (f"{int(tests['passed'] or 0)} / {tests['total']}", "tests passed, last run"),
        (str(len(incidents)), "open incidents"),
    ]
    tiles_html = "".join(f"<section><b>{v}</b><span>{escape(k)}</span></section>" for v, k in tiles)
    incidents_html = (
        _table(
            incidents,
            {"severity": "Severity", "kind": "Kind", "object_name": "Object", "detail": "Detail"},
        )
        if incidents
        else '<div class="ok">✓ No open incident</div>'
    )
    source_columns = {
        "source_key": "Source",
        "current_release": "Release served",
        "last_loaded_at": "Loaded (UTC)",
        "ingredients": "Ingredients",
        "odour_facts": "Odour facts",
    }
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Platform health</title><style>{STYLE}</style></head><body><main>
<h1>Platform health</h1><p>Generated {now_utc()[:16]} UTC</p>
<div class="tiles">{tiles_html}</div>
<section><h2>Incidents</h2><p>Opened and closed automatically by the monitor.</p>
{incidents_html}</section>
<section><h2>Sources</h2><p>{files.get("loaded", 0)} files loaded, {files.get("skipped", 0)}
skipped because nothing changed, {files.get("rejected", 0)} rejected.</p>
{_table(sources, source_columns, ("ingredients", "odour_facts"))}</section>
<section><h2>Do the sources agree?</h2>
<p>Average share of descriptors in common, on the ingredients that both sources describe.
Of {int(totals["compared"]):,} ingredients described by several sources,
{int(totals["confirmed"]):,} have at least one descriptor confirmed by two of them.</p>
{_heatmap(agreement)}</section>
</main></body></html>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path
