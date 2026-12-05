-- Primeiro incremento da Silver: somente os nomes das colunas mudam.
-- Valores, tipos, duplicatas, anomalias e versões da fonte são preservados.
select
    person_age as idade_anos,
    person_income as renda_anual,
    person_home_ownership as situacao_moradia,
    person_emp_length as tempo_emprego_anos,
    loan_intent as finalidade_emprestimo,
    loan_grade as classificacao_emprestimo,
    loan_amnt as valor_emprestimo,
    loan_int_rate as taxa_juros_percentual,
    loan_status as status_inadimplencia,
    loan_percent_income as emprestimo_renda_proporcao,
    cb_person_default_on_file as historico_inadimplencia,
    cb_person_cred_hist_length as tempo_historico_credito_anos,
    _ingested_at,
    _source_file,
    _source_sha256,
    _source_row_number
from {{ source('bronze', 'raw_credito') }}
