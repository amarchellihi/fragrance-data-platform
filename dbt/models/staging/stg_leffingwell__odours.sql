-- 35 molecules have no PubChem id: the source gives them a negative number, and 34 of these numbers
-- changed in the 2023-04 release. SMILES is carried along so the molecules can still be recognised
-- (see int_ingredient_identity).
with behavior as (
    select
        {{ field('Stimulus') }} as source_ref,
        {{ field('Labels') }} as raw_labels,
        _release as source_release,
        _loaded_at as loaded_at
    from {{ source('raw', 'leffingwell_behavior') }}
    where {{ latest_batch(source('raw', 'leffingwell_behavior')) }}
),

stimuli as (
    select
        {{ field('Stimulus') }} as source_ref,
        {{ to_integer(field('CID')) }} as cid,
        {{ field('cas') }} as cas,
        {{ field('IsomericSMILES') }} as smiles
    from {{ source('raw', 'leffingwell_stimuli') }}
    where {{ latest_batch(source('raw', 'leffingwell_stimuli')) }}
)

select
    'leffingwell' as source_key,
    behavior.source_ref,
    stimuli.cid,
    stimuli.cas,
    stimuli.smiles,
    {{ normalise_label_list('behavior.raw_labels') }} as labels,
    behavior.source_release,
    behavior.loaded_at
from behavior
left join stimuli on behavior.source_ref = stimuli.source_ref
