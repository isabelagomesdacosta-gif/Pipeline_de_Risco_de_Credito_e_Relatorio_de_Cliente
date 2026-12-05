# Etapa 3 — Camada Silver

## Padronização de nomes e tipos explícitos

Os modelos dbt criam as views `silver.credito_tratado` e `silver.macro_mensal`
no PostgreSQL local. 

O primeiro incremento padronizou os nomes; o segundo aplica casting explícito
(conversão de tipos). Os campos numéricos e a data do BCB deixam de ser `TEXT`.
Nos campos convertidos, strings vazias ou com espaços viram `NULL`, sem imputação.
Valores categóricos em inglês, duplicatas e anomalias de domínio continuam
presentes para tratamento nas próximas tarefas.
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
| `loan_status` | `status_inadimplencia` | Código: 0 = não inadimplente; 1 = inadimplente, conforme o Kaggle. Convertido para `SMALLINT`, sem impor ainda os valores aceitos. |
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
| `data` | `data_referencia` | Convertida de DD/MM/AAAA para `DATE`, com validação do formato e calendário. Não é data de publicação; `ano_mes` ainda não foi criado. |
| `valor` | `valor_indicador_percentual` | Valor em escala percentual; a interpretação depende da série, conforme abaixo. |

As séries já estão identificadas na documentação da ingestão e no glossário:
4390 = Selic acumulada no mês (% a.m.); 433 = variação mensal do IPCA (%);
21082 = inadimplência da carteira total (%), incluindo crédito livre e direcionado.
Em formato longo, o código mantém a distinção entre essas medidas.

O modelo `macro_mensal` ainda não agrega, pivota ou garante unicidade por mês:
apenas expõe as observações mensais existentes com nomes padronizados e origem.
Não há JOIN com os contratos nem criação de datas contratuais.

## Tipos definidos no segundo incremento

| Modelo | Colunas | Tipo PostgreSQL |
| --- | --- | --- |
| `credito_tratado` | `idade_anos`, `tempo_historico_credito_anos` | `INTEGER` |
| `credito_tratado` | `status_inadimplencia` | `SMALLINT` |
| `credito_tratado` | `renda_anual`, `valor_emprestimo` | `NUMERIC` |
| `credito_tratado` | `tempo_emprego_anos`, `taxa_juros_percentual`, `emprestimo_renda_proporcao` | `NUMERIC` |
| `credito_tratado` | `situacao_moradia`, `finalidade_emprestimo`, `classificacao_emprestimo`, `historico_inadimplencia` | `TEXT` |
| `macro_mensal` | `codigo_serie` | `INTEGER` |
| `macro_mensal` | `data_referencia` | `DATE` |
| `macro_mensal` | `valor_indicador_percentual` | `NUMERIC` |

