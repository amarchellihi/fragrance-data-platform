{#
  Sources write lists of descriptors in three ways:
      woody;pine      ['woody', 'pine']      woody, pine
  Bring them all to `woody;pine`. `translate` turns , and ( into ; and drops [ ] ) ' and ".
#}
{% macro normalise_label_list(expression) -%}
    nullif(translate(lower({{ expression }}), ',([])''"', ';;'), '')
{%- endmacro %}

{# One row per descriptor. Exposes `position` (1-based) and `label`. #}
{% macro explode_labels(relation, column) -%}
    {{ return(adapter.dispatch('explode_labels')(relation, column)) }}
{%- endmacro %}

{% macro duckdb__explode_labels(relation, column) -%}
    select
        source_rows.*,
        parts.position,
        trim(parts.label) as label
    from {{ relation }} as source_rows,
        unnest(string_split(source_rows.{{ column }}, ';')) with ordinality as parts (label, position)
{%- endmacro %}

{% macro snowflake__explode_labels(relation, column) -%}
    select
        source_rows.*,
        parts.index + 1 as position,
        trim(parts.value::varchar) as label
    from {{ relation }} as source_rows,
        lateral flatten(input => split(source_rows.{{ column }}, ';')) as parts
{%- endmacro %}
