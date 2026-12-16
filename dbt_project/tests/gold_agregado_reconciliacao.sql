with esperado as (
    -- Reconciliar diretamente com a Silver, independentemente da fato.
    select _source_file, _source_sha256,
        count(*) as n, sum(valor_emprestimo) as valor,
        count(*) filter (where status_inadimplencia = 1) as inadimplentes,
        coalesce(sum(valor_emprestimo) filter (where status_inadimplencia = 1), 0::numeric) as valor_inadimplente
    from {{ ref('credito_validado') }}
    group by _source_file, _source_sha256
)
select coalesce(a._source_file, e._source_file) as arquivo
from {{ ref('agg_carteira') }} a
full join esperado e using (_source_file, _source_sha256)
where a.quantidade_registros is distinct from e.n
   or a.quantidade_alvos_validos is distinct from e.n
   or a.quantidade_inadimplentes is distinct from e.inadimplentes
   or a.valor_total_emprestimos is distinct from e.valor
   or a.valor_emprestimos_inadimplentes is distinct from e.valor_inadimplente
   or abs(a.ticket_medio * e.n - e.valor) > 0.000001
   or abs(a.taxa_inadimplencia_percentual * e.n - 100::numeric * e.inadimplentes) > 0.000001
   or a.quantidade_com_score <> 0
