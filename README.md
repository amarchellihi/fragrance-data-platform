# Fragrance Data Platform

[![CI](https://github.com/amarchellihi/fragrance-data-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/amarchellihi/fragrance-data-platform/actions/workflows/ci.yml)

**How does an ingredient smell? It depends on who you ask.** Seven public references describe
fragrance ingredients, each with its own identifiers, vocabulary and file format, and these files
change without warning.

This project is the data platform that turns them into one table people can trust, and keeps it
trustworthy when a source breaks.

`Snowflake` `DuckDB` `SQL` `Python` `dbt` `Dagster` `GitHub Actions`

![Platform health page](docs/images/platform_health.png)

## Try it

Python 3.10 to 3.13. No account and no key needed: the default engine is DuckDB, on your machine.

```bash
git clone https://github.com/amarchellihi/fragrance-data-platform
cd fragrance-data-platform
pip install -c constraints.txt -e ".[dev,orchestration]"

fdp backfill     # replay the three real versions of the sources
fdp report       # writes reports/platform_health.html
```

Then break it:

```bash
fdp chaos new-separator   # a source starts writing woody|pine instead of woody;pine
fdp triage                # what happened, what is protected, what to do next
fdp run                   # recover
```

## How it works

```mermaid
flowchart LR
    S[7 public sources<br>21 files] -->|contract check| R[(RAW<br>append-only)]
    R --> ST[staging<br>same columns]
    ST --> I[intermediate<br>one identity,<br>one vocabulary]
    I -->|tests must pass| M[(marts<br>star schema)]
    R -.-> O[(ops<br>audit, metrics)]
    I -.-> O
    O --> MO[monitor<br>incidents]
    MO --> A[triage agent<br>read-only]
    A --> H((a person<br>decides))
```

| Part | What it does | Where |
| --- | --- | --- |
| Ingestion | Pinned downloads, contract per file, load only what changed | [`src/fdp`](src/fdp) |
| Transformation | 19 dbt models, 46 tests, history of changes (SCD2) | [`dbt`](dbt) |
| Orchestration | Dagster assets, retries, daily schedule | [`orchestration.py`](src/fdp/orchestration.py) |
| Monitoring | Incidents that open and close by themselves | [`monitor.py`](src/fdp/monitor.py) |
| Triage agent | Investigates incidents, cannot change anything | [`triage.py`](src/fdp/triage.py) |
| Snowflake | Roles, warehouses, budget, cost views, tasks | [`snowflake`](snowflake) |
| CI/CD | Lint, tests, full pipeline on both engines, manual deployment | [`.github/workflows`](.github/workflows) |

## Three real changes, three problems

The sources are kept in a public Git archive, so their past versions can be replayed. Nothing here
is staged.

**A source renamed its molecules.** 35 Leffingwell molecules have no PubChem number, so the source
gives them a negative one. In 2023, 34 of these numbers changed. With the source number as a key,
those molecules would have been duplicated. Here the key comes from the structure of the molecule,
so they keep the same identity.

**A source changed its list format.** Arctander went from `['woody', 'piney']` to `woody;pine`.
Every line of the file is different, but the history shows that the descriptors changed for 65
ingredients only.

**A column disappeared.** No model used it, so the file is accepted. The difference with the
contract is still written in the audit table.

## Choices worth discussing

- **Reject, or load and warn?** A missing required column or a 20 % drop in volume blocks the file:
  yesterday's data is better than wrong data. A new column only raises a note.
- **Tests stand between the layers, not at the end.** If a test fails on the descriptors, the marts
  are not rebuilt and consumers keep the last good version.
- **A source is replaced as a whole** (`delete+insert`), not merged. A merge would keep descriptors
  that the source has withdrawn.
- **The return to normal is not an incident.** Each measure is compared with the last normal one.
  My first version compared it with the previous one, and raised an alert when the problem was
  fixed.
- **The agent has two locks.** Its queries are checked, and its connection is read-only anyway: a
  read-only file on DuckDB, a role without write privileges on Snowflake.

More in [docs/decisions.md](docs/decisions.md).

## The agent

By default it follows a playbook: fixed queries for each kind of incident. With `--llm`, a model
chooses its own queries, for example a local one with Ollama:

```bash
fdp triage --llm     # FDP_LLM_URL, FDP_LLM_MODEL and FDP_LLM_API_KEY to change the model
```

It has three tools, all read-only, and at most eight steps. Every query it tried is listed in the
report.

## What is tested, and what is not

| | Status |
| --- | --- |
| Pipeline on DuckDB, real files, three versions | runs in CI |
| Three breakdowns, each detected then repaired | runs in CI |
| Loading and dbt models in the Snowflake dialect | runs in CI, on the [fakesnow](https://github.com/tekumara/fakesnow) emulator |
| Snowflake roles, warehouses, budget, tasks | checked by static tests, **not yet run on a real account** |
| Agent with a language model | loop, tools and refusals tested with scripted answers; the quality of a real model's answers is not measured |

Known limits: about 7 % of descriptor uses have no olfactory family yet (`unmapped`), and the
families are a simplification made for this project. Two sources that agree may also have copied
each other: `confirmed` means that they share a descriptor, not that it is true.

## Data

Files come from the [Pyrfume data archive](https://github.com/pyrfume/pyrfume-data), pinned to three
commits: IFRA Fragrance Ingredient Glossary (2019), The Good Scents Company, Leffingwell, Flavornet,
AromaDb, Sigma-Aldrich (2014) and Arctander (1960). They are downloaded when the project runs and are
**not redistributed here**. Some have their own terms, including non-commercial use only: check them
before any other use. The code is under the MIT licence.

## Documentation

[Data model](docs/data-model.md) · [Runbook](docs/runbook.md) · [Decisions](docs/decisions.md) ·
[Running on Snowflake](docs/snowflake.md)
