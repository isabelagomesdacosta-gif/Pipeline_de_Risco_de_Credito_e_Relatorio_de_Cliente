with origem as (
    select _source_file, _source_sha256, _source_row_number,
        idade_anos, renda_anual, situacao_moradia, tempo_emprego_anos,
        finalidade_emprestimo, valor_emprestimo, tempo_historico_credito_anos,
        historico_inadimplencia, emprestimo_renda_proporcao_calculada,
        status_inadimplencia as flag_inadimplente, _ingested_at
    from {{ ref('credito_validado') }}
), destino as (
    select _source_file, _source_sha256, _source_row_number,
        idade_anos, renda_anual, situacao_moradia, tempo_emprego_anos,
        finalidade_emprestimo, valor_emprestimo, tempo_historico_credito_anos,
        historico_inadimplencia, emprestimo_renda_proporcao_calculada,
        flag_inadimplente, _ingested_at
    from {{ ref('abt_credito') }}
)
(select * from origem except all select * from destino)
union all
(select * from destino except all select * from origem)
