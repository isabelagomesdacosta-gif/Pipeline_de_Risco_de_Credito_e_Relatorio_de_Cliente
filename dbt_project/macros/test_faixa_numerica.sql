{% test faixa_numerica(model, column_name, minimo=none, maximo=none, minimo_inclusivo=true) %}
-- NULL é tratado por not_null quando o preenchimento é obrigatório.
select *
from {{ model }}
where {{ column_name }} is not null
  and (
    lower(cast({{ column_name }} as text)) in ('nan', 'infinity', '-infinity')
    {% if minimo is not none %}
    or {{ column_name }} {{ '<' if minimo_inclusivo else '<=' }} {{ minimo }}
    {% endif %}
    {% if maximo is not none %}
    or {{ column_name }} > {{ maximo }}
    {% endif %}
  )
{% endtest %}
