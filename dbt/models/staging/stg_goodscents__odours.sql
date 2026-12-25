-- The stimulus is a CAS number, sometimes with an isomer suffix (10024-56-3E). Only clean ones are
-- used as CAS.
with behavior as (
    select
        {{ field('Stimulus') }} as source_ref,
        {{ field('Descriptors') }} as raw_labels,
        _release as source_release,
        _loaded_at as loaded_at
    from {{ source('raw', 'goodscents_behavior') }}
    where {{ latest_batch(source('raw', 'goodscents_behavior')) }}
),

stimuli as (
    select
        {{ field('Stimulus') }} as source_ref,
        {{ to_integer(field('CID')) }} as cid
    from {{ source('raw', 'goodscents_stimuli') }}
    where {{ latest_batch(source('raw', 'goodscents_stimuli')) }}
)

select
    'goodscents' as source_key,
    behavior.source_ref,
    stimuli.cid,
    case
        when right(behavior.source_ref, 1) between '0' and '9' then behavior.source_ref
    end as cas,
    cast(null as varchar) as smiles,
    {{ normalise_label_list('behavior.raw_labels') }} as labels,
    behavior.source_release,
    behavior.loaded_at
from behavior
left join stimuli on behavior.source_ref = stimuli.source_ref
