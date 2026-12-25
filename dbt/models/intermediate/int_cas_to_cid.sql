-- A material known only by its CAS number in one source may have a PubChem id in another one.
-- Only unambiguous pairs are used: a CAS seen with two different ids is left out.
select
    cas,
    min(cid) as cid
from {{ ref('int_odours_unioned') }}
where cas is not null and cid > 0
group by cas
having count(distinct cid) = 1
