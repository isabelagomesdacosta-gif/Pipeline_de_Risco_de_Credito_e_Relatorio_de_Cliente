-- Diferenças devem reprovar: nem perde/duplica registros, nem altera o perfil.
with origem as (
    select _source_file, _source_sha256, _source_row_number,
        idade_anos, renda_anual, situacao_moradia, tempo_emprego_anos,
        tempo_emprego_anos_observado, tempo_emprego_imputado, mediana_emprego_referencia,
        tempo_historico_credito_anos, historico_inadimplencia, _ingested_at,
        _quantidade_ocorrencias, _posicoes_origem
    from {{ ref('credito_imputado_analise') }}
), destino as (
    select _source_file, _source_sha256, _source_row_number,
        idade_anos, renda_anual, situacao_moradia, tempo_emprego_anos,
        tempo_emprego_anos_observado, tempo_emprego_imputado, mediana_emprego_referencia,
        tempo_historico_credito_anos, historico_inadimplencia, _ingested_at,
        _quantidade_ocorrencias, _posicoes_origem
    from {{ ref('dim_clientes') }}
)
(select * from origem except all select * from destino)
union all
(select * from destino except all select * from origem)
