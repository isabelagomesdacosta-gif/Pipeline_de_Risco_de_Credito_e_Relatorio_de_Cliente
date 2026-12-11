-- Premissa de estudo: cada linha elegível representa uma pessoa na versão selecionada.
-- A chave arquivo/versão/posição é técnica; a fonte não comprova identidade real.
select
    {{ id_perfil_credito('_source_file', '_source_sha256', '_source_row_number') }} as id_perfil_credito,
    idade_anos,
    {{ faixa_etaria_gold('idade_anos') }} as faixa_etaria,
    renda_anual,
    {{ faixa_renda_gold('renda_anual') }} as faixa_renda_anual,
    situacao_moradia,
    cast(case situacao_moradia
        when 'RENT' then 'Aluguel'
        when 'MORTGAGE' then 'Imóvel com hipoteca'
        when 'OWN' then 'Imóvel próprio'
        when 'OTHER' then 'Outra situação'
    end as text) as situacao_moradia_descricao,
    tempo_emprego_anos,
    tempo_emprego_anos_observado,
    tempo_emprego_imputado,
    mediana_emprego_referencia,
    tempo_historico_credito_anos,
    historico_inadimplencia,
    cast(case historico_inadimplencia
        when 'Y' then 'Sim'
        when 'N' then 'Não'
    end as text) as historico_inadimplencia_descricao,
    _ingested_at,
    _source_file,
    _source_sha256,
    _source_row_number,
    _quantidade_ocorrencias,
    _posicoes_origem
from {{ ref('credito_imputado_analise') }}
