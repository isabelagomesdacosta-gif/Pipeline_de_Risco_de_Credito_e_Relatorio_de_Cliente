# Pipeline_de_Risco_de_Credito_e_Relatorio_de_Cliente
Construção de um fluxo de Analytics Engineering, desde a ingestão de dados brutos até a geração de um score de inadimplência e um relatório individual por cliente.

## Escopo e arquitetura

Projeto prático de nível intermediário, com carga horária máxima de 30 horas. O objetivo é apoiar a análise da carteira e a avaliação individual de risco por meio de uma base confiável, documentada e testada, um modelo simples e interpretável de inadimplência e um relatório de cliente.

Fluxo: CSV de risco de crédito do Kaggle → Bronze (dados brutos e metadados) → Silver (limpeza, tipagem e testes) → Gold (base de consumo e ABT) → modelo preditivo → `gold.score_clientes` → relatório individual. Os indicadores oficiais do Banco Central do Brasil (BCB) seguem em tabelas separadas para contexto, sem junção temporal com contratos, conforme a decisão abaixo.

## Etapa 5 — experimentos de previsão

A implementação em `src/ml/` compara regressão logística e árvore de decisão,
com a distribuição original, undersampling e SMOTENC, usando busca por holdout
ou validação cruzada de cinco folds: 12 combinações. O balanceamento e o
pré-processamento são ajustados somente no treino; calibração, validação e teste
preservam a proporção natural do alvo. Padrões de entrada iguais ficam na mesma
partição para evitar vazamento.

```powershell
.venv311\Scripts\python.exe -m src.ml.train_predict --preparar
.venv311\Scripts\python.exe -m src.ml.train_predict --salvar-banco
```

O vencedor é escolhido na validação por average precision e recebe um limiar
didático por F1. O teste é reservado à avaliação final. A gravação preserva a
chave técnica e identifica a partição de cada previsão; resultados sobre treino
não equivalem a desempenho fora da amostra. As faixas de risco 0,20/0,50
permanecem distintas do limiar binário escolhido.

Consulte o [desenho dos experimentos e suas limitações](docs/ml.md) e o
[registro dos resultados](docs/resultados_modelos.md), com o
[notebook de revisão](notebooks/03_modelo_risco.ipynb). Artefatos, modelos
serializados e previsões por registro ficam fora do versionamento em
`artifacts/ml/`. Os resultados são de estudo, sem validação para decisões reais
de concessão de crédito.

## Decisão sobre as fontes de dados — opção 4.1

**Decisão registrada em 28/11/2026:** adotar a combinação principal de crédito pessoal (pessoa física), conforme a opção 4.1 do enunciado.

