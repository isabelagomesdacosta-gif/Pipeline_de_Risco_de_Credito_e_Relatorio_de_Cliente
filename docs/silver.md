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

## Investigação de outliers e domínio — 05/12/2026

O [notebook de outliers](../notebooks/diagnostico_outliers_silver.ipynb) examina
os observados da base deduplicada com describe, quartis, IQR, boxplots completos
e com zoom, Pearson/Spearman e sensibilidade aos alertas. O BCB é examinado
separadamente por série e competência, sem enriquecimento dos contratos.
O [registro da investigação](diagnostico_outliers_silver.md) documenta os números,
as interpretações e as alternativas de tratamento.

Foram identificados sete registros com alertas de domínio e 5.538 com qualquer
alerta estatístico de 1,5 IQR (17,0842%). Os critérios não são equivalentes e
nenhum corte ou correção foi aplicado. A regra final será definida após avaliar
plausibilidade, impacto nos segmentos, novas ausências e efeitos na deduplicação.

## Regra de domínio — idade máxima 122 — 05/12/2026

`credito_validado` retira cinco registros com idade maior que 122 da base de
consumo. `credito_rejeitado_qualidade` preserva esses registros com motivo,
atributos originais e posições de origem. O limite foi adotado com referência
ao recorde histórico de longevidade, conforme a seção 8 do
[diagnóstico de outliers](diagnostico_outliers_silver.md).

O fluxo atual é `credito_tratado → credito_deduplicado → credito_validado →
credito_imputado_analise`, com os rejeitados disponíveis para auditoria.
São 32.411 linhas elegíveis; as medianas continuam 4 anos e 10,99%, com 887 e
3.094 preenchimentos. A Bronze não é apagada. O executor inclui seis modelos.
O ML deverá usar os observados de `credito_validado` e ajustar imputação no treino.
O tratamento de tempo de emprego e dos outros atributos ainda será definido.

## Regra de domínio — emprego não superior à idade — 05/12/2026

Foram retirados do consumo os dois registros com emprego de 123 anos e idades
21/22. O motivo `tempo_emprego_maior_idade` é preservado em
`credito_rejeitado_qualidade`. Valores acima do limite estatístico de 14,5 anos
não são removidos automaticamente. Ausências não são tratadas como violação.

O consumo atual tem 32.409 registros; os rejeitados totalizam sete (cinco por
idade e dois por emprego). A imputação descritiva continua com 887 e 3.094
preenchimentos e medianas 4 anos e 10,99%. A seção 10 do diagnóstico de outliers
registra a decisão e a Fase 9 do notebook confere volumes, valores e motivos.

## Avaliação por atributo — renda e montante

Foi registrado que a renda de 6.000.000 saiu junto com a rejeição por idade 144,
sem regra adicional de tratamento para renda. Outros valores de renda são preservados.
A Fase 11 do notebook de outliers atualiza o diagnóstico isolado do montante na
base validada, com describe, quartis, boxplots e correlações. São 1.678 alertas
estatísticos acima de 23.125, sem ausência ou valor não positivo no montante.
A decisão sobre esse atributo permanece pendente. As seções 11 e 12 do
[registro de outliers](diagnostico_outliers_silver.md) preservam a análise e seus limites.

## Decisão do montante e avaliação dos juros

Foi definido preservar `valor_emprestimo`, inclusive acima do IQR, sem corte ou
transformação na Silver. A Fase 12 do notebook de outliers examina os juros na
base validada: 29.315 observados, 3.094 ausentes, mediana 10,99% e máximo 23,22%.
Há seis alertas acima do limite global 21,825%, cinco na classe G e um na F.
O diagnóstico inclui distribuições por classe e correlações; a decisão de
tratamento dos extremos de juros permanece pendente. Nenhuma regra nova foi
aplicada ao modelo. A seção 13 do registro documenta os resultados e as ressalvas.

## Decisão dos juros e avaliação da proporção

