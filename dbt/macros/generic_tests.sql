{# A label that still holds a separator means a source changed its list format. #}
{% test single_label(model, column_name) %}
    select {{ column_name }}
    from {{ model }}
    where
        {{ column_name }} like '%;%'
        or {{ column_name }} like '%,%'
        or {{ column_name }} like '%|%'
        or {{ column_name }} like '%[%'
{% endtest %}

{% test unique_combination(model, columns) %}
    select {{ columns | join(', ') }}
    from {{ model }}
    group by {{ columns | join(', ') }}
    having count(*) > 1
{% endtest %}
