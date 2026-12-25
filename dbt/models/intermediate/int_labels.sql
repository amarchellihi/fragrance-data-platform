-- One row per source row and descriptor, with spelling variants merged.
with exploded as (
    {{ explode_labels(ref('int_ingredient_identity'), 'labels') }}
),

-- One source writes "cherry maraschino cherry": the root, then the detail. Keep the root.
rooted as (
    select
        exploded.*,
        case
            when
                label like '% % %'
                and split_part(label, ' ', 1) = split_part(label, ' ', -1)
                then split_part(label, ' ', 1)
            else label
        end as root_label
    from exploded
    where label <> ''
)

select
    rooted.ingredient_key,
    rooted.source_key,
    rooted.source_ref,
    rooted.source_release,
    rooted.loaded_at,
    rooted.position,
    rooted.label as raw_label,
    coalesce(synonyms.descriptor, rooted.root_label) as descriptor
from rooted
left join {{ ref('descriptor_synonyms') }} as synonyms on rooted.root_label = synonyms.raw_label
