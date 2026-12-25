-- Every descriptor extracted from the sources must reach the fact table, and nothing else.
with expected as (
    select distinct
        source_key,
        ingredient_key,
        md5(descriptor) as descriptor_key
    from {{ ref('int_labels') }}
),

served as (
    select
        source_key,
        ingredient_key,
        descriptor_key
    from {{ ref('fct_ingredient_odour') }}
)

select
    coalesce(expected.source_key, served.source_key) as source_key,
    coalesce(expected.ingredient_key, served.ingredient_key) as ingredient_key
from expected
full outer join served
    on
        expected.source_key = served.source_key
        and expected.ingredient_key = served.ingredient_key
        and expected.descriptor_key = served.descriptor_key
where expected.source_key is null or served.source_key is null
