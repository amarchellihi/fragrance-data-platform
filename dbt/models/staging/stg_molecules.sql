{% for source_key in var('sources') %}
select
    '{{ source_key }}' as source_key,
    {{ to_integer(field('CID')) }} as cid,
    {{ field('IsomericSMILES') }} as smiles,
    {{ field('IUPACName') }} as iupac_name,
    {{ field('name') }} as common_name,
    try_cast({{ field('MolecularWeight') }} as double) as molecular_weight
from {{ source('raw', source_key ~ '_molecules') }}
where {{ latest_batch(source('raw', source_key ~ '_molecules')) }}
{% if not loop.last %}union all{% endif %}
{% endfor %}
