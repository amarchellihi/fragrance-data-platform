-- What one source says about one ingredient, on a single line. Feeds the history snapshot.
with distinct_labels as (
    select distinct
        ingredient_key,
        source_key,
        source_release,
        descriptor
    from {{ ref('int_labels') }}
)

select
    ingredient_key || '|' || source_key as profile_key,
    ingredient_key,
    source_key,
    max(source_release) as source_release,
    {{ dbt.listagg('descriptor', "'; '", 'order by descriptor') }} as descriptors
from distinct_labels
group by ingredient_key, source_key