`NUMERIC` é decimal exato. Sem precisão/escala fixas, preserva as casas da fonte
sem arredondamento imposto nesta etapa. O tempo de emprego aceita frações de ano;
a renda e o montante não recebem uma moeda que a fonte não especifica.
Ver [tipos numéricos do PostgreSQL](https://www.postgresql.org/docs/18/datatype-numeric.html).

Nos números, `NULLIF(BTRIM(campo), '')` remove espaços nas extremidades e converte
vazio em ausência antes do `CAST`. Códigos inteiros são convertidos diretamente
do texto, sem passagem por decimal que pudesse arredondar uma fração.
Os campos categóricos apenas recebem `CAST AS TEXT`: seus valores não são traduzidos
ou normalizados aqui.

A macro `converter_data_bcb` exige DD/MM/AAAA, reorganiza para AAAA-MM-DD e aplica
`CAST AS DATE`. O PostgreSQL rejeita datas impossíveis, como 31/02/2025.
Não usamos somente `to_date`, que pode aceitar entradas menos estritas;
ver [funções de formatação do PostgreSQL](https://www.postgresql.org/docs/18/functions-formatting.html).
Datas vazias ou nulas resultam em `NULL`.

Conteúdo preenchido incompatível com o tipo gera erro na consulta, em vez de
ser substituído por `NULL`. Como os modelos são views, o erro pode ocorrer ao
consultar uma nova linha da Bronze; criar a view com sucesso não garante a
convertibilidade dos dados. A conferência local lê todas as colunas e linhas.
A segregação de entradas inválidas poderá ser definida nas regras de qualidade.
Valores convertíveis mas anômalos, como idade 144 ou tempo de emprego 123,
permanecem para a tarefa de tratamento de domínio. Não há imputação ou exclusão.

As colunas técnicas permanecem `_ingested_at` (`TIMESTAMPTZ`), `_source_file`
e `_source_sha256` (`TEXT`), `_source_row_number` (`BIGINT`). A Bronze é preservada.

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

Arquivos principais:

- `dbt_project/models/silver/credito_tratado.sql`: aliases das 12 colunas de crédito.
- `dbt_project/models/silver/macro_mensal.sql`: aliases dos campos macroeconômicos.
- `dbt_project/models/sources.yml`: referências às duas tabelas Bronze.
- `dbt_project/macros/converter_data_bcb.sql`: conversão estrita de datas do BCB.
- `dbt_project/dbt_project.yml` e `dbt_project/profiles.yml`: configuração mínima do dbt.
- `src/transformation/construir_silver.py`: execução dos modelos Silver.

As próximas entregas completarão as regras de anomalias de domínio,
categorias em português e testes de qualidade. As regras de imputação
descritiva e deduplicação adotadas estão documentadas nas seções seguintes.
A configuração segue a [documentação de perfis do dbt](https://docs.getdbt.com/docs/local/profiles.yml).

## Verificação do primeiro incremento — 05/12/2026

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

## Verificação do segundo incremento — casting — 05/12/2026

- dbt executado com sucesso: as duas views atualizadas, sem erros ou avisos.
- Todas as colunas e linhas foram lidas e comparadas com a conversão esperada
  da Bronze: 32.581 registros de crédito e 216 observações do BCB.
- Tipos no catálogo conferidos conforme a tabela deste documento.
- `tempo_emprego_anos`: 895 ausências convertidas para `NULL`.
- `taxa_juros_percentual`: 3.116 ausências convertidas para `NULL`.
- Metadados de auditoria e valores categóricos preservados linha a linha.
- Permanecem 5 idades acima de 100 e 2 tempos de emprego maiores que a idade;
  este incremento não aplica regras de domínio.
- Casos sintéticos executados sobre o SQL dos modelos, em consultas somente
  leitura: frações de ano e decimais com mais casas preservados, vazios/nulos,
  data ambígua interpretada como dia/mês, ano bissexto válido.
- Oito entradas inválidas rejeitadas: idade/status fracionários, juros não
  numéricos, duas datas impossíveis e três formatos de data incompatíveis.

As verificações de conversão não substituem a próxima entrega de testes
automatizados de qualidade de negócio. Nenhuma linha foi removida ou imputada.

## Investigação anterior ao tratamento de nulos — 05/12/2026

A análise de proporções ausentes, impacto hipotético de exclusão, segmentos,
correlações, associação com categorias e precisão dos atributos está no
[notebook de diagnóstico](../notebooks/diagnostico_nulos_silver.ipynb).
O [registro da linha de pensamento](diagnostico_nulos_silver.md) documenta os
achados, a relevância de emprego e juros e as decisões ainda pendentes.
Esse complemento não altera o EDA 1 nem implementa o EDA 2 completo.
Nenhuma regra de imputação, deduplicação ou tratamento de outliers foi aplicada.

A investigação também inclui boxplots, `describe()`, comparação de média/mediana
e sensibilidade aos extremos, documentados na seção 7 do registro acima.
As estatísticas são descritivas e não foram aplicadas como parâmetros de imputação.

## Imputação descritiva e rastreabilidade — 05/12/2026

Após a investigação acima, foi criada a view `silver.credito_imputado_analise`:
895 ausências de emprego preenchidas com 4 anos e 3.116 de juros com 10,99%.
O executor `src.transformation.construir_silver` agora inclui esse terceiro modelo.
O cálculo usa os valores observados por arquivo/checksum e preserva NUMERIC.

`credito_tratado` mantém os observados e NULLs, como entrada futura do ML.
A nova view expõe os valores preenchidos, os originais, flags e medianas de
referência. Por usar medianas globais do snapshot, destina-se apenas à análise:
no ML, a imputação deverá ser ajustada somente no treino.

A comparação de duplicatas nos 12 campos de negócio manteve 165 linhas excedentes,
330 registros envolvidos e 165 grupos. Nenhuma colisão nova foi criada e nenhuma
linha foi excluída. O [registro da investigação](diagnostico_nulos_silver.md), seção 8,
e a Fase 7 do notebook documentam implementação, verificações e limites de uso.

## Investigação de duplicatas — 05/12/2026

O [notebook de duplicatas](../notebooks/diagnostico_duplicatas_silver.ipynb)
investiga origem, inventário e distribuição dos grupos, perfis, alvos divergentes,
impactos de uma ocorrência por padrão, separação de treino/teste e chaves do BCB.
O [registro da investigação](diagnostico_duplicatas_silver.md) documenta os resultados
e as alternativas de tratamento.

Foram confirmados 165 pares já presentes no CSV, sem colisão técnica ou novos
grupos gerados pela tipagem/imputação. Não foram encontradas duplicatas de série
e referência na coleta BCB selecionada. A exclusão de 165 linhas foi apenas
simulada em memória; nenhuma regra de deduplicação foi aplicada às camadas.

## Deduplicação exata por snapshot — 05/12/2026

Foi adotada a hipótese de tratar repetições exatas como redundância na base
analítica. O impacto é 165 linhas excedentes (0,5064%), mas o percentual pequeno
não comprova identidade de contratos. Essa limitação permanece documentada.

O modelo [`credito_deduplicado.sql`](../dbt_project/models/silver/credito_deduplicado.sql)
mantém uma ocorrência por combinação dos 12 campos observados, incluindo o alvo,
dentro de `_source_file` + `_source_sha256`. NULLs equivalentes fazem parte do
padrão. Valores diferentes, inclusive NULL versus zero, não são agrupados.
O desempate mantém o menor `_source_row_number`, sem favorecer o alvo.

- `_quantidade_ocorrencias`: quantidade de registros representados no grupo.
- `_posicoes_origem`: todas as posições originais, em ordem, dentro do arquivo.

O fluxo de crédito passa a ser:

`Bronze → credito_tratado (tipagem) → credito_deduplicado → credito_imputado_analise`.

As views de origem permanecem com 32.581 registros. A base deduplicada e a
imputação descritiva têm 32.416 registros, sem duplicatas exatas no snapshot.
As medianas são recalculadas após a deduplicação: continuam 4 anos e 10,99%, agora
com 887 preenchimentos de emprego e 3.095 de juros. O BCB não foi deduplicado,
pois não apresentou repetição na coleta selecionada.

O ML deverá consumir os observados de `credito_deduplicado`, ajustando imputação
apenas no treino. A view imputada continua destinada ao consumo descritivo.
O executor inclui os quatro modelos. A Fase 8 do notebook de duplicatas valida
volume, representante determinístico, cobertura da linhagem e ausência de novas
colisões; a Fase 7 do notebook de nulos consulta a base deduplicada para conferir
a imputação. O diagnóstico inicial da fonte completa é preservado nas fases anteriores.