- **Base principal:** [Credit Risk Dataset, de laotse, no Kaggle](https://www.kaggle.com/datasets/laotse/credit-risk-dataset), com ingestão em lote (batch). A coluna `loan_status` é o alvo indicado pelo enunciado; sua codificação e significado serão conferidos na documentação e nos dados.
- **Fonte complementar:** API pública do Sistema Gerenciador de Séries Temporais (SGS) do Banco Central do Brasil (BCB). Séries propostas no enunciado: `4390` (Selic), `433` (IPCA) e `21082` (indicador de inadimplência). Antes da ingestão, validar no catálogo oficial a descrição, a população de referência, a unidade, a periodicidade e a disponibilidade de cada série.
- **Justificativa:** a combinação atende ao limite de 30 horas e ao objetivo de gerar uma previsão individual de risco, com menor esforço de entendimento de negócio. A alternativa 4.2 exige conhecimentos contábeis de fundos que não fazem parte da bagagem de domínio informada pela autora.
- **Limite de escopo:** a alternativa 4.2 (CVM/FIDCs e BCB SCR.data) e a base alternativa Home Credit ficam fora da implementação atual.

### Condições para o enriquecimento macroeconômico

A proposta inicial era associar a cada registro de crédito os indicadores
macroeconômicos de sua **competência**, isto é, seu mês de referência. Por exemplo,
um empréstimo contratado em março de 2022 receberia a Selic, o IPCA e o indicador
de inadimplência correspondentes àquele mês. O `LEFT JOIN` (junção à esquerda)
preservaria os registros de crédito, acrescentando os indicadores quando houvesse
correspondência temporal.

**Resultado da verificação:** o **Credit Risk Dataset**, escolhido para este
projeto, não contém data de contratação ou competência dos registros. As datas
das séries BCB identificam o período dos indicadores; a data de download ou
ingestão identifica uma operação técnica. Nenhuma delas permite descobrir quando
cada empréstimo foi contratado. Essa limitação já foi identificada na exploração
e não representa uma verificação ainda pendente.

**Decisão adotada:** o enriquecimento histórico por `LEFT JOIN` com o BCB não
será realizado na implementação atual. O uso das fontes fica organizado assim:

- **Risco individual:** os atributos da base de crédito serão usados na análise
  e na construção do modelo, respeitando as decisões sobre disponibilidade e
  prevenção de vazamento de dados.
- **Contexto econômico:** Selic, IPCA e inadimplência da carteira total do BCB
  serão apresentados separadamente no relatório, com o período de referência
  explícito. Não serão usados como características históricas dos contratos
  nem como preditores do modelo atual.

Não serão atribuídos aos contratos o mês do download, da ingestão ou um mês
arbitrário como se fossem datas reais. Se essa integração for retomada, será
necessária uma fonte com datas e vínculo confiável com os registros. Para uso
preditivo, também será preciso verificar quando os indicadores foram publicados
e quais versões estavam disponíveis na decisão: competência mensal não comprova
disponibilidade naquele instante.

A alternativa **Home Credit Default Risk** (`application_train.csv` + `bureau.csv`)
foi sugerida para praticar uma junção com histórico externo de crédito, mas não
foi adotada. Essa associação entre arquivos tem finalidade diferente da junção
temporal com o BCB e não resolve automaticamente a falta de datas da base escolhida.

Por fim, **inadimplência nacional e risco individual são medidas distintas**.
A série BCB `21082` descreve a inadimplência da carteira total, incluindo recursos
livres e direcionados; não equivale à probabilidade de inadimplência prevista
para um cliente. Sua interpretação exige considerar conceitos, períodos,
populações e unidades. Não foi comprovado que o dataset do Kaggle represente
uma carteira brasileira, portanto a apresentação conjunta no relatório não
implica comparação direta ou equivalência entre essas populações.

Veja a [decisão detalhada](docs/enriquecimento_macro_silver.md).

## Stack tecnológica escolhida

Escolhas registradas a partir das marcações em verde fornecidas por Isabela em 28/11/2026.

| Camada | Escolha | Uso no projeto |
| --- | --- | --- |
| Ingestão e análise exploratória de dados (EDA) | Python com pandas, requests, seaborn e Matplotlib | Leitura dos dados, consulta às APIs e exploração da qualidade e dos padrões da carteira |
| Banco de dados | PostgreSQL via Docker | Armazenamento das camadas Bronze, Silver e Gold |
| Transformação e testes | dbt Core com o adaptador `dbt-postgres` | Transformações em SQL, testes de dados e documentação dos modelos |
| Modelagem preditiva | scikit-learn | Regressão logística e/ou árvore de decisão; a escolha final será fundamentada na avaliação e na interpretabilidade |
| Relatório de cliente | HTML/PDF | Relatório individual com dados e resultados do modelo |
| Versionamento | Git e GitHub com Conventional Commits | Histórico de alterações com mensagens padronizadas, como `docs: explica a ABT` |

Docker executa o banco em um contêiner. O dbt organiza e executa as transformações dentro do PostgreSQL; o adaptador `dbt-postgres` conecta as duas ferramentas. Conventional Commits é uma convenção para escrever mensagens de commit indicando o tipo e o propósito da alteração.

## Download da base de crédito

Na branch `feat/01-ingestao-dados`, o script `src/ingestion/download_kaggle.py` baixa `laotse/credit-risk-dataset` com KaggleHub e copia os arquivos originais para `data/raw/`. A pasta de destino é calculada a partir do script, independentemente da pasta de execução. Arquivos locais com conteúdo diferente são preservados e interrompem a cópia para evitar sobrescrita silenciosa.

No PowerShell, a partir da raiz do projeto:

```powershell
py -3.11 -m venv .venv311
.\.venv311\Scripts\python.exe -m pip install -r requirements.txt
.\.venv311\Scripts\python.exe src/ingestion/download_kaggle.py
```

Crie o ambiente virtual apenas se ainda não existir. O script consulta a versão mais recente disponível no Kaggle e imprime o tamanho e o checksum SHA-256 de cada arquivo, que identifica seu conteúdo para conferência. O download original também pode permanecer no cache do KaggleHub. Os arquivos brutos e o ambiente virtual estão no `.gitignore`; não devem ser incluídos nos commits.

Download conferido em 28/11/2026: versão 1 do dataset, arquivo `credit_risk_dataset.csv`, 32.581 registros, 12 colunas e 1.804.682 bytes. A cópia local foi comparada com o original no cache e é idêntica. SHA-256: `ce3c6d2167717bf1627d1c0c81cbccd28323cd4aa7b96d542599366d5ff6aac8`. Nenhuma limpeza ou transformação foi aplicada. Uma execução futura pode obter uma versão mais recente; estes números identificam somente o download conferido nesta data.

## Coleta das séries do BCB/SGS

O script `src/ingestion/fetch_bcb_api.py` consulta as séries `4390` (Selic acumulada no mês), `433` (variação mensal do IPCA) e `21082` (inadimplência da carteira total). O intervalo deve ser informado explicitamente; ele não representa uma safra de contratos do Kaggle.

**Correção do enunciado:** conforme o [catálogo oficial do BCB](https://dadosabertos.bcb.gov.br/dataset/21082-inadimplencia-da-carteira-de-credito---total), a série `21082` inclui crédito livre e direcionado. Mantivemos o código solicitado, com o nome correto; ele não deve ser apresentado como indicador exclusivo de recursos livres.

```powershell
.\.venv311\Scripts\python.exe src/ingestion/fetch_bcb_api.py --data-inicial 2020-01-01 --data-final 2025-12-31
```

Cada execução salva uma pasta própria em `data/raw/bcb/<instante-da-coleta-UTC>/`, contendo `sgs_4390.json`, `sgs_433.json`, `sgs_21082.json` e `manifesto.json`. Os JSONs preservam o conteúdo retornado pela API, sem converter valores ou datas. O manifesto registra códigos, descrições, intervalo, URLs consultadas, quantidades e checksums SHA-256. A data da observação é a competência do indicador; o instante da coleta não informa quando ele foi originalmente publicado.

A coleta usa timeout, até três novas tentativas para falhas transitórias e validação de resposta, datas, valores e duplicatas. As três séries são consultadas e validadas antes de iniciar a gravação; falhas são informadas com código de saída diferente de zero. Não há limpeza de dados, carga no banco ou cruzamento com contratos nesta etapa. Os resultados ficam fora do Git pela regra de `data/raw/` no `.gitignore`.

## Inicialização local do PostgreSQL

Os scripts em `src/database/` seguem o estilo dos exemplos de [teste de conexão](https://github.com/clebsonsouza-ctrl/analise_dados_python_t7/blob/main/conexao_postgresql/01_teste_conexao.py) e [criação de banco](https://github.com/clebsonsouza-ctrl/analise_dados_python_t7/blob/main/conexao_postgresql/02_criar_banco.py) do repositório do Clebson: configuração separada, conexão com `psycopg2`, cursor e comandos SQL. A senha fica no `.env` local, fora do versionamento.

| Arquivo | Responsabilidade |
| --- | --- |
| `src/database/config.py` | Ler a configuração compartilhada do `.env` ou das variáveis de ambiente |
| `src/database/testar_conexao.py` | Conferir conexão, usuário e versão no banco administrativo |
| `src/database/inicializar_banco.py` | Criar o banco `financeiro`, remover `public` somente se vazio e criar e verificar os quatro schemas |
| `.env.example` | Documentar os parâmetros de conexão sem uma senha real |

O ambiente local utiliza o PostgreSQL 18 nativo do Windows em `127.0.0.1:5432`, já instalado. O Docker não estava disponível nesta execução; a opção arquitetural de PostgreSQL via Docker permanece prevista. A conexão é configurável, permitindo reutilizar os scripts no contêiner futuramente. Não foi criado arquivo DuckDB.

Para reproduzir, instale as dependências de `requirements.txt`. Se ainda não existir `.env`, copie `.env.example` para `.env` e preencha a senha local. A conta precisa de permissão para criar o banco; se ele já existir, precisa de permissão para criar schemas nele. A configuração de desenvolvimento usa a conta local informada, não uma conta de produção.

Execute a partir da raiz:

```powershell
.\.venv311\Scripts\python.exe -m src.database.testar_conexao
.\.venv311\Scripts\python.exe -m src.database.inicializar_banco
```

O script consulta `pg_database` antes de criar o banco, executa `DROP SCHEMA IF EXISTS public RESTRICT` e usa `CREATE SCHEMA IF NOT EXISTS` para os quatro schemas do projeto. `RESTRICT` impede a remoção de `public` quando houver objetos ou dependências; nesse caso, o script interrompe a inicialização com uma mensagem explicativa, sem usar `CASCADE`. A remoção do schema vazio e a criação dos quatro schemas ocorrem na mesma transação, desfeita em caso de falha. Reexecutar preserva os dados existentes nas camadas e aceita que `public` já esteja ausente.

A criação do banco ocorre separadamente, com `autocommit`, pois PostgreSQL não permite `CREATE DATABASE` em uma transação. Se a etapa dos schemas falhar, o banco pode permanecer criado; a reexecução retoma a inicialização sem recriá-lo. Os bancos administrativos e templates não podem ser usados como destino da inicialização.

Inicialização local conferida em 28/11/2026: banco `financeiro` e schemas `bronze`, `silver`, `gold` e `ml_outputs`. Esta tarefa não cria tabelas nem carrega os arquivos de `data/raw/`.

**Atualização manual de Isabela em 28/11/2026:** o schema `public` foi removido do banco `financeiro`. A ausência de `public` e a presença dos quatro schemas do projeto foram confirmadas por consulta ao catálogo do PostgreSQL. As tabelas do pipeline deverão usar nomes qualificados, como `bronze.contratos`, em vez de depender do schema padrão.

A remoção manual acima registra o histórico do ambiente. A inicialização agora reproduz automaticamente a ausência de `public` em bancos novos quando ele estiver vazio, inclusive quando for herdado do template padrão do PostgreSQL. Não é necessário removê-lo manualmente nesse caso. As tabelas e demais objetos das camadas existentes são preservados.

Os testes de integração em `tests/test_inicializar_banco.py` verificam esse comportamento em bancos temporários próprios, incluindo preservação de uma tabela em `public` e reexecução sem perda de dados. Para executá-los localmente com a conta configurada no `.env`:

```powershell
$env:RUN_POSTGRES_TESTS = '1'
.\.venv311\Scripts\python.exe -m unittest discover -s tests -p test_inicializar_banco.py -v
Remove-Item Env:RUN_POSTGRES_TESTS
```

Esses testes criam e removem apenas bancos temporários com o prefixo `test_risco_public_`; não usam `financeiro` como banco de teste.

## Etapa 2 — Carga da camada Bronze

Na branch `feat/02-camada-bronze-eda`, o script `src/ingestion/load_bronze.py` carrega os arquivos locais em `bronze.raw_credito` e `bronze.raw_macro_bcb`, preservando os campos da fonte como texto. As duas tabelas recebem `_ingested_at`, `_source_file`, `_source_sha256` e `_source_row_number`. A tabela técnica `bronze.ingestion_files` registra as versões já carregadas para permitir reexecução sem duplicar a mesma carga.

```powershell
.\.venv311\Scripts\python.exe -m src.ingestion.load_bronze
```

Carga local conferida em 29/11/2026: **32.581 registros de crédito** e **216 observações macroeconômicas** (72 por série). A reexecução não inseriu novas linhas. Nenhuma limpeza, tipagem de negócio ou deduplicação foi aplicada; o notebook de qualidade e o Plano de Higienização ainda serão desenvolvidos.

Consulte [docs/bronze.md](docs/bronze.md) para os tipos, as colunas de auditoria, a seleção de coletas, o controle de versões e as verificações realizadas.

### Notebook EDA 1 — Qualidade

O notebook [`notebooks/01_eda_bronze_qualidade.ipynb`](notebooks/01_eda_bronze_qualidade.ipynb) analisa a Bronze em uma transação PostgreSQL somente leitura. Segue fases de ambiente, volume/tipos, ausências, duplicatas/chaves, anomalias e síntese, com tabelas, gráficos e interpretações. Seleciona uma única versão de crédito e uma única coleta BCB para não misturar snapshots. Nenhuma limpeza é aplicada às tabelas.

Instale as dependências de `requirements.txt` e selecione o ambiente `.venv311` no VS Code. Para registrar o kernel local nomeado utilizado pelo notebook:

```powershell
.\.venv311\Scripts\python.exe -m ipykernel install --prefix .venv311 --name risco-credito --display-name "Python 3.11 (.venv311 - Risco de Crédito)"
```

Na execução local de 29/11/2026, o diagnóstico identificou **895 campos vazios em `person_emp_length` (2,75%)**, **3.116 em `loan_int_rate` (9,56%)**, **165 linhas excedentes idênticas no crédito**, **5 idades acima de 100 anos** e **2 tempos de emprego maiores que a idade**. Os campos vazios são distinguíveis de nulos SQL; as duplicatas não foram excluídas. Não foram encontradas colisões nas chaves técnicas avaliadas, mas a ausência de identificador de cliente/contrato limita a validação de unicidade de negócio.

Esses resultados pertencem ao recorte documentado no notebook. Os encaminhamentos para a Silver são propostas de revisão: não há imputação, deduplicação nem alteração dos dados nesta entrega.

## Etapa 3 — Silver: padronização e tipagem

Os modelos dbt `silver.credito_tratado` e `silver.macro_mensal` começam com
nomes de colunas em português e `snake_case`, incluindo unidades ou escalas
documentadas quando aplicável. As views convertem os campos para inteiros,
decimais e datas, preservando a Bronze e as colunas técnicas de auditoria.
Vazios nos campos convertidos viram `NULL`, sem imputação. Esta entrega ainda
não corrige anomalias de domínio, traduz categorias ou enriquece os contratos.
A view `credito_deduplicado` mantém uma ocorrência por padrão exato dos 12 campos
observados e por arquivo/checksum, com rastreabilidade de todas as posições originais.

```powershell
.\.venv311\Scripts\python.exe -m pip install -r requirements.txt
.\.venv311\Scripts\python.exe -m src.transformation.construir_silver
```

Veja o [dicionário de colunas e unidades da Silver](docs/silver.md) para revisar
as correspondências, as limitações dos metadados e a execução local.

Para análise descritiva, a view complementar `silver.credito_imputado_analise`
preenche emprego e juros pela mediana após a deduplicação, com valores originais,
flags e parâmetros visíveis. A origem `credito_validado` continua sem imputação para permitir ajustar
o preenchimento apenas no treino do futuro modelo. A investigação e a comparação
de duplicatas estão em [diagnostico_nulos_silver.md](docs/diagnostico_nulos_silver.md).

A validação retira do consumo idades acima de 122 anos e tempos de emprego
maiores que a idade, preservando sete rejeitados em `credito_rejeitado_qualidade`,
com motivo e linhagem. A base `credito_validado` tem 32.409 registros. As decisões estão no
[diagnóstico de outliers](docs/diagnostico_outliers_silver.md).

A proporção original é preservada. `credito_validado` acrescenta
`emprestimo_renda_proporcao_calculada` (montante dividido pela renda anual positiva)
e um indicador técnico de divergência com a fonte, também propagados à view imputada.

## Etapa 4 — Gold: premissas iniciais de negócio

Premissas acordadas em 11/12/2026 para as views de consumo analítico e a futura
ABT — Analytical Base Table (Tabela de Base Analítica). Esta seção define regras
para a implementação; não significa que as views Gold ou o modelo já existam.

### Taxa de inadimplência observada

```text
taxa_inadimplencia_pct =
    (registros com status_inadimplencia = 1 / registros com alvo válido) × 100
```

O alvo válido tem código `0` ou `1`. A métrica descreve a frequência de
inadimplência no recorte analisado, calculada a partir do desfecho observado,
e não de probabilidades previstas. Não há informação suficiente para distinguir
contratos ativos/encerrados ou interpretar o indicador como taxa mensal.
Denominador zero resulta em `NULL`, sem assumir taxa zero.

Para este estudo, adotamos a premissa de que cada linha elegível da base tratada
representa uma pessoa/cliente distinta dentro da versão selecionada. Assim,
as contagens de registros também são interpretadas como contagens de clientes
sob essa hipótese. A fonte não tem ID real nem informações complementares para
comprovar a unicidade por pessoa; a chave permanece técnica e versões diferentes
não devem ser somadas para contar clientes únicos.

### Proporção entre empréstimo e renda anual

```text
emprestimo_renda_proporcao_calculada = valor_emprestimo / renda_anual
```

Reutilizar a coluna calculada da Silver. Por exemplo, um montante de 10.000
e renda anual de 50.000 resultam em razão `0,20`, equivalente a `20%` na
apresentação. A moeda da fonte não está documentada.

O indicador é uma relação entre montante e renda anual, frequentemente chamada
de Loan-to-Income Ratio. Não mede comprometimento mensal com parcelas ou renda
disponível: faltam prazo, prestação, despesas e demais dívidas. A versão percentual
é apenas outra escala da mesma informação, sem duplicação automática no ML.
Renda ausente, zero ou negativa impede o cálculo e deve produzir `NULL` com
tratamento de qualidade explícito, sem divisão inválida ou substituição por zero.

### Faixas de risco e recomendações sugeridas

Adotar inicialmente os intervalos abaixo como **política didática parametrizável**,
com `p` representando a probabilidade estimada pelo modelo para a classe
inadimplente (`1`), na escala de `0` a `1`.

| Condição | Faixa de risco | Recomendação sugerida |
| --- | --- | --- |
| `0 ≤ p < 0,20` | Baixo | Aprovar |
| `0,20 ≤ p < 0,50` | Médio | Revisão manual / avaliar ajuste de taxa |
| `0,50 ≤ p ≤ 1` | Alto | Negar crédito |

Os intervalos não se sobrepõem: `p = 0,20` pertence ao médio risco e `p = 0,50`
ao alto risco. As recomendações representam o cenário didático do projeto,
sem executar aprovação, alteração de juros ou recusa real.

Esses cortes não são padrões universais ou limites já validados. Após o treino,
será necessário avaliar desempenho, qualidade das probabilidades e custos dos
erros antes de confirmar ou ajustar a política, sem otimização no teste final.
Veja a [referência sobre limiares de decisão](https://scikit-learn.org/stable/modules/classification_threshold.html).

### Registros sem score e separação entre etapas

Na etapa 4, as views podem calcular as métricas observadas e preparar as entradas
do modelo. As faixas de risco e recomendações dependem da futura saída do modelo.
Enquanto não houver score, `p` permanece `NULL` e a classificação/recomendação
deve indicar **não avaliado**, sem converter ausência em baixo risco. Scores
fora de `[0,1]` ou não finitos devem ser sinalizados como inválidos.

Não usar `loan_status`/`status_inadimplencia`, classificação do credor ou taxa
de inadimplência de um segmento como substitutos da probabilidade individual.
O alvo permanece separado dos preditores. A Gold destinada ao ML deve preservar
valores observados para ajustar imputação no treino; a view preenchida da Silver
continua adequada ao consumo descritivo. O BCB permanece como contexto separado,
conforme a decisão de enriquecimento macroeconômico.

### Modelos Gold implementados

`gold.dim_clientes` é uma tabela derivada de `silver.credito_imputado_analise`,
com perfil e faixas de idade/renda, moradia, emprego e histórico de crédito.
O grão adotado é **uma pessoa por linha elegível na versão selecionada**, como
premissa para a base de estudo, sem comprovação de identidade real na fonte.
A chave técnica `id_perfil_credito` e os metadados permitem rastrear cada perfil.

O projeto também cria `id_registro_credito` para vincular o registro entre ABT,
fato e futuro score/relatório. A chave compacta simplifica os relacionamentos;
a tripla de origem poderia cumprir essa função diretamente. Seu papel e seus
limites de cibersegurança estão no [guia da Gold](docs/gold.md): hashes não
substituem autenticação, autorização, anonimização ou conferência dos valores.

Para construir a tabela e executar seus testes:

```bash
python -m src.transformation.construir_gold
```

O executor constrói os cinco modelos Gold e executa seus testes:

| Modelo | Grão e uso |
| --- | --- |
| `gold.dim_clientes` | Perfil de uma pessoa por linha elegível na versão selecionada, sob a premissa de estudo |
| `gold.fct_contratos` | Registro de crédito com métricas financeiras, alvo e vínculo técnico ao perfil |
| `gold.agg_carteira` | Métricas agregadas por arquivo/versão, sem competência mensal fictícia |
| `gold.contexto_macro_mensal` | Observação BCB por série, referência e origem; contexto separado dos contratos |
| `gold.abt_credito` | Registro com 12 candidatos a features, alvo separado e valores observados para ML |

`agg_carteira` adapta a proposta de `agg_carteira_mensal`: a fonte não tem datas
contratuais para calcular métricas mensais reais. A soma dos montantes dos
registros inadimplentes é descritiva, sem representar saldo devedor ou perda
esperada. Na fato, a probabilidade permanece `NULL` e a faixa/recomendação
permanece “Não avaliado” enquanto não houver modelo.

A ABT não recebe a imputação global do consumo BI: preserva os nulos de emprego
para ajuste no treino. O `config.meta` em `dbt_project/models/gold/schema.yml`
declara os 12 candidatos, o alvo e o grupo de avaliação. Metadados e grupo não
devem ser incluídos automaticamente como preditores.

Na execução de 11/12/2026, os cinco modelos foram construídos e **125 testes
passaram**, sem falhas. Dimensão, fato e ABT têm 32.409 registros cada;
o agregado tem uma linha e o contexto BCB, 216 observações.
O [guia da Gold](docs/gold.md) detalha o grão, as métricas, a execução e as limitações.

**Entrega da etapa 4 revisada em 16/12/2026:** os cinco modelos foram revisados
e os 125 testes Gold novamente aprovados. Treinamento, avaliação do modelo,
preenchimento dos scores e relatório final ficam para as próximas etapas.

## Continuidade no VS Code

- A pasta local está vinculada ao repositório GitHub e a branch `main` acompanha `origin/main`.
- As extensões Codex, GitHub Pull Requests e GitHub Actions foram verificadas na preparação do ambiente.
- O PostgreSQL 18 nativo do Windows foi instalado e respondeu na porta `5432` durante a preparação. A opção da stack acima é PostgreSQL via Docker; o contêiner ainda precisa ser preparado. Verificar o uso da porta antes de iniciá-lo.
- O ambiente Python 3.11, o download Kaggle, a coleta BCB e a inicialização do PostgreSQL local com os quatro schemas foram conferidos. Próxima tarefa: preparar a carga Bronze conforme o cronograma. Docker e conexão do dbt ainda precisam ser preparados; a unidade de análise e a definição operacional de inadimplência ainda precisam ser validadas.
- Manter no desenvolvimento e na documentação as regras de prevenção de vazamento de dados descritas abaixo.

## Glossário e conceitos do projeto

A documentação explica as siglas na primeira ocorrência e relaciona os termos técnicos ao negócio, para que pessoas sem experiência prévia em crédito ou aprendizado de máquina também possam acompanhar a análise.

### Banco de dados e schema

Um **banco de dados** reúne os objetos e dados de uma aplicação no servidor PostgreSQL. Um **schema** é um espaço de organização dentro desse banco, que agrupa objetos como tabelas e views. A forma `bronze.contratos`, por exemplo, identifica uma tabela chamada `contratos` dentro do schema `bronze`; é um exemplo de nome, ainda não uma tabela criada.

No banco `financeiro`, os schemas separam responsabilidades:

| Schema | Finalidade prevista |
| --- | --- |
| `bronze` | Dados brutos e metadados de ingestão |
| `silver` | Dados limpos, tipados e validados |
| `gold` | Bases de consumo analítico e ABT |
| `ml_outputs` | Resultados do aprendizado de máquina, como scores e saídas para consumo |

Separar schemas organiza o pipeline, mas não cria isolamento de acesso automaticamente. Permissões específicas exigem configuração de usuários e concessões no PostgreSQL. `ml_outputs` é dedicado às saídas do modelo; o nome e o contrato das tabelas serão definidos na etapa de modelagem.

### ABT — Analytical Base Table (Tabela de Base Analítica)

É a tabela que reúne os dados preparados para treinar ou aplicar o modelo de risco de crédito. Ela organiza as informações usadas para estimar a probabilidade de inadimplência.

Por exemplo, cada linha pode representar um contrato de crédito, com colunas como renda do cliente, valor do empréstimo, taxa de juros e indicadores econômicos. A unidade de análise definitiva — cliente, contrato ou outra — será definida após a avaliação da fonte de dados e documentada para evitar interpretações ou contagens incorretas.

- **Variáveis de entrada (features):** informações que o modelo usa para fazer a previsão, disponíveis no momento da avaliação de risco.
- **Variável alvo (target):** resultado que o modelo aprende a prever. No treinamento, indica se houve inadimplência dentro de um período de acompanhamento a ser definido. O alvo não pode ser usado como variável de entrada; na aplicação a novos casos, o resultado futuro ainda é desconhecido.

### BCB, SGS e séries temporais

**BCB** significa Banco Central do Brasil. **SGS** é seu Sistema Gerenciador de Séries Temporais, que disponibiliza indicadores identificados por códigos numéricos, como `4390`, `433` e `21082`. O código identifica a série, não seu valor.

Uma **série temporal** é uma sequência de observações associadas a datas ou períodos. As três séries coletadas no projeto são mensais: cada observação corresponde a uma competência, isto é, ao mês de referência do indicador. A data de publicação pode ser posterior à competência; a data em que nosso script consulta a API é uma terceira informação, a data de coleta.

| Código SGS | Indicador | O que o valor mensal representa | Papel no projeto |
| --- | --- | --- | --- |
| `4390` | Selic acumulada no mês | Taxa efetiva acumulada no mês, em % a.m. | Contexto do ambiente de juros |
| `433` | IPCA — variação mensal | Variação média dos preços entre um mês e o anterior, em % | Contexto da inflação e do poder de compra |
| `21082` | Inadimplência da carteira de crédito — Total | Percentual do saldo da carteira enquadrado no critério de atraso superior a 90 dias | Contexto da inadimplência observada do mercado |

#### Série 4390 — Selic acumulada no mês

- **Conceito:** Selic é a taxa básica de juros da economia brasileira; a sigla se refere ao Sistema Especial de Liquidação e de Custódia. A série `4390` apresenta a taxa Selic efetiva acumulada no mês.
- **Unidade e periodicidade:** percentual ao mês (% a.m.), com observações mensais.
- **Como interpretar:** um valor hipotético de `1,00` representa uma taxa acumulada de 1% naquele mês. Não representa a meta anual da Selic anunciada nas decisões de política monetária nem a taxa cobrada diretamente em um contrato de crédito pessoal.
- **Uso no projeto:** contextualizar o patamar de juros no período. Seu efeito sobre o risco de inadimplência deve ser investigado, sem presumir uma relação causal automática.

Fonte: [BCB — SGS 4390, Selic acumulada no mês](https://dadosabertos.bcb.gov.br/dataset/4390-taxa-de-juros---selic-acumulada-no-mes).

#### Série 433 — IPCA mensal

- **Conceito:** IPCA significa Índice Nacional de Preços ao Consumidor Amplo. É calculado pelo Instituto Brasileiro de Geografia e Estatística (IBGE) e mede a variação média dos preços de bens e serviços consumidos pelas famílias da população abrangida. O SGS disponibiliza sua variação mensal na série `433`.
- **Unidade e periodicidade:** variação percentual mensal (%), com observações mensais. Não é o número-índice nem a inflação acumulada em 12 meses.
- **Como interpretar:** um valor hipotético de `0,50` indica aumento médio de preços de 0,5% em relação ao mês anterior. A variação é uma média: os preços não sobem todos na mesma proporção e a inflação vivenciada por cada família pode ser diferente.
- **Uso no projeto:** contextualizar a pressão dos preços sobre o orçamento e o poder de compra. A inflação não determina, isoladamente, se uma pessoa ficará inadimplente.

Fontes: [BCB — identificação da série SGS 433](https://www3.bcb.gov.br/sgspub/consultarvalores/consultarValoresSeries.do?method=consultarSeries&series=433) e [IBGE — IPCA](https://www.ibge.gov.br/indicadores/ipca.html).

#### Série 21082 — Inadimplência da carteira total

- **Conceito:** percentual da carteira de crédito do Sistema Financeiro Nacional (SFN) com pelo menos uma parcela atrasada por mais de 90 dias. Inclui os segmentos de crédito livre e direcionado, definidos a seguir.
- **Unidade e periodicidade:** percentual do saldo da carteira (%), com observações mensais. Não é a contagem percentual de clientes ou uma probabilidade futura individual.
- **Como interpretar:** um valor hipotético de `5,00` indica que 5% do saldo da carteira está enquadrado no critério da série. Não significa necessariamente que 5% das pessoas estejam inadimplentes.
- **Uso no projeto:** fornecer contexto agregado de mercado. O rótulo correto é “carteira total”; “inadimplência de recursos livres” não corresponde ao código `21082`. A comparação com o dataset Kaggle exige conferir população, definição do alvo e período.

Fonte: [BCB — SGS 21082, inadimplência da carteira de crédito total](https://dadosabertos.bcb.gov.br/dataset/21082-inadimplencia-da-carteira-de-credito---total).

As três séries são variáveis de contexto econômico, não características individuais dos clientes. Seu uso como entrada do modelo depende da existência de datas reais compatíveis e de informações já publicadas no momento da avaliação. Sem essa correspondência, seu uso será limitado ao contexto do relatório, conforme as condições de enriquecimento macroeconômico do projeto.

### Carteira de crédito e saldo

**Carteira de crédito** é o conjunto de operações de empréstimo e financiamento de uma instituição ou do segmento analisado. **Saldo da carteira** é o valor dessas operações ainda em aberto na data de referência; ele não equivale ao valor de novos empréstimos concedidos naquele mês.

### Crédito com recursos livres e crédito direcionado

| Termo | Significado | Exemplos para contextualização |
| --- | --- | --- |
| Recursos livres | Operações cujas taxas são negociadas entre a instituição e o tomador em condições de mercado, sem o enquadramento específico dos recursos direcionados | Crédito pessoal e cheque especial são exemplos usuais |
| Recursos direcionados | Operações sujeitas a regras específicas de destinação ou vinculadas a recursos orçamentários, no contexto de políticas de financiamento | Linhas enquadradas de crédito rural, habitacional e de investimento |
| Carteira total | Agregado que reúne os segmentos livre e direcionado no universo estatístico da série | A série SGS `21082` considera os dois segmentos |

“Livre” não significa crédito sem regulação, gratuito ou sem análise de risco. “Direcionado” também não significa necessariamente empréstimo concedido por banco público: o enquadramento depende da operação e de suas regras, e não apenas da natureza da instituição. Os exemplos acima ajudam a entender os segmentos; a classificação de uma operação específica exige verificar a modalidade e o enquadramento.

Fonte conceitual: [BCB — Relatório de Economia Bancária 2023, glossário](https://bcb.gov.br/content/publicacoes/relatorioeconomiabancaria/reb2023p.pdf).

### Inadimplência e definição de default

**Inadimplência** significa descumprimento das condições de pagamento. O critério usado para medi-la precisa ser explicitado. Na série `21082`, o BCB considera o percentual da carteira com pelo menos uma parcela atrasada por mais de 90 dias, incluindo crédito livre e direcionado. O conceito e a abrangência estão no [catálogo oficial da série](https://dadosabertos.bcb.gov.br/dataset/21082-inadimplencia-da-carteira-de-credito---total).

Essa taxa se refere ao saldo da carteira, não à simples contagem de clientes. Um valor hipotético de 5% não significa automaticamente que 5 em cada 100 pessoas estejam inadimplentes. A taxa total também não é a média aritmética simples das taxas dos segmentos: seus diferentes saldos influenciam o agregado.

**Default** é o evento de inadimplência definido para uma análise ou modelo. No dataset Kaggle, a coluna `loan_status` é o alvo indicado, mas não devemos presumir que tenha o mesmo critério de atraso superior a 90 dias adotado pelo BCB. Essa equivalência depende de documentação da fonte e, se não puder ser verificada, será registrada como limitação.

### Indicador agregado, risco individual e referência de comparação

Um **indicador agregado** resume um conjunto de operações. A série `21082` descreve a inadimplência observada da carteira total no universo do BCB. O **risco individual previsto** é uma estimativa do modelo para um registro, condicionada às suas informações e à definição de alvo e horizonte de previsão.

Uma **referência de comparação (benchmark)** serve para contextualizar resultados, mas exige verificar população, modalidade, período, definição de inadimplência e forma de cálculo. Por exemplo, não é válido concluir que um cliente com probabilidade prevista de 20% tem “quatro vezes o risco do mercado” apenas porque o indicador agregado é 5%: uma probabilidade futura individual e uma proporção observada de saldos não são diretamente equivalentes.

**Aplicação no projeto:** manter `21082` como contexto da carteira total, com o rótulo correto. Comparações específicas com crédito pessoal ou somente recursos livres exigem selecionar e validar outra série adequada. Nenhum código de série será substituído automaticamente por essa explicação.

## Prevenção de vazamento de dados

Vazamento de dados ocorre quando informações indisponíveis no momento da previsão são usadas na construção ou avaliação do modelo, produzindo resultados artificialmente bons.

Na estruturação do projeto, deverão ser definidas e documentadas as seguintes regras:

- Estabelecer a data de referência da avaliação e o período futuro em que será observada a inadimplência.
- Construir a ABT apenas com informações disponíveis até a data de referência, excluindo o alvo e dados que revelem seu resultado futuro.
- Integrar Selic e IPCA considerando a data de publicação dos indicadores, além do período a que se referem.
- Separar treino e avaliação antes de ajustar transformações aos dados. Imputação, normalização, codificação e seleção de variáveis devem ser ajustadas somente no treino e depois aplicadas à avaliação.
- Definir a divisão de treino e avaliação conforme a unidade de análise e o uso pretendido, verificando a ordem temporal e a presença de registros do mesmo cliente nos conjuntos.

Prevenir vazamento torna a avaliação mais confiável, mas não elimina outros vieses. A representatividade dos dados e as diferenças de desempenho entre perfis de clientes também deverão ser avaliadas.
