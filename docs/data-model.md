# Data model

## Layers

| Schema | Content | Written by |
| --- | --- | --- |
| `raw` | Source lines as JSON (`VARIANT` on Snowflake), append-only, with batch, release and hash | `fdp ingest` |
| `staging` | One view per source, same columns everywhere, last batch only | dbt |
| `intermediate` | Identity of ingredients, one line per descriptor | dbt |
| `reference` | Synonyms and families, versioned as CSV files | dbt |
| `marts` | Star schema and two ready-to-read tables | dbt |
| `snapshots` | What each source said about each ingredient, over time | dbt |
| `ops` | Load audit, dbt results, measures, incidents | `fdp` |

## Star schema

```mermaid
erDiagram
    dim_source ||--o{ fct_ingredient_odour : says
    dim_ingredient ||--o{ fct_ingredient_odour : "is described"
    dim_descriptor ||--o{ fct_ingredient_odour : with
    fct_ingredient_odour {
        varchar odour_key PK
        varchar source_key FK
        varchar ingredient_key FK
        varchar descriptor_key FK
        integer best_position
        varchar source_release
        timestamp source_loaded_at
    }
    dim_ingredient {
        varchar ingredient_key PK
        bigint pubchem_cid
        varchar cas_number
        varchar ingredient_name
        varchar ingredient_type
    }
    dim_descriptor {
        varchar descriptor_key PK
        varchar descriptor
        varchar family
    }
```

**Grain of the fact table:** one source, one ingredient, one descriptor.

## Who is this ingredient?

The key uses the first identifier available, from the most to the least reliable:

1. PubChem number, given by the source or found through the CAS number in another source
2. structure (SMILES)
3. CAS number, for natural materials such as oils and extracts
4. source and line number, as a last resort

A CAS number seen with two different PubChem numbers is not used to link sources.

## Tables for consumers

`mart_ingredient_profile` has one line per ingredient, with a `confidence` column: `confirmed` (two
sources share a descriptor), `sources disagree`, or `single source`.

`mart_source_agreement` measures the overlap of each pair of sources (Jaccard index).

```sql
-- Woody ingredients on which at least three sources were compared
select ingredient_name, cas_number, shared_descriptors, source_count
from marts.mart_ingredient_profile
where main_family = 'woody' and confidence = 'confirmed' and source_count >= 3
order by source_count desc, ingredient_name;
```
