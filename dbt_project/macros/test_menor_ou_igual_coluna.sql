{% test menor_ou_igual_coluna(model, column_name, coluna_limite) %}
select *
from {{ model }}
where {{ column_name }} is not null
  and {{ coluna_limite }} is not null
  and {{ column_name }} > {{ coluna_limite }}
{% endtest %}