Foi definido preservar as taxas de juros observadas, incluindo os seis alertas
globais. A Fase 13 do notebook de outliers investiga a proporção empréstimo/renda:
649 valores acima do IQR e oito zeros compatíveis com arredondamento.
Na hipótese de montante dividido pela renda anual, 428 registros diferem além
da tolerância de 0,005. A fórmula da fonte não está garantida; nenhuma substituição
foi aplicada. A seção 14 do registro separa extremos estatísticos, coerência
aritmética e opções para uma eventual variável derivada auditável.

## Proporção calculada sem substituir a fonte

Foi decidido manter `emprestimo_renda_proporcao` e acrescentar
`emprestimo_renda_proporcao_calculada = valor_emprestimo / renda_anual`, em NUMERIC,
sem redução imposta a duas casas. A renda precisa ser positiva; entradas ausentes
ou denominador não positivo produzem NULL. A coluna está em `credito_validado`
e é propagada para `credito_imputado_analise`.

O indicador técnico `_proporcao_renda_divergente` compara as duas razões com
tolerância 0,005. Pode ser NULL quando a comparação não é verificável. No snapshot,
há 32.409 cálculos e 428 divergências, sem alteração dos originais ou do volume.
Os oito zeros da fonte permanecem identificáveis. A Fase 14 do notebook e a
seção 15 do registro de outliers documentam implementação e verificações.

## Avaliação do histórico de crédito

A Fase 15 do notebook de outliers examina `tempo_historico_credito_anos` na base
validada: mínimo 2, mediana 4, Q3 8 e máximo 30 anos. Não há ausência, negativo
ou histórico maior que idade. O IQR sinaliza 1.138 registros acima de 15,5 anos,
mas esse corte alcançaria 88,06% da faixa de 50 anos ou mais. A seção 16 do
[registro de outliers](diagnostico_outliers_silver.md) contextualiza os extremos
por idade e documenta correlações e alternativas. A regra desse atributo ainda
não foi definida; nenhum dado foi alterado por essa análise.

## Decisão do histórico e diagnóstico do alvo

Foi definido preservar o histórico de crédito, inclusive os 1.138 valores acima
do IQR, sem exclusão ou limitação na Silver. Os sete atributos numéricos foram
avaliados; os campos binários/categóricos exigem verificação de domínio e frequência.

O [notebook de domínios](../notebooks/diagnostico_dominios_silver.ipynb) e o
[registro do diagnóstico](diagnostico_dominios_silver.md) conferem o alvo: 25.321
códigos 0 e 7.088 códigos 1, sem ausência, código inesperado ou mudança em relação
à Bronze. A distribuição 78,13%/21,87% será considerada no ML. SMOTE/SMOTENC somente
no treino foi registrado como hipótese a comparar, sem balancear a Silver ou o teste.

## Avaliação da situação de moradia

O diagnóstico de domínios investiga `situacao_moradia`: RENT (16.374), MORTGAGE
(13.366), OWN (2.563) e OTHER (106), sem ausências, grafias divergentes ou mudança
em relação à Bronze. O notebook apresenta frequências, perfis e taxas observadas
com denominadores explícitos. OTHER é uma categoria válida da fonte, não um NULL.
A seção 3 do [registro de domínios](diagnostico_dominios_silver.md) registra a decisão
de preservar os quatro grupos e propõe um dicionário em português, ainda sem tradução aplicada.

## Avaliação da finalidade do empréstimo

Foram conferidas seis categorias em `finalidade_emprestimo`, sem ausências,
variantes de escrita ou diferenças da Bronze. As seções 6 e 7 do notebook de
domínios apresentam frequência, perfis, inadimplência por grupo e traduções
propostas. A seção 4 do registro documenta os resultados. A proposta é preservar
os seis grupos; a decisão e a aplicação das traduções ainda não foram definidas.

## Decisão da finalidade e avaliação da classificação

