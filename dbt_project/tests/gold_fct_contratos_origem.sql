with origem as (
    select _source_file, _source_sha256, _source_row_number,
        valor_emprestimo, finalidade_emprestimo, taxa_juros_percentual,
        taxa_juros_percentual_observada, taxa_juros_imputada,
        mediana_juros_referencia, classificacao_emprestimo,
        emprestimo_renda_proporcao, emprestimo_renda_proporcao_calculada,
        _proporcao_renda_divergente, status_inadimplencia as flag_inadimplente,
        _ingested_at, _quantidade_ocorrencias, _posicoes_origem
    from {{ ref('credito_imputado_analise') }}
), destino as (
    select _source_file, _source_sha256, _source_row_number,
        valor_emprestimo, finalidade_emprestimo, taxa_juros_percentual,
        taxa_juros_percentual_observada, taxa_juros_imputada,
        mediana_juros_referencia, classificacao_emprestimo,
        emprestimo_renda_proporcao, emprestimo_renda_proporcao_calculada,
        _proporcao_renda_divergente, flag_inadimplente,
        _ingested_at, _quantidade_ocorrencias, _posicoes_origem
    from {{ ref('fct_contratos') }}
)
(select * from origem except all select * from destino)
union all
(select * from destino except all select * from origem)
