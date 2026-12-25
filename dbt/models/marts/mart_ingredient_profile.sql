-- One line per ingredient, ready to read: how it smells, and how far the sources agree.
with facts as (
    select
        facts.ingredient_key,
        facts.source_key,
        descriptors.descriptor,
        descriptors.family
    from {{ ref('fct_ingredient_odour') }} as facts
    inner join {{ ref('dim_descriptor') }} as descriptors
        on facts.descriptor_key = descriptors.descriptor_key
),

coverage as (
    select
        ingredient_key,
        count(distinct source_key) as source_count
    from facts
    group by ingredient_key
),

votes as (
    select
        ingredient_key,
        descriptor,
        count(distinct source_key) as votes
    from facts
    group by ingredient_key, descriptor
),

agreement as (
    select
        ingredient_key,
        count(*) as descriptor_count,
        sum(case when votes >= 2 then 1 else 0 end) as shared_descriptor_count,
        {{ dbt.listagg(
            "case when votes >= 2 then descriptor end", "'; '", "order by votes desc, descriptor"
        ) }} as shared_descriptors,
        {{ dbt.listagg("descriptor", "'; '", "order by votes desc, descriptor") }}
            as all_descriptors
    from votes
    group by ingredient_key
),

family_votes as (
    select
        ingredient_key,
        family,
        row_number() over (
            partition by ingredient_key order by count(*) desc, family
        ) as choice
    from facts
    where family <> 'unmapped'
    group by ingredient_key, family
)

select
    ingredients.ingredient_key,
    ingredients.ingredient_name,
    ingredients.cas_number,
    coalesce(family_votes.family, 'unmapped') as main_family,
    agreement.shared_descriptors,
    agreement.all_descriptors,
    cast(coverage.source_count as integer) as source_count,
    cast(agreement.descriptor_count as integer) as descriptor_count,
    cast(agreement.shared_descriptor_count as integer) as shared_descriptor_count,
    case
        when coverage.source_count = 1 then 'single source'
        when agreement.shared_descriptor_count = 0 then 'sources disagree'
        else 'confirmed'
    end as confidence
from coverage
inner join {{ ref('dim_ingredient') }} as ingredients
    on coverage.ingredient_key = ingredients.ingredient_key
inner join agreement on coverage.ingredient_key = agreement.ingredient_key
left join family_votes
    on coverage.ingredient_key = family_votes.ingredient_key and family_votes.choice = 1