Foi definido preservar as seis finalidades, sem agrupamento ou exclusão.
A tradução dos valores permanece proposta. As seções 8 e 9 do notebook de
domínios conferem `classificacao_emprestimo`: sete códigos A–G, sem ausência
ou diferença da Bronze. F/G são pouco frequentes, mas não foram tratados como
erros. A seção 5 do registro documenta distribuições, juros e o cuidado com
disponibilidade temporal antes do ML. A preservação das sete letras foi definida.

## Avaliação do histórico de inadimplência

O último atributo original analisado é `historico_inadimplencia`: 26.680 N e
5.729 Y, sem ausência ou diferença da Bronze. O notebook mostra que o indicador
não é idêntico ao alvo; Y/0 e N/1 não são rejeitados como contradição.
A seção 6 do registro de domínios documenta a proposta de preservação e o cuidado
com atualização/disponibilidade antes do uso em ML. Foi definido preservar Y/N;
nenhuma tradução, exclusão ou correção foi aplicada nessa análise.

## Fechamento dos atributos de crédito e código da série BCB

A distribuição do indicador histórico foi registrada: 82,32% N e 17,68% Y,
sem balanceamento da Silver. Ela não é a distribuição do alvo; eventual
SMOTE/SMOTENC será avaliado para o alvo, somente no treino.

Com os 12 campos originais inspecionados, a análise passa à base macroeconômica.
O diagnóstico de `codigo_serie` encontrou 433, 4390 e 21082, cada um com 72
observações na coleta selecionada, sem ausência ou diferença semântica da Bronze.
A seção 7 do registro documenta a conferência. Datas e medidas serão avaliadas
separadamente; essa verificação não conclui testes automatizados ou enriquecimento.

## Avaliação de data_referencia no BCB

As seções 14 e 15 do notebook de domínios conferem conversão, cobertura e
alinhamento mensal. No intervalo solicitado de janeiro/2020 a dezembro/2025,
as três séries têm 72 competências cada, sem nulos, lacunas, duplicatas por
série/data ou série/mês, diferenças da Bronze ou referências fora da janela.

Todas as referências estão no primeiro dia do mês, sem comprovar publicação
naquela data. Coleta e ingestão são carimbos diferentes e não substituem a data
histórica de divulgação. A seção 8 do registro documenta as verificações e o
mapa de cobertura. Nenhuma data foi alterada, imputada ou criada no banco;
`ano_mes` e o enriquecimento temporal não foram implementados por essa análise.

## Avaliação dos valores macroeconômicos

As seções 18 e 19 do notebook de domínios analisam `valor_indicador_percentual`
separadamente para 433, 4390 e 21082. Não há ausência, erro de conversão, não
finito ou diferença da Bronze. O IQR identifica dois meses do IPCA: março/2022
(1,62%) e julho/2022 (−0,68%); Selic e inadimplência total não têm alertas nesse
critério. Valores negativos do IPCA não são tratados como ausência ou erro por sinal.

A seção 10 do registro documenta describe, quartis, boxplots, trajetórias e
mudanças em pontos percentuais. A decisão é preservar as 216 observações,
inclusive os dois alertas do IPCA, sem suavização, imputação ou exclusão.
A eventual checagem de publicação/revisões permanece separada da qualidade de
conversão e é necessária para avaliar disponibilidade histórica.

## Conferência final de rastreabilidade dos campos analisados

As seções 20 e 21 do notebook de domínios conferem as colunas técnicas das duas
tabelas Bronze e seis representações Silver para as fontes selecionadas.
Os quatro arquivos correspondem aos checksums cadastrados, com contagens e
posições de origem reconciliadas. Não foram encontrados nulos na auditoria,
colisões nas chaves técnicas ou divergências de timestamp com o controle.

A linhagem dos 32.416 representantes cobre as 32.581 ocorrências de crédito;
32.409 elegíveis mais sete rejeitados recompõem os representantes. A imputação
preserva os metadados dos elegíveis, e as 216 observações BCB mantêm a origem.
A seção 11 do diagnóstico de domínios detalha os resultados e seus limites.

