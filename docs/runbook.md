# Runbook

First command, always: `fdp monitor`, then `fdp triage`.

| Incident | What it means | Are consumers affected? | What to do |
| --- | --- | --- | --- |
| `rejected_file` | A file broke its contract | No, last good version served | Compare with the source. If the change is real, change `sources.yml` through a pull request |
| `schema_drift` | Columns appeared or disappeared, none of them required | No | Check that no model needs them, update `columns` in `sources.yml` |
| `failed_test` | A dbt test failed | No for the models after the test | Look at the lines in the report, fix the parsing, `fdp transform` |
| `failed_model` | A model does not run | No, last version served | Fix on a branch, CI rebuilds everything |
| `label_density` | A source gives far more or fewer descriptors than usual | Maybe | See below |
| `stale_source` | No check for 48 hours | Data gets old | Check the schedule, then the network |
| `slow_model` | A model takes three times longer than usual | No | Compare volumes before changing the warehouse size |

## `label_density`

1. Read the labels in the triage report. If they contain a separator, the list format changed.
2. Extend `normalise_label_list` in `dbt/macros/labels.sql` and add the format to the unit test
   `labels_are_parsed_whatever_the_list_format`.
3. `fdp transform`, then `fdp monitor`. The incident closes by itself.
4. If the format is the same and the source really changed: `fdp accept <source>`. The new level
   becomes the reference.

## Rebuild from zero

`raw` is append-only, so every other layer can be rebuilt from it: `fdp transform --full-refresh`.
Do this too after editing `descriptor_synonyms.csv`: the fact table only recomputes sources that
received a new file.

The snapshot is the exception. Its history is built day after day and cannot be recomputed: back it up
before dropping the database.

## Practise

`fdp chaos truncated-file`, `missing-column` or `new-separator`, find the cause, then `fdp run`.
