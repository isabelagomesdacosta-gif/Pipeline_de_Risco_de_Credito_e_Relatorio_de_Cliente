select id_registro_credito
from {{ ref('fct_contratos') }}
where probabilidade_inadimplencia is not null
   or faixa_risco is distinct from 'Não avaliado'
   or recomendacao_sugerida is distinct from 'Não avaliado'
