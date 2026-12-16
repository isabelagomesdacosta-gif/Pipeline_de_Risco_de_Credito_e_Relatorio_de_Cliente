with agrupados as (
    select _grupo_avaliacao,
        jsonb_build_array(idade_anos, renda_anual, situacao_moradia,
            tempo_emprego_anos, finalidade_emprestimo, valor_emprestimo,
            tempo_historico_credito_anos, historico_inadimplencia) as vetor
    from {{ ref('abt_credito') }}
)
select 'assinatura_com_vetores_diferentes' as falha
from agrupados group by _grupo_avaliacao
having count(distinct vetor) > 1
union all
select 'vetor_com_assinaturas_diferentes'
from agrupados group by vetor
having count(distinct _grupo_avaliacao) > 1
