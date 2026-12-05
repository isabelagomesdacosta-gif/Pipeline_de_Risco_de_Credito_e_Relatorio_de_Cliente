-- Formato longo: uma observação por série, referência e origem.
-- A conversão para data, a competência ano_mes e o enriquecimento virão depois.
select
    codigo_serie,
    data as data_referencia,
    valor as valor_indicador_percentual,
    _ingested_at,
    _source_file,
    _source_sha256,
    _source_row_number
from {{ source('bronze', 'raw_macro_bcb') }}
