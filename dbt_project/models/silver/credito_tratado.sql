-- Tipagem explícita, sem imputar, deduplicar ou corrigir anomalias de domínio.
-- Vazios nos campos convertidos viram NULL; conteúdo inválido gera erro.
select
    cast(nullif(btrim(person_age), '') as integer) as idade_anos,
    cast(nullif(btrim(person_income), '') as numeric) as renda_anual,
    cast(person_home_ownership as text) as situacao_moradia,
    cast(nullif(btrim(person_emp_length), '') as numeric) as tempo_emprego_anos,
    cast(loan_intent as text) as finalidade_emprestimo,
    cast(loan_grade as text) as classificacao_emprestimo,
    cast(nullif(btrim(loan_amnt), '') as numeric) as valor_emprestimo,
    cast(nullif(btrim(loan_int_rate), '') as numeric) as taxa_juros_percentual,
    cast(nullif(btrim(loan_status), '') as smallint) as status_inadimplencia,
    cast(nullif(btrim(loan_percent_income), '') as numeric) as emprestimo_renda_proporcao,
    cast(cb_person_default_on_file as text) as historico_inadimplencia,
    cast(nullif(btrim(cb_person_cred_hist_length), '') as integer) as tempo_historico_credito_anos,
    _ingested_at,
    _source_file,
    _source_sha256,
    _source_row_number
from {{ source('bronze', 'raw_credito') }}
