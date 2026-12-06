{% test unique_composta(model, colunas) %}
-- Cada linha retornada representa uma combinação repetida.
-- Ausências são verificadas separadamente pelos testes not_null.
select
    {{ colunas | join(', ') }},
    count(*) as quantidade
from {{ model }}
group by {{ colunas | join(', ') }}
having count(*) > 1
{% endtest %}