A revisão dos campos não conclui a etapa 3: continuam pendentes a padronização
dos valores categóricos, os testes automatizados, o EDA 2 e a definição do
enriquecimento macroeconômico sem datas contratuais na base de crédito.

## Decisão sobre o enriquecimento macroeconômico

O `LEFT JOIN` histórico entre contratos e indicadores BCB não será realizado na implementação atual. Escolhemos o **Credit Risk Dataset**, cujo CSV contém 12 campos de negócio, sem data de contratação ou competência. Não existe uma chave temporal verificável para associar cada registro à Selic, ao IPCA e à inadimplência do mês correspondente.

Essa é uma adaptação documentada do escopo, e não uma junção concluída nem um impedimento geral para usar `JOIN` com essa base. As tabelas de crédito e os indicadores BCB permanecem separados; os indicadores serão usados como contexto do relatório, com período explicitado.


O contexto da alternativa Home Credit e os limites temporais estão documentados em [enriquecimento_macro_silver.md](enriquecimento_macro_silver.md).

## Testes automatizados de chaves

O `schema.yml` da Silver declara `not_null` nos componentes das chaves técnicas
e unicidade composta para os seis modelos. Há também conferência de código e
referência da série BCB por arquivo/versão. Não há identificador de cliente no
CSV; esses testes verificam ocorrências de origem e não criam chaves físicas
nas views.

A execução é `python -m src.transformation.construir_silver --test`.
O [guia de testes de chaves](testes_chaves_silver.md) descreve as 27 verificações,
seu alcance e as limitações. Testes de categorias e faixas numéricas continuam
pendentes.

## Testes automatizados de categorias

O `schema.yml` também declara 26 testes `accepted_values`: cinco campos nos
cinco modelos de crédito e o código de série em `macro_mensal`. Os domínios
preservam as categorias atuais, incluindo categorias raras, sem tradução ou
alteração dos dados. Valores fora das listas geram falha para investigação.

Execute `python -m src.transformation.construir_silver --test-categorias`.
O [guia dos testes de categorias](testes_categorias_silver.md) detalha os valores,
a cobertura e a distinção entre categoria válida e preenchimento obrigatório.
As validações de faixas numéricas são descritas na seção seguinte.

## Testes automatizados de domínio numérico

Foram acrescentados 22 testes com a tag `faixas_silver`: dez em cada uma das
views `credito_validado` e `credito_imputado_analise` e dois em `macro_mensal`.
Verificam positividade de renda e montante, limites de idade, durações coerentes
com a idade, finitude dos valores e domínio percentual da inadimplência BCB.
Os limites não usam IQR para rejeitar extremos; o IPCA negativo é preservado.

Execute `python -m src.transformation.construir_silver --test-faixas`.
Os 22 testes passaram em 05/12/2026, sem avisos ou falhas. A cobertura, as
ausências permitidas e as regras por campo estão no
[guia de faixas numéricas](testes_faixas_silver.md).

O projeto contém 75 testes declarados: 27 de chaves, 26 de categorias e 22 de
domínio numérico. Cada grupo foi executado separadamente com aprovação.
Essas verificações não concluem o EDA 2 ou as demais entregas da etapa 3.

## EDA 2 — Inadimplência geral e por segmentos

O notebook [02_eda_silver_negocio.ipynb](../notebooks/02_eda_silver_negocio.ipynb)
realiza a análise de negócio com uma versão explícita de `credito_imputado_analise`,
em transação consistente e somente leitura. Na execução de 06/12/2026,
o recorte tem 32.409 registros elegíveis, com 7.088 inadimplentes: 21,87%.

As tabelas e os gráficos mostram taxas e volumes por faixa etária, faixa de
renda anual e finalidade. Cada segmentação reconcilia com os totais gerais.
Os cortes de renda são descritivos, na moeda não documentada da fonte, sem
equivalência com classes econômicas brasileiras. As traduções de finalidade
são rótulos de apresentação e não alteram os valores no banco.

