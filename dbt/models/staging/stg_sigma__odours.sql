-- Here the stimulus is the PubChem id when it is positive. Negative ones are mostly natural
-- materials (oils, extracts), known only by their CAS number.
with behavior as (
    select
        {{ field('Stimulus') }} as source_ref,
        {{ field('descriptors') }} as raw_labels,
        _release as source_release,
        _loaded_at as loaded_at
    from {{ source('raw', 'sigma_behavior') }}
    where {{ latest_batch(source('raw', 'sigma_behavior')) }}
),

stimuli as (
    select
        {{ field('Stimulus') }} as source_ref,
        min({{ field('CAS') }}) as cas
    from {{ source('raw', 'sigma_stimuli') }}
    where {{ latest_batch(source('raw', 'sigma_stimuli')) }}
    group by 1
)

select
    'sigma' as source_key,
    behavior.source_ref,
    case
        when {{ to_integer('behavior.source_ref') }} > 0
            then {{ to_integer('behavior.source_ref') }}
    end as cid,
    stimuli.cas,
    cast(null as varchar) as smiles,
    {{ normalise_label_list('behavior.raw_labels') }} as labels,
    behavior.source_release,
    behavior.loaded_at
from behavior
left join stimuli on behavior.source_ref = stimuli.source_ref
