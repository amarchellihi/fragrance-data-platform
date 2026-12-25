{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key='source_key',
        on_schema_change='fail'
    )
}}

-- Grain: one source, one ingredient, one descriptor.
-- A source is replaced as a whole, and only when a new batch of it arrived. Replacing the whole
-- source also removes labels that the new version withdrew, which a merge would leave behind.
with latest as (
    select
        source_key,
        max(loaded_at) as loaded_at
    from {{ ref('int_ingredient_identity') }}
    group by source_key
),

-- noqa: disable=LT02
served as (
    {% if is_incremental() %}
        select
            source_key,
            max(source_loaded_at) as loaded_at
        from {{ this }}
        group by source_key
    {% else %}
        select
            source_key,
            cast(null as timestamp) as loaded_at
        from latest
    {% endif %}
),
-- noqa: enable=LT02

to_refresh as (
    select latest.source_key
    from latest
    left join served on latest.source_key = served.source_key
    where served.loaded_at is null or latest.loaded_at > served.loaded_at
),

labels as (
    select * from {{ ref('int_labels') }}
    where source_key in (select to_refresh.source_key from to_refresh)
)

select
    md5(source_key || '|' || ingredient_key || '|' || descriptor) as odour_key,
    source_key,
    ingredient_key,
    md5(descriptor) as descriptor_key,
    cast(min(position) as integer) as best_position,
    max(source_release) as source_release,
    max(loaded_at) as source_loaded_at
from labels
group by source_key, ingredient_key, descriptor