A faixa de renda até 25.000 apresenta 52,37% de inadimplência (1.283 de 2.450);
consolidação de dívidas, 28,68% (1.488 de 5.189). A faixa de 60 anos ou mais
apresenta 30% (24 de 80), com alerta explícito para a base reduzida.
As associações são descritivas, sem inferência causal ou política de aprovação.

Esse primeiro tópico não inclui ainda distribuições numéricas, correlação,
proposta de features ou a checagem completa de vazamento de dados. O notebook
documenta essas pendências e não associa indicadores BCB a datas fictícias.

### Hipóteses de negócio para aprofundamento

A Fase 7 do notebook registra as observações da autora como hipóteses
exploratórias, separando resultados, possíveis explicações e investigações
propostas. As comparações por segmento não controlam simultaneamente os demais
atributos e não comprovam causalidade.

- **Menor renda:** a taxa elevada pode estar associada a menor margem financeira.
  A fonte não informa despesas e outras obrigações para confirmar essa explicação.
  Propõe-se cruzar renda com finalidade e proporção empréstimo/renda. Essa razão
  relaciona o montante à renda anual; não mede parcela mensal ou renda disponível.
- **Consolidação de dívidas:** a taxa é compatível com a hipótese de endividamento
  prévio e pressão financeira, mas a finalidade também pode refletir reorganização
  do orçamento ou busca por juros menores. Propõe-se comparar renda e proporção
  empréstimo/renda entre finalidades, sem presumir dificuldade de cada solicitante.
- **60 anos ou mais:** propõe-se investigar a composição por renda e comprometimento,
  exibindo os volumes dos cruzamentos. Ainda não foi demonstrada menor renda nesse
  grupo. Com apenas 80 registros, não se generaliza o resultado; a ausência de dados
  sobre saúde, aposentadoria e capacidade de trabalho impede atribuir a taxa a esses
  fatores.

Os cruzamentos são aprofundados nas Fases 14 e 15 do notebook. As hipóteses não
alteram os dados nem definem políticas de aprovação ou exclusão por idade/renda.

### EDA 2 — Distribuições numéricas e correlação com o alvo

As Fases 8 a 11 do notebook acrescentam estatísticas descritivas, histogramas,
boxplots por classe e matrizes de Pearson e Spearman para oito atributos
numéricos, incluindo a proporção calculada já existente. O alvo participa das
correlações, sem ser candidato a preditor ou variável contínua para limpeza.

Todos os passos do EDA 2 foram recalculados com a base tratada, incluindo as
taxas por segmentos. Os 887 nulos de emprego e os 3.094 de juros são preenchidos
pelas medianas de quatro anos e 10,99%, respectivamente. Não há nulos nos
atributos de negócio analisados; as colunas auxiliares de valores observados
preservam as ausências para auditoria. Os extremos não recebem novos cortes.
As matrizes exibem uma tabela de contagens, com 32.409 registros por coeficiente.
A renda usa eixos logarítmicos nos gráficos para legibilidade; essa escolha
não transforma os valores no banco ou nas correlações.

A Fase 12 compara as correlações de emprego e juros antes e depois da imputação,
distinguindo os denominadores. Essa comparação é complementar: as distribuições,
os mapas de correlação e as taxas da análise principal usam a base preenchida.
A alteração dos coeficientes após imputação não demonstra melhoria preditiva.

Na base preenchida, Pearson entre juros e alvo é aproximadamente 0,320
(antes, 0,336); Spearman é 0,299 (antes, 0,321). As correlações das proporções
permanecem em 0,386 e 0,380 por Pearson, pois esses campos não foram imputados.

A conferência entre as duas views verifica as mesmas chaves e os campos não
imputados. Como idade, renda, finalidade e alvo não mudam, as segmentações
mantêm as taxas anteriores e os 7.088 inadimplentes em 32.409 registros (21,87%).

