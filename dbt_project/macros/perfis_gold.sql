{% macro id_perfil_credito(arquivo, checksum, posicao) -%}
md5(cast(jsonb_build_array({{ arquivo }}, {{ checksum }}, {{ posicao }}) as text))
{%- endmacro %}

{% macro faixa_etaria_gold(idade) -%}
case
    when {{ idade }} is null then 'Não informado'
    when {{ idade }} <= 0 or {{ idade }} > 122 then 'Fora do domínio'
    when {{ idade }} <= 29 then 'Até 29 anos'
    when {{ idade }} <= 39 then '30–39 anos'
    when {{ idade }} <= 49 then '40–49 anos'
    when {{ idade }} <= 59 then '50–59 anos'
    else '60 anos ou mais'
end
{%- endmacro %}

{% macro faixa_renda_gold(renda) -%}
case
    when {{ renda }} is null then 'Não informado'
    when {{ renda }} <= 0 then 'Fora do domínio'
    when {{ renda }} <= 25000 then 'Até 25.000'
    when {{ renda }} <= 50000 then '> 25.000 a 50.000'
    when {{ renda }} <= 75000 then '> 50.000 a 75.000'
    when {{ renda }} <= 100000 then '> 75.000 a 100.000'
    else '> 100.000'
end
{%- endmacro %}
