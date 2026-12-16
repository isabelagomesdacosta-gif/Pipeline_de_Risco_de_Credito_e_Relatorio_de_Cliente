{% set abt = ref('abt_credito') %}
-- Qualquer coluna nova precisa de decisão explícita de uso; não basta não ter NULL.
select column_name
from information_schema.columns
where table_schema = '{{ abt.schema }}' and table_name = '{{ abt.identifier }}'
and column_name not in (
    'id_registro_credito', '_grupo_avaliacao',
    'idade_anos', 'renda_anual', 'situacao_moradia', 'tempo_emprego_anos',
    'finalidade_emprestimo', 'valor_emprestimo', 'tempo_historico_credito_anos',
    'historico_inadimplencia', 'emprestimo_renda_proporcao_calculada',
    'renda_anual_log1p', 'valor_emprestimo_log1p', 'proporcao_x_consolidacao',
    'flag_inadimplente', '_ingested_at', '_source_file', '_source_sha256', '_source_row_number'
)
