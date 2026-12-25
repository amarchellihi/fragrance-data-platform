with labels as (
    select
        descriptor,
        count(distinct ingredient_key) as ingredient_count,
        count(distinct source_key) as source_count
    from {{ ref('int_labels') }}
    group by descriptor
)

select
    md5(labels.descriptor) as descriptor_key,
    labels.descriptor,
    coalesce(families.family, 'unmapped') as family,
    labels.ingredient_count,
    labels.source_count
from labels
left join {{ ref('descriptor_families') }} as families on labels.descriptor = families.descriptor
