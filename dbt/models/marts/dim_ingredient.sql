-- depends_on: {{ ref('int_labels') }}
-- This dependency is for the order only: when the tests on labels fail, the dimension must stay in
-- the same state as the facts.
with identities as (
    select
        ingredient_key,
        max(cid) as cid,
        min(cas) as cas,
        min(smiles) as smiles,
        max(case when resolved_by_cas then 1 else 0 end) = 1 as resolved_by_cas
    from {{ ref('int_ingredient_identity') }}
    group by ingredient_key
),

-- The same molecule is described in several files: keep one row, always the same one.
molecules as (
    select
        *,
        case when cid > 0 then 'cid:' || cast(cid as varchar) else 'smiles:' || md5(smiles) end
            as ingredient_key
    from {{ ref('stg_molecules') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by ingredient_key
            order by
                case source_key when 'ifra' then 1 when 'goodscents' then 2 else 3 end,
                source_key
        ) as choice
    from molecules
)

select
    identities.ingredient_key,
    identities.cid as pubchem_cid,
    identities.cas as cas_number,
    coalesce(ranked.common_name, ranked.iupac_name, identities.cas, identities.ingredient_key)
        as ingredient_name,
    ranked.iupac_name,
    coalesce(ranked.smiles, identities.smiles) as smiles,
    ranked.molecular_weight,
    case when ranked.ingredient_key is null then 'material' else 'molecule' end as ingredient_type,
    identities.resolved_by_cas
from identities
left join ranked on identities.ingredient_key = ranked.ingredient_key and ranked.choice = 1
