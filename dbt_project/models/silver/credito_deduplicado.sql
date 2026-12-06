-- Hipótese adotada: padrões exatos representam redundância para a base analítica.
-- A Bronze e a view tipada são preservadas para rastreabilidade.
with classificados as (
    select *,
        row_number() over grupo as _ordem_ocorrencia,
        count(*) over grupo_completo as _quantidade_ocorrencias,
        array_agg(_source_row_number) over grupo_completo as _posicoes_origem
    from {{ ref('credito_tratado') }}
    window
        grupo as (
            partition by _source_file, _source_sha256,
                idade_anos, renda_anual, situacao_moradia, tempo_emprego_anos,
                finalidade_emprestimo, classificacao_emprestimo, valor_emprestimo,
                taxa_juros_percentual, status_inadimplencia,
                emprestimo_renda_proporcao, historico_inadimplencia,
                tempo_historico_credito_anos
            order by _source_row_number
        ),
        grupo_completo as (
            grupo rows between unbounded preceding and unbounded following
        )
)
select
    idade_anos, renda_anual, situacao_moradia, tempo_emprego_anos,
    finalidade_emprestimo, classificacao_emprestimo, valor_emprestimo,
    taxa_juros_percentual, status_inadimplencia, emprestimo_renda_proporcao,
    historico_inadimplencia, tempo_historico_credito_anos,
    _ingested_at, _source_file, _source_sha256, _source_row_number,
    _quantidade_ocorrencias, _posicoes_origem
from classificados
where _ordem_ocorrencia = 1