As matrizes também mostram associações entre os próprios atributos, úteis para
investigar redundância. A precisão visual dos coeficientes não comprova identidade
entre as proporções original e calculada. Associação não demonstra causalidade,
disponibilidade temporal ou utilidade multivariada; nenhuma feature foi excluída
por correlação baixa ou selecionada automaticamente por correlação alta.

As observações de negócio anteriores foram preservadas. Proposta de features
e auditoria explícita de vazamento permanecem como próximos tópicos do EDA 2.

A imputação global é usada somente nesta análise descritiva. O futuro modelo
de ML deverá ajustar o preenchimento no treino, a partir dos valores observados,
sem reutilizar as medianas globais desta view na avaliação preditiva.

### EDA 2 — Feature engineering e hipóteses de negócio

As Fases 13 a 16 propõem features a partir da base tratada, com fórmulas sem
o alvo: proporção calculada já existente, percentual para apresentação, logs
de renda e montante, flag de consolidação, interação proporção × consolidação
e faixas descritivas. O dicionário distingue candidatas para avaliação de ML
e dimensões de apresentação, sem inclusão automática de variáveis redundantes.

Os quatro cruzamentos são renda × proporção, finalidade × renda, finalidade ×
proporção e idade × renda. Cada um reconcilia os 32.409 registros e 7.088
inadimplentes; células pequenas são sinalizadas e vazias não recebem taxa zero.

Consolidação mantém taxa superior às demais finalidades em todas as faixas de
renda analisadas, mas o resultado é descritivo, sem controle completo ou
comprovação de dificuldade financeira. A renda mediana do grupo 60+ (58.998)
é superior à do grupo até 29 anos (54.208); não se confirmou que o primeiro
seja o de menor renda. Os 80 registros continuam exigindo cautela.

O [registro de feature engineering](feature_engineering_silver.md) detalha as
fórmulas, os resultados e as limitações. A proporção montante/renda anual não
é comprometimento mensal com parcelas. As propostas foram calculadas em memória,
sem modificar o banco ou comprovar ganho preditivo. A auditoria explícita de
disponibilidade e vazamento é descrita a seguir.

### EDA 2 — Checagem explícita de Data Leakage

As Fases 17 a 20 inventariam 35 campos e demonstram, em memória, um conjunto
conservador de 12 candidatos para o cenário anterior à decisão/precificação.
O alvo fica separado. Juros e classificação do empréstimo são bloqueados
preventivamente nos preditores por disponibilidade não comprovada. O histórico
de inadimplência é mantido como candidato condicional, sob a premissa aceita
de eventos anteriores conhecidos na solicitação. A fonte não comprova sua
cronologia individual. Não se afirma que os campos bloqueados sejam
necessariamente posteriores à inadimplência, nem se removem os campos da Silver.

As verificações confirmam que as fórmulas não consultam diretamente o alvo e
que os candidatos não contêm metadados ou parâmetros globais de imputação.
O quadro futuro de ML parte dos valores observados; as análises descritivas
continuam na base preenchida. A ausência de datas individuais e de horizonte
do alvo impede certificar disponibilidade temporal dos demais candidatos.

Após restringir X e incluir o histórico anterior, há 28 grupos de preditores
repetidos (56 registros), dos quais um tem alvos diferentes. Os dados e rótulos
permanecem intactos.
O desenho da divisão de avaliação deve considerar esses grupos e a ausência
de identificador real de cliente. A EDA já examinou os rótulos da amostra inteira;
essa limitação deve acompanhar a futura avaliação do protótipo.

As verificações executáveis passaram. O [registro da auditoria](auditoria_data_leakage_silver.md)
detalha o cenário, as decisões por campo, os resultados e as referências.
A checagem de vazamento do EDA 2 foi realizada com limitações explícitas;
não equivale a certificar ausência total de vazamento ou implantar o modelo.
