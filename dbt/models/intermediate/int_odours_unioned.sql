{% for source_key in var('sources') %}
select
    source_key,
    source_ref,
    cid,
    cas,
    smiles,
    labels,
    source_release,
    loaded_at
from {{ ref('stg_' ~ source_key ~ '__odours') }}
{% if not loop.last %}union all{% endif %}
{% endfor %}
