-- Registros fora da base de consumo, preservados com origem e motivo.
select *,
    concat_ws(';',
        case when idade_anos > 122 then 'idade_acima_122' end,
        case when tempo_emprego_anos > idade_anos then 'tempo_emprego_maior_idade' end
    ) as _motivo_rejeicao
from {{ ref('credito_deduplicado') }}
where idade_anos > 122 or tempo_emprego_anos > idade_anos
