-- Premissa: uma pessoa por registro elegível na versão selecionada, sem ID real.
-- Valores observados para pré-processar no treino.
select
    {{ id_perfil_credito('_source_file', '_source_sha256', '_source_row_number') }} as id_registro_credito,
    -- Assinatura dos oito preditores de base, SEM alvo ou metadados de origem.
    -- Normalização NUMERIC evita separar 4 de 4.0. Não identifica pessoas.
    md5(cast(jsonb_build_array(
        idade_anos, trim_scale(renda_anual), situacao_moradia,
        trim_scale(tempo_emprego_anos), finalidade_emprestimo,
        trim_scale(valor_emprestimo), tempo_historico_credito_anos,
        historico_inadimplencia
    ) as text)) as _grupo_avaliacao,
    idade_anos, renda_anual, situacao_moradia, tempo_emprego_anos,
    finalidade_emprestimo, valor_emprestimo, tempo_historico_credito_anos,
    historico_inadimplencia,
    emprestimo_renda_proporcao_calculada,
    ln(1::numeric + renda_anual) as renda_anual_log1p,
    ln(1::numeric + valor_emprestimo) as valor_emprestimo_log1p,
    emprestimo_renda_proporcao_calculada
        * case when finalidade_emprestimo = 'DEBTCONSOLIDATION' then 1 else 0 end
        as proporcao_x_consolidacao,
    status_inadimplencia as flag_inadimplente,
    _ingested_at, _source_file, _source_sha256, _source_row_number
from {{ ref('credito_validado') }}
