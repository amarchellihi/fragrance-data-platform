{# Read one key of the semi-structured `record` column. Empty strings become null. #}
{% macro field(name) -%}
    {{ return(adapter.dispatch('field')(name)) }}
{%- endmacro %}

{% macro duckdb__field(name) -%}
    nullif(trim(json_extract_string(record, '$."{{ name }}"')), '')
{%- endmacro %}

{% macro snowflake__field(name) -%}
    nullif(trim(record:"{{ name }}"::varchar), '')
{%- endmacro %}

{# RAW is append-only. Staging reads the last batch only. #}
{% macro latest_batch(relation) -%}
    _loaded_at = (select max(latest._loaded_at) from {{ relation }} as latest)
{%- endmacro %}

{# Some files write integers as "7476.0". #}
{% macro to_integer(expression) -%}
    cast(try_cast({{ expression }} as double) as bigint)
{%- endmacro %}
