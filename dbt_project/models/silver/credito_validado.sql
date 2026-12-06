-- Regras: idade até 122; tempo de emprego não pode superar a idade.
-- Ausências não são rejeitadas por essas regras de domínio.
select *,
    case when renda_anual > 0
        then valor_emprestimo / renda_anual
    end as emprestimo_renda_proporcao_calculada,
    -- 0,005 = tolerância de arredondamento de duas casas da proporção original.
    -- Comparação multiplicada pela renda evita arredondar a razão para decidir.
    case when renda_anual > 0 and valor_emprestimo is not null
                   and emprestimo_renda_proporcao is not null
        then abs(emprestimo_renda_proporcao * renda_anual - valor_emprestimo)
             > 0.005::numeric * renda_anual
    end as _proporcao_renda_divergente
from {{ ref('credito_deduplicado') }}
where (idade_anos <= 122 or idade_anos is null)
  and (tempo_emprego_anos is null or idade_anos is null
       or tempo_emprego_anos <= idade_anos)
