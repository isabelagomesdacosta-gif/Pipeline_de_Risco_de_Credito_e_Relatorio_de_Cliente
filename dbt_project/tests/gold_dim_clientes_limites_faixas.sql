-- Casos de fronteira, independentes da existência dessas idades/rendas na amostra.
-- ref torna o teste parte da seleção da dimensão: {{ ref('dim_clientes') }}
with exemplos_idade(idade, esperado) as (
    values (29, 'Até 29 anos'), (30, '30–39 anos'),
        (39, '30–39 anos'), (40, '40–49 anos'),
        (49, '40–49 anos'), (50, '50–59 anos'),
        (59, '50–59 anos'), (60, '60 anos ou mais'),
        (122, '60 anos ou mais'), (123, 'Fora do domínio'),
        (0, 'Fora do domínio'), (null::integer, 'Não informado')
), exemplos_renda(renda, esperado) as (
    values (25000::numeric, 'Até 25.000'), (25000.01, '> 25.000 a 50.000'),
        (50000, '> 25.000 a 50.000'), (50000.01, '> 50.000 a 75.000'),
        (75000, '> 50.000 a 75.000'), (75000.01, '> 75.000 a 100.000'),
        (100000, '> 75.000 a 100.000'), (100000.01, '> 100.000'),
        (0, 'Fora do domínio'), (null::numeric, 'Não informado')
)
select 'idade' as atributo, idade::text as entrada, esperado,
    {{ faixa_etaria_gold('idade') }} as obtido
from exemplos_idade
where {{ faixa_etaria_gold('idade') }} is distinct from esperado
union all
select 'renda', renda::text, esperado, {{ faixa_renda_gold('renda') }}
from exemplos_renda
where {{ faixa_renda_gold('renda') }} is distinct from esperado
