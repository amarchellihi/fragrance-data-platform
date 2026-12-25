-- For each pair of sources: on the ingredients they share, how much do their descriptors overlap?
-- overlap = shared descriptors / all descriptors used by either source (Jaccard index).
with facts as (
    select
        source_key,
        ingredient_key,
        descriptor_key
    from {{ ref('fct_ingredient_odour') }}
),

sizes as (
    select
        source_key,
        ingredient_key,
        count(*) as descriptors
    from facts
    group by source_key, ingredient_key
),

pairs as (
    select
        sizes_a.source_key as source_a,
        sizes_b.source_key as source_b,
        sizes_a.ingredient_key,
        sizes_a.descriptors as descriptors_a,
        sizes_b.descriptors as descriptors_b
    from sizes as sizes_a
    inner join sizes as sizes_b
        on
            sizes_a.ingredient_key = sizes_b.ingredient_key
            and sizes_a.source_key < sizes_b.source_key
),

shared as (
    select
        facts_a.source_key as source_a,
        facts_b.source_key as source_b,
        facts_a.ingredient_key,
        count(*) as shared_descriptors
    from facts as facts_a
    inner join facts as facts_b
        on
            facts_a.ingredient_key = facts_b.ingredient_key
            and facts_a.descriptor_key = facts_b.descriptor_key
            and facts_a.source_key < facts_b.source_key
    group by facts_a.source_key, facts_b.source_key, facts_a.ingredient_key
)

select
    pairs.source_a,
    pairs.source_b,
    count(*) as shared_ingredients,
    avg(
        cast(coalesce(shared.shared_descriptors, 0) as double)
        / (pairs.descriptors_a + pairs.descriptors_b - coalesce(shared.shared_descriptors, 0))
    ) as mean_overlap
from pairs
left join shared
    on
        pairs.source_a = shared.source_a
        and pairs.source_b = shared.source_b
        and pairs.ingredient_key = shared.ingredient_key
group by pairs.source_a, pairs.source_b
