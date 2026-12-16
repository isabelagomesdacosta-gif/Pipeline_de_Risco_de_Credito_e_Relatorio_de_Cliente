with origem as (
    select codigo_serie, data_referencia, valor_indicador_percentual,
        _ingested_at, _source_file, _source_sha256, _source_row_number
    from {{ ref('macro_mensal') }}
), destino as (
    select codigo_serie, data_referencia, valor_indicador_percentual,
        _ingested_at, _source_file, _source_sha256, _source_row_number
    from {{ ref('contexto_macro_mensal') }}
)
(select * from origem except all select * from destino)
union all
(select * from destino except all select * from origem)
