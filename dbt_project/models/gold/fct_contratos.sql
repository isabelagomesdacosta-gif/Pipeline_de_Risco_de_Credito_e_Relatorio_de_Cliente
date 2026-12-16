-- Um registro elegível por arquivo/versão/posição, não ID real de contrato.
select
    {{ id_perfil_credito('_source_file', '_source_sha256', '_source_row_number') }} as id_registro_credito,
    {{ id_perfil_credito('_source_file', '_source_sha256', '_source_row_number') }} as id_perfil_credito,
    finalidade_emprestimo,
    cast(case finalidade_emprestimo
        when 'EDUCATION' then 'Educação'
        when 'MEDICAL' then 'Despesas médicas'
        when 'VENTURE' then 'Empreendimento'
        when 'PERSONAL' then 'Pessoal'
        when 'DEBTCONSOLIDATION' then 'Consolidação de dívidas'
        when 'HOMEIMPROVEMENT' then 'Melhoria do imóvel'
    end as text) as finalidade_emprestimo_descricao,
    valor_emprestimo,
    taxa_juros_percentual,
    taxa_juros_percentual_observada,
    taxa_juros_imputada,
    mediana_juros_referencia,
    classificacao_emprestimo,
    emprestimo_renda_proporcao,
    emprestimo_renda_proporcao_calculada,
    100::numeric * emprestimo_renda_proporcao_calculada as emprestimo_renda_percentual,
    _proporcao_renda_divergente,
    status_inadimplencia as flag_inadimplente,
    -- Sem modelo: ausência de score não é risco baixo.
    null::numeric as probabilidade_inadimplencia,
    'Não avaliado'::text as faixa_risco,
    'Não avaliado'::text as recomendacao_sugerida,
    _ingested_at, _source_file, _source_sha256, _source_row_number,
    _quantidade_ocorrencias, _posicoes_origem
from {{ ref('credito_imputado_analise') }}
