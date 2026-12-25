{# One database per environment, so schemas keep their plain names (marts, not dev_marts). #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}
