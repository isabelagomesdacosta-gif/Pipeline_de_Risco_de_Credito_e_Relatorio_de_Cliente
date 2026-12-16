-- A fonte não tem datas contratuais: agregado por arquivo/versão, sem mês fictício.
select
    _source_file, _source_sha256,
    count(*) as quantidade_registros,
    count(*) filter (where flag_inadimplente in (0, 1)) as quantidade_alvos_validos,
    count(*) filter (where flag_inadimplente = 1) as quantidade_inadimplentes,
    sum(valor_emprestimo) as valor_total_emprestimos,
    avg(valor_emprestimo) as ticket_medio,
    100::numeric * count(*) filter (where flag_inadimplente = 1)
        / nullif(count(*) filter (where flag_inadimplente in (0, 1)), 0)
        as taxa_inadimplencia_percentual,
    -- Montante da fonte, não saldo devedor atual, EAD ou perda esperada.
    coalesce(sum(valor_emprestimo) filter (where flag_inadimplente = 1), 0::numeric)
        as valor_emprestimos_inadimplentes,
    count(probabilidade_inadimplencia) as quantidade_com_score
from {{ ref('fct_contratos') }}
group by _source_file, _source_sha256
