-- Gives every source row a stable ingredient key.
-- The numbers chosen by the sources are not used when they are negative: they changed for 34
-- molecules between two releases. The structure (SMILES) or the CAS number did not.
with resolved as (
    select
        odours.source_key,
        odours.source_ref,
        odours.cas,
        odours.smiles,
        odours.labels,
        odours.source_release,
        odours.loaded_at,
        case when odours.cid > 0 then odours.cid else cas_to_cid.cid end as cid,
        coalesce(odours.cid, 0) <= 0 and cas_to_cid.cid is not null as resolved_by_cas
    from {{ ref('int_odours_unioned') }} as odours
    left join {{ ref('int_cas_to_cid') }} as cas_to_cid on odours.cas = cas_to_cid.cas
)

select
    *,
    case
        when cid is not null then 'cid:' || cast(cid as varchar)
        when smiles is not null then 'smiles:' || md5(smiles)
        when cas is not null then 'cas:' || cas
        else source_key || ':' || source_ref
    end as ingredient_key
from resolved
