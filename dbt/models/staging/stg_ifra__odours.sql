-- IFRA ranks up to three descriptors by order of importance: the order is kept.
with behavior as (
    select
        {{ field('Stimulus') }} as source_ref,
        concat_ws(
            ';',
            {{ field('Descriptor 1') }},
            coalesce({{ field('Descriptor 2') }}, ''),
            coalesce({{ field('Descriptor 3') }}, '')
        ) as raw_labels,
        _release as source_release,
        _loaded_at as loaded_at
    from {{ source('raw', 'ifra_behavior') }}
    where {{ latest_batch(source('raw', 'ifra_behavior')) }}
),

stimuli as (
    select
        {{ field('Stimulus') }} as source_ref,
        {{ to_integer(field('CID')) }} as cid
    from {{ source('raw', 'ifra_stimuli') }}
    where {{ latest_batch(source('raw', 'ifra_stimuli')) }}
)

select
    'ifra' as source_key,
    behavior.source_ref,
    stimuli.cid,
    cast(null as varchar) as cas,
    cast(null as varchar) as smiles,
    {{ normalise_label_list('behavior.raw_labels') }} as labels,
    behavior.source_release,
    behavior.loaded_at
from behavior
left join stimuli on behavior.source_ref = stimuli.source_ref
