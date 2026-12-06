-- Formato longo: uma observação por série, referência e origem.
-- Data BCB interpretada explicitamente como DD/MM/AAAA, sem depender do DateStyle.
-- A competência ano_mes e o enriquecimento virão depois.
select
    cast(nullif(btrim(codigo_serie), '') as integer) as codigo_serie,
    {{ converter_data_bcb('data') }} as data_referencia,
    cast(nullif(btrim(valor), '') as numeric) as valor_indicador_percentual,
    _ingested_at,
    _source_file,
    _source_sha256,
    _source_row_number
from {{ source('bronze', 'raw_macro_bcb') }}
