-- Contexto do relatório: não se relaciona historicamente aos contratos sem data.
select
    {{ id_perfil_credito('_source_file', '_source_sha256', '_source_row_number') }} as id_observacao_macro,
    codigo_serie,
    cast(case codigo_serie
        when 4390 then 'Selic acumulada no mês'
        when 433 then 'IPCA mensal'
        when 21082 then 'Inadimplência da carteira total'
    end as text) as indicador,
    cast(case codigo_serie when 4390 then '% a.m.' else '%' end as text) as unidade,
    data_referencia,
    valor_indicador_percentual,
    _ingested_at, _source_file, _source_sha256, _source_row_number
from {{ ref('macro_mensal') }}
