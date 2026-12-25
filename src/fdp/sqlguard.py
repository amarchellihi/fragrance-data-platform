"""Decide whether a query written by the agent may run.

This is the second lock. The first one is the connection itself: read-only file for DuckDB, role
without any write privilege for Snowflake.
"""

from __future__ import annotations

import sqlglot
from sqlglot import exp

ALLOWED_SCHEMAS = {"raw", "staging", "intermediate", "marts", "ops", "reference", "snapshots"}
MAX_ROWS = 50
FORBIDDEN = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter,
    exp.Command, exp.Copy, exp.Set, exp.Use, exp.Into, exp.Attach, exp.Detach, exp.Pragma,
)  # fmt: skip


class ForbiddenQuery(ValueError):
    pass


def guard(sql: str, dialect: str = "duckdb") -> str:
    """Return a safe version of the query, limited to MAX_ROWS, or raise ForbiddenQuery."""
    try:
        statements = [s for s in sqlglot.parse(sql, read=dialect) if s is not None]
    except sqlglot.errors.SqlglotError as error:
        raise ForbiddenQuery(f"cannot parse the query: {str(error)[:200]}") from error
    if len(statements) != 1:
        raise ForbiddenQuery("exactly one statement is allowed")
    tree = statements[0]
    if not isinstance(tree, exp.Query):
        raise ForbiddenQuery("only SELECT is allowed")
    if forbidden := next(tree.find_all(*FORBIDDEN), None):
        raise ForbiddenQuery(f"{type(forbidden).__name__} is not allowed")

    ctes = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise ForbiddenQuery("table functions are not allowed")
        if not table.db and table.name.lower() in ctes:
            continue
        if table.catalog or table.db.lower() not in ALLOWED_SCHEMAS:
            raise ForbiddenQuery(f"use schema.table with a known schema, not {table.sql()}")
    limited = exp.select("*").from_(tree.subquery("guarded")).limit(MAX_ROWS)
    return limited.sql(dialect=dialect)
