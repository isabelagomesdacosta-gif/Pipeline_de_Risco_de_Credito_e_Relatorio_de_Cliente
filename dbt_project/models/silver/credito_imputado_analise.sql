-- Imputação descritiva por snapshot, sem alterar os observados em credito_tratado.
-- Não usar como entrada do ML: nesse caso, ajustar imputação somente no treino.
with base as (
    select * from {{ ref('credito_validado') }}
), valores_observados as (
    select _source_file, _source_sha256, 'emprego' as atributo,
           tempo_emprego_anos as valor
    from base where tempo_emprego_anos is not null
    union all
    select _source_file, _source_sha256, 'juros' as atributo,
           taxa_juros_percentual as valor
    from base where taxa_juros_percentual is not null
), valores_ordenados as (
    select *,
        row_number() over (
            partition by _source_file, _source_sha256, atributo order by valor
        ) as posicao,
        count(*) over (
            partition by _source_file, _source_sha256, atributo
        ) as total
    from valores_observados
), medianas as (
    -- Média exata dos dois valores centrais quando a contagem é par.
    -- NUMERIC preservado, sem converter para ponto flutuante.
    select _source_file, _source_sha256,
        avg(valor) filter (where atributo = 'emprego') as mediana_emprego,
        avg(valor) filter (where atributo = 'juros') as mediana_juros
    from valores_ordenados
    where posicao in ((total + 1) / 2, (total + 2) / 2)
    group by _source_file, _source_sha256
)
select
    b.idade_anos,
    b.renda_anual,
    b.situacao_moradia,
    coalesce(b.tempo_emprego_anos, m.mediana_emprego) as tempo_emprego_anos,
    b.finalidade_emprestimo,
    b.classificacao_emprestimo,
    b.valor_emprestimo,
    coalesce(b.taxa_juros_percentual, m.mediana_juros) as taxa_juros_percentual,
    b.status_inadimplencia,
    b.emprestimo_renda_proporcao,
    b.historico_inadimplencia,
    b.tempo_historico_credito_anos,
    b._ingested_at,
    b._source_file,
    b._source_sha256,
    b._source_row_number,
    b.tempo_emprego_anos as tempo_emprego_anos_observado,
    b.taxa_juros_percentual as taxa_juros_percentual_observada,
    (b.tempo_emprego_anos is null and m.mediana_emprego is not null) as tempo_emprego_imputado,
    (b.taxa_juros_percentual is null and m.mediana_juros is not null) as taxa_juros_imputada,
    m.mediana_emprego as mediana_emprego_referencia,
    m.mediana_juros as mediana_juros_referencia,
    b._quantidade_ocorrencias,
    b._posicoes_origem,
    b.emprestimo_renda_proporcao_calculada,
    b._proporcao_renda_divergente
from base b
left join medianas m using (_source_file, _source_sha256)
