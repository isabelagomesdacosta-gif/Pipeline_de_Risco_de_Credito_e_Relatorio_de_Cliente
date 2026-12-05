# Etapa 3 — Camada Silver

## Primeiro incremento: nomes em português e snake_case

Os modelos dbt criam as views `silver.credito_tratado` e `silver.macro_mensal`
no PostgreSQL local. 

Este incremento atende somente à padronização dos nomes. Os campos de negócio
continuam `TEXT`, inclusive códigos e datas. Valores em inglês, vazios,
duplicatas e anomalias continuam presentes para tratamento nas próximas tarefas.
O nome `credito_tratado` identifica o modelo final planejado, mas ainda não
significa que os dados foram higienizados. As quatro colunas técnicas mantêm
os nomes e tipos existentes.

As views incluem **todas as versões/coletas da Bronze**. Por enquanto não há
seleção automática da mais recente nem deduplicação entre snapshots. Ao analisar,
selecionar a origem por `_source_file` e `_source_sha256`, como no EDA 1.

## Dicionário de nomes e unidades — crédito

Referência: [descrição do dataset no Kaggle](https://www.kaggle.com/datasets/laotse/credit-risk-dataset).
Consulta em 05/12/2026. A descrição pública confirma renda anual e tempo de emprego
em anos, mas não explicita todas as unidades, a moeda ou o período dos juros.
O nome de uma coluna não completa metadados ausentes na fonte.

| Coluna na Bronze | Nome na Silver | Unidade, escala e significado |
| --- | --- | --- |
| `person_age` | `idade_anos` | Idade; anos é a interpretação de domínio adotada para esse campo e usada no EDA 1. |
| `person_income` | `renda_anual` | Renda anual, conforme a fonte; moeda não especificada. Não atribuir BRL ou USD. |
| `person_home_ownership` | `situacao_moradia` | Categoria de situação da moradia; sem unidade. |
| `person_emp_length` | `tempo_emprego_anos` | Tempo de emprego em anos, explicitado pela fonte. |
| `loan_intent` | `finalidade_emprestimo` | Categoria de finalidade; sem unidade. |
| `loan_grade` | `classificacao_emprestimo` | Código da classificação do empréstimo; sem unidade. |
| `loan_amnt` | `valor_emprestimo` | Montante do empréstimo; moeda não especificada. |
| `loan_int_rate` | `taxa_juros_percentual` | Escala interpretada como percentual pelos valores observados, como 16.02 para 16,02%; a fonte descreve apenas taxa de juros, sem confirmar periodicidade. Não rotular a.a. ou a.m. |
| `loan_status` | `status_inadimplencia` | Código: 0 = não inadimplente; 1 = inadimplente, conforme o Kaggle. Continua texto neste incremento. |
| `loan_percent_income` | `emprestimo_renda_proporcao` | A fonte descreve percentual da renda, mas armazena frações como 0.59. Adotada escala de proporção: 0,59 equivale a 59%, sem multiplicar por 100. É compatível com montante/renda anual arredondado; não representa parcela mensal/renda mensal. |
| `cb_person_default_on_file` | `historico_inadimplencia` | Código de inadimplência histórica; valores originais preservados. Não assumir disponibilidade na aprovação sem checagem de vazamento. |
| `cb_person_cred_hist_length` | `tempo_historico_credito_anos` | Duração do histórico de crédito; anos é a interpretação de domínio adotada no EDA 1. A descrição pública não explicita a unidade. |

As escalas interpretadas ficam documentadas separadamente das unidades explícitas.
Não houve conversão monetária, multiplicação de taxas nem cálculo de variáveis.
Uma confirmação adicional do dicionário da fonte poderá revisar esses nomes.

## Dicionário de nomes e unidades — indicadores macroeconômicos

| Coluna na Bronze | Nome na Silver | Significado |
| --- | --- | --- |
| `codigo_serie` | `codigo_serie` | Identificador da série SGS; sem unidade. |
| `data` | `data_referencia` | Referência original em texto DD/MM/AAAA, ainda sem casting nem criação de `ano_mes`. Não é data de publicação. |
| `valor` | `valor_indicador_percentual` | Valor em escala percentual; a interpretação depende da série, conforme abaixo. |

As séries já estão identificadas na documentação da ingestão e no glossário:
4390 = Selic acumulada no mês (% a.m.); 433 = variação mensal do IPCA (%);
21082 = inadimplência da carteira total (%), incluindo crédito livre e direcionado.
Em formato longo, o código mantém a distinção entre essas medidas.

O modelo `macro_mensal` ainda não agrega, pivota ou garante unicidade por mês:
apenas expõe as observações mensais existentes com nomes padronizados e origem.
Não há JOIN com os contratos nem criação de datas contratuais.

## Execução local

Na raiz, com `.env` e a Bronze já preparados:

```powershell
.\.venv311\Scripts\python.exe -m pip install -r requirements.txt
.\.venv311\Scripts\python.exe -m src.transformation.construir_silver
```

O executor usa a configuração existente de `src/database/config.py` e carrega
o `.env` sem exibir a senha. `profiles.yml` contém apenas referências a variáveis
de ambiente; a senha é passada como variável secreta do dbt.
O schema padrão deste perfil é `silver`, sem um sufixo adicional de schema.

Arquivos principais para revisão:

- `dbt_project/models/silver/credito_tratado.sql`: aliases das 12 colunas de crédito.
- `dbt_project/models/silver/macro_mensal.sql`: aliases dos campos macroeconômicos.
- `dbt_project/models/sources.yml`: referências às duas tabelas Bronze.
- `dbt_project/dbt_project.yml` e `dbt_project/profiles.yml`: configuração mínima do dbt.
- `src/transformation/construir_silver.py`: execução local dos dois modelos.

As próximas entregas implementarão casting, tratamento de ausências e anomalias,
regras de duplicatas, categorias em português e testes de qualidade.
A configuração segue a [documentação de perfis do dbt](https://docs.getdbt.com/docs/local/profiles.yml).

## Verificação local — 05/12/2026

- dbt executado com sucesso: dois modelos, sem erros ou avisos.
- `silver.credito_tratado`: 32.581 linhas, 12 campos de negócio e 4 técnicos.
- `silver.macro_mensal`: 216 linhas, 3 campos de dados e 4 técnicos.
- Comparação multiconjunto com `EXCEPT ALL` nas duas direções: zero diferenças
  nos valores e na multiplicidade das linhas de cada view em relação à Bronze.
- Tipos conferidos no catálogo do PostgreSQL: idênticos aos da origem.
- Nomes conferidos em `snake_case`; colunas de auditoria preservadas.
- Dependências verificadas com `pip check`: nenhuma incompatibilidade encontrada.

Esta conferência valida o incremento de nomenclatura. Os testes automatizados de
qualidade de negócio da Etapa 3 ainda serão implementados.
