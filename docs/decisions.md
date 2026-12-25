# Decisions

**DuckDB by default, Snowflake as the target.** Anyone can run the project in a few minutes, and CI
costs nothing. Differences between the two engines are kept in two places: `warehouse.py` for loading
and two dbt macros. The price: DuckDB accepts one writer at a time, so Dagster runs the steps one
after the other.

**ELT, with raw lines kept as JSON.** A new column does not break the load, and a parsing mistake can
be fixed without downloading again. The price: types are only checked in staging.

**Contracts at the door, tests in the middle.** The contract sees structure (columns, volume). It
cannot see that `woody|pine` is a list written in a new way: this needs a test on the content. The
`new-separator` scenario exists to show the difference.

**`delete+insert` per source, not `merge`.** The files are full extracts. When a source withdraws a
descriptor, a merge would leave the old line in place. `assert_no_label_lost` checks that the fact
table contains everything it should, and nothing more.

**Dimensions wait for the tests as well.** `dim_ingredient` does not need the descriptors, but it
depends on them in the graph. Otherwise a failed test would leave new dimensions next to old facts.

**One warehouse per use on Snowflake.** Loading, transforming and reading have separate costs and
cannot slow each other down. All are XSMALL and suspend after 60 seconds, under one monthly budget.

**One role per job.** The loader writes to `raw` but cannot touch the marts. dbt does the opposite.
The tests in `test_snowflake_scripts.py` fail if a grant breaks this rule.

**The agent proposes, a person decides.** It has no tool to act. A wrong diagnosis costs a few minutes
of reading; a wrong automatic repair could damage the data. The playbook mode comes first because it
gives the same answer every time and needs no model.

**What I would add with more data:** loading files as they arrive (Snowpipe), clustering, and dbt runs
limited to the models changed in a pull request. At 60,000 lines they would only add complexity.
