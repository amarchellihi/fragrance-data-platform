with behavior as (
    select
        {{ field('Stimulus') }} as source_ref,
        {{ field('Labels') }} as raw_labels,
        _release as source_release,
        _loaded_at as loaded_at
    from {{ source('raw', 'arctander_behavior') }}
    where {{ latest_batch(source('raw', 'arctander_behavior')) }}
),

stimuli as (
    select
        {{ field('Stimulus') }} as source_ref,
        {{ to_integer(field('new_CID')) }} as cid,
        {{ field('CAS') }} as cas
    from {{ source('raw', 'arctander_stimuli') }}
    where {{ latest_batch(source('raw', 'arctander_stimuli')) }}
)

select
    'arctander' as source_key,
    behavior.source_ref,
    stimuli.cid,
    stimuli.cas,
    cast(null as varchar) as smiles,
    {{ normalise_label_list('behavior.raw_labels') }} as labels,
    behavior.source_release,
    behavior.loaded_at
from behavior
left join stimuli on behavior.source_ref = stimuli.source_ref
