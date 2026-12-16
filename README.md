# Pipeline de Risco de Crédito e Relatório de Cliente

**Autora: Isabela Gomes da Costa** · Analytics Engineering · Python · PostgreSQL · dbt · Machine Learning

Projeto de estudo que transforma dados brutos de crédito em uma base analítica
testada, compara modelos de inadimplência e apresenta um relatório individual
em HTML/PDF. A proposta parte de uma fintech que recebe planilhas desconectadas
e precisa compreender a carteira e avaliar registros de crédito com rastreabilidade.

O produto reúne perfil cadastral, resumo do contrato, indicadores da carteira,
probabilidade prevista e encaminhamento sugerido. As regras de aprovação,
análise manual e recusa são **didáticas**: o relatório não executa decisões de
crédito e os resultados não validam uma política real de concessão.

## Relatório de cliente

Consulta por chave técnica ou número original do registro, busca por faixa e
exportação de um HTML independente ou PDF A4. O relatório lê exclusivamente
tabelas `gold.*`, em transação somente leitura; não consulta CSVs, Bronze,
Silver, arquivos de modelo ou o schema `ml_outputs`.

![Consulta HTML: score, encaminhamento, perfil e comparação com a carteira](docs/images/relatorio_cliente_html.png)

![PDF: contexto BCB, política de encaminhamento e rastreabilidade](docs/images/relatorio_contexto_bcb.png)

Capturas geradas com o registro de origem 2 da base pública de estudo. Cada
linha elegível é considerada um cliente distinto dentro da versão selecionada,
como premissa de modelagem. A fonte não fornece identidade real para comprovar
essa unicidade. Consulte o [relatório e suas regras](docs/relatorio_cliente.md).

## Arquitetura e entregas

```mermaid
flowchart LR
    K[CSV Kaggle] --> BC[Bronze: crédito bruto]
    BC --> SC[Silver: crédito validado]
    SC --> G[Gold: perfis, contratos, carteira e ABT]
    G --> M[Comparação de modelos]
    M --> P[gold.score_clientes]
    G --> R[Relatório HTML / PDF]
    P --> R
    B[API BCB / SGS] --> BM[Bronze: macro bruto]
    BM --> SM[Silver: macro mensal]
    SM --> GM[gold.contexto_macro_mensal]
    GM --> R
```

| Etapa | Entrega |
| --- | --- |
| 1 — Ingestão e infraestrutura | Download Kaggle, API BCB, banco `financeiro` e schemas `bronze`, `silver`, `gold`, `ml_outputs` |
| 2 — Bronze e EDA 1 | Carga rastreável, diagnóstico de nulos/duplicatas/domínios e Plano de Higienização |
| 3 — Silver e EDA 2 | Tipagem, nomes em português, deduplicação, validação, imputação descritiva, testes e investigação de features/leakage |
| 4 — Gold | `dim_clientes`, `fct_contratos`, `agg_carteira`, `contexto_macro_mensal` e `abt_credito` |
| 5 — Modelo | 12 experimentos, calibração, seleção de limiar, avaliação reservada e persistência de scores |
| 6 — Relatório | Consulta individual, comparação com a carteira, contexto BCB, encaminhamento e exportação HTML/PDF |

**ABT** significa *Analytical Base Table* (Tabela de Base Analítica): contém as
entradas permitidas e o alvo para modelagem. O grão é um registro elegível por
arquivo, versão e posição original. As chaves técnicas relacionam as tabelas e
não entram nos preditores. Veja [Gold e suas premissas](docs/gold.md).

## Dados e decisões de escopo

- **Crédito:** [Credit Risk Dataset — laotse/Kaggle](https://www.kaggle.com/datasets/laotse/credit-risk-dataset), versão conferida com 32.581 linhas e 12 colunas. Após remover 165 duplicatas excedentes e rejeitar sete registros por domínio, restam **32.409 registros**, com **7.088 inadimplentes (21,87%)**.
- **Macroeconomia:** séries SGS **4390** (Selic acumulada no mês), **433** (IPCA mensal) e **21082** (inadimplência da carteira total). A carga de referência possui **216 observações**, 72 por série, no recorte 2020–2025.
- **Unidades:** a moeda da base de crédito e a periodicidade de sua taxa de juros não estão documentadas. Os valores não são rotulados como reais, e a razão empréstimo/renda anual não é comprometimento mensal com parcelas.
- **Grão de estudo:** cada registro elegível representa um cliente nesta versão. Não há CPF, ID real de cliente/contrato ou vínculo de identidade entre versões.

### Por que não há junção histórica com o BCB?

A base escolhida não contém data de contratação ou competência dos empréstimos.
O mês de um indicador BCB e a data de ingestão não permitem descobrir quando um
contrato foi celebrado. Por isso, não atribuímos safras fictícias nem fazemos
`LEFT JOIN` temporal: os indicadores permanecem separados para contexto do
relatório e não são preditores do modelo.

A última competência da carga de referência é **dezembro de 2025**, explicitada
no relatório. Isso não representa um indicador atualizado automaticamente na
data de emissão. A série `21082` inclui crédito livre e direcionado, conforme o
[catálogo oficial do BCB](https://dadosabertos.bcb.gov.br/dataset/21082-inadimplencia-da-carteira-de-credito---total).
Sua proporção de saldos nacionais não equivale à frequência de registros
inadimplentes do Kaggle nem à probabilidade individual prevista. O relatório
apresenta a referência de mercado sem calcular diferenças ou razões de risco
entre medidas incompatíveis.

A alternativa Home Credit (`application_train.csv` + `bureau.csv`) não foi
adotada. A junção entre esses arquivos seria com histórico externo de crédito,
distinta da integração temporal com o BCB. Consulte a
[decisão completa de enriquecimento](docs/enriquecimento_macro_silver.md).

## Stack e ambiente

| Componente | Implementação |
| --- | --- |
| Linguagem | Python 3.11 |
| Dados e gráficos | pandas, NumPy, requests, Seaborn e Matplotlib |
| Banco | PostgreSQL; ambiente de referência: versão 18 nativa do Windows |
| Transformação e qualidade | dbt Core com `dbt-postgres` |
| Modelagem | scikit-learn e imbalanced-learn |
| Relatório | HTML/CSS, servidor local da biblioteca padrão Python e impressão com Chrome/Edge/Chromium |
| Conferência de PDF | PyMuPDF, incluindo exportação das páginas em PNG |
| Versionamento | Git/GitHub e Conventional Commits |

PostgreSQL via Docker foi a opção arquitetural inicial; o ambiente reproduzido
utiliza a instalação nativa. O projeto não fornece uma configuração Docker
validada. A conexão é configurável pelo `.env`. Não utiliza DuckDB ou Streamlit.

## Executar a partir de um clone

Os comandos abaixo são para PowerShell, na raiz do repositório. É necessário
ter Python 3.11, Git e PostgreSQL instalado e em execução. Para PDF automático,
tenha Chrome, Edge ou Chromium instalado; o HTML também pode ser impresso pelo
navegador. O banco e os arquivos brutos não estão versionados.

### 1. Ambiente e conexão

```powershell
git clone https://github.com/isabelagomesdacosta-gif/Pipeline_de_Risco_de_Credito_e_Relatorio_de_Cliente.git
cd Pipeline_de_Risco_de_Credito_e_Relatorio_de_Cliente
py -3.11 -m venv .venv311
.\.venv311\Scripts\python.exe -m pip install -r requirements.txt
```

Crie o ambiente apenas se ainda não existir. Para configurar a conexão sem
sobrescrever um `.env` existente:

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

Preencha `POSTGRES_PASSWORD` no `.env` e confira host, porta, usuário e nome do
banco. Não versione credenciais. A conta da inicialização precisa poder criar
o banco e seus schemas; a aplicação de relatório utiliza a conexão configurada
em uma transação somente leitura.

```powershell
.\.venv311\Scripts\python.exe -m src.database.testar_conexao
.\.venv311\Scripts\python.exe -m src.database.inicializar_banco
```

O inicializador cria `financeiro` quando necessário, remove `public` somente
quando vazio (`RESTRICT`) e cria os quatro schemas do projeto. Não apaga objetos
existentes com `CASCADE`.

### 2. Ingestão, Silver e Gold

```powershell
.\.venv311\Scripts\python.exe src/ingestion/download_kaggle.py
.\.venv311\Scripts\python.exe src/ingestion/fetch_bcb_api.py --data-inicial 2020-01-01 --data-final 2025-12-31
.\.venv311\Scripts\python.exe -m src.ingestion.load_bronze
.\.venv311\Scripts\python.exe -m src.transformation.construir_silver
.\.venv311\Scripts\python.exe -m src.transformation.construir_silver --test
.\.venv311\Scripts\python.exe -m src.transformation.construir_silver --test-categorias
.\.venv311\Scripts\python.exe -m src.transformation.construir_silver --test-faixas
.\.venv311\Scripts\python.exe -m src.transformation.construir_gold
```

O dbt é executado pelos wrappers Python, que reaproveitam a configuração do
`.env`. A construção Gold inclui seus testes. O download Kaggle pode trazer uma
nova versão; checksums, resultados e números devem ser conferidos novamente.
Os detalhes de autenticação, arquivos, seleção de cargas e reexecução estão em
[execução do pipeline](docs/execucao_pipeline.md), [Bronze](docs/bronze.md) e
[Silver](docs/silver.md).

### 3. Treinar e gerar scores

```powershell
.\.venv311\Scripts\python.exe -m src.ml.train_predict --preparar
.\.venv311\Scripts\python.exe -m src.ml.train_predict --salvar-banco
```

`--preparar` confere a ABT e as partições sem treinar. A separação por grupos e
os experimentos podem levar alguns minutos. Havendo várias versões, selecione
`--source-sha256 <checksum>`. Os artefatos ficam em `artifacts/ml/<run_id>/`, fora
do Git. A tabela `gold.score_clientes` guarda o score mais recente por chave;
`ml_outputs.execucoes_modelo` registra os manifestos das execuções.

Ao reconstruir ou alterar a Gold, confira a compatibilidade da versão e das
regras antes de consumir scores anteriores; reexecute o treinamento quando a
base ou sua política mudar. O checksum da fonte não resume todas as decisões
de transformação. Veja [método e limitações](docs/ml.md).

### 4. Consultar e exportar o relatório

```powershell
.\.venv311\Scripts\python.exe -m src.report.app_relatorio --servir
```

Abra **[http://127.0.0.1:8765](http://127.0.0.1:8765)**. Use “Buscar clientes”
para filtrar a faixa ou localizar um número de origem/prefixo da chave. A
consulta individual aceita o número ou a chave completa. O servidor fica
restrito ao computador local; `Ctrl+C` encerra.

Também é possível gerar arquivos sem manter o servidor:

```powershell
.\.venv311\Scripts\python.exe -m src.report.app_relatorio --listar
.\.venv311\Scripts\python.exe -m src.report.app_relatorio --listar --faixa Alto
.\.venv311\Scripts\python.exe -m src.report.app_relatorio --linha 2 --pdf --capturas
```

O número 2 é um exemplo elegível na versão de referência; escolha outro pela
lista quando necessário. Posições removidas no tratamento não são renumeradas.
Use `--cliente <chave_tecnica>` como alternativa. Havendo várias versões, use
`--source-sha256 <checksum>` e, se necessário, `--source-file <arquivo>`.

| Saída | Local |
| --- | --- |
| Relatório independente | `output/reports/cliente_<chave>.html` |
| PDF A4 | `output/pdf/cliente_<chave>.pdf` |
| Capturas das páginas | `output/capturas/cliente_<chave>_pagina_<n>.png` |

Os arquivos individuais gerados ficam fora do Git. As capturas de demonstração
em `docs/images/` usam somente a base pública do estudo. A exportação automática
detecta o navegador; `--navegador <caminho_do_executavel>` permite indicá-lo.
O relatório não faz novas chamadas à API BCB ou treinamento durante a consulta.

## Resultados do modelo

Referência: execução de **16/12/2026**, semente 42. Foram comparadas 12 combinações:
regressão logística e árvore × distribuição original, undersampling e SMOTENC ×
seleção por holdout ou validação cruzada de cinco folds.

O melhor resultado na validação foi a **árvore com SMOTENC**, profundidade 8,
calibração sigmoid e limiar binário 0,42 escolhido por F1. Holdout e CV
selecionaram os mesmos parâmetros e produziram resultados finais iguais; isso
não demonstra que CV seja dispensável nem superior nesta execução.

| Métrica no teste reservado (6.482 registros) | Resultado |
| --- | ---: |
| ROC-AUC | 0,8566 |
| Average precision (AP) | 0,7464 |
| Precisão da classe inadimplente | 74,01% |
| Recall da classe inadimplente | 60,44% |
| F1 da classe inadimplente | 0,6654 |
| Brier | 0,0991 |

Matriz de confusão: **4.763 verdadeiros negativos, 301 falsos positivos,
561 falsos negativos e 857 verdadeiros positivos**. O modelo identificou
857 dos 1.418 inadimplentes do teste; os erros precisam ser considerados antes
de qualquer interpretação operacional.

Imputação, codificação, escala e balanceamento são ajustados apenas no treino
de cada divisão. Grupos com padrões iguais ficam na mesma partição. Calibração,
validação e teste mantêm a distribuição natural. A EDA anterior já examinou toda
a amostra; não há validação temporal ou externa. As previsões sobre treino,
calibração e validação não equivalem ao desempenho independente no teste.

Consulte a [comparação completa](docs/resultados_modelos.md), o
[protocolo de ML](docs/ml.md) e o
[notebook de revisão](notebooks/03_modelo_risco.ipynb).

## Política de encaminhamento

| Probabilidade sem arredondar | Faixa | Sugestão do estudo |
| --- | --- | --- |
| `p < 0,20` | Baixo | Aprovação automática |
| `0,20 <= p < 0,50` | Médio | Análise manual / ajuste de taxa |
| `p >= 0,50` | Alto | Recusa |
| Score ausente, inválido ou incompatível | Não avaliado | Análise manual / score indisponível |

Esses cortes são distintos do limiar binário de avaliação de 0,42. Não há
custos de erros definidos para otimizar perdas financeiras, cálculo de nova
taxa de juros ou execução automática de concessão/recusa. A fonte também não
define horizonte detalhado do default ou datas para uma avaliação temporal.

## Qualidade e rastreabilidade

- Bronze preserva dados brutos, instante de ingestão, arquivo/endpoint, checksum e posição original.
- Silver conserva originais, flags e rejeições; as imputações globais servem ao EDA/BI. A ABT usa entradas observadas para aprender imputação somente no treino.
- Gold tem testes de chaves, categorias, faixas, reconciliação e colunas permitidas na ABT.
- O relatório seleciona uma única versão e reconcilia perfis, contratos e agregado. A média prevista usa scores da mesma execução do cliente.
- O score é rejeitado no consumo se a versão, probabilidade, faixa ou identificação de execução for incompatível. Ausência não vira risco baixo.
- Chaves e checksums técnicos auxiliam rastreabilidade/integridade; não são identidade real, anonimização ou autenticação de origem.

Para executar os testes de ML e relatório:

```powershell
.\.venv311\Scripts\python.exe -m unittest tests.test_modelo_risco tests.test_relatorio_cliente -v
.\.venv311\Scripts\python.exe -m src.transformation.construir_gold --test
```

Os testes PostgreSQL que criam bancos temporários exigem ativação explícita,
conforme [execução detalhada](docs/execucao_pipeline.md). O servidor de relatório
é uma ferramenta de desenvolvimento local, sem autenticação ou implantação
validada para acesso público. Modelos joblib só devem ser carregados de origem
confiável; credenciais, dados brutos e artefatos individuais não são publicados.

## Organização do repositório

```text
data/raw/                     # arquivos originais, fora do Git
src/database/                 # configuração e inicialização PostgreSQL
src/ingestion/                # Kaggle, API BCB e carga Bronze
src/transformation/           # execução das transformações dbt
src/ml/                       # leitura ABT, pipelines, comparação e scores
src/report/                   # consulta Gold, política, HTML/CSS e exportação
notebooks/                    # EDA 1, EDA 2 e revisão dos modelos
dbt_project/                  # modelos Silver/Gold, macros e testes
tests/                        # verificações Python
docs/                         # decisões, dicionários, glossário e capturas
artifacts/ml/                 # modelos e resultados por execução, fora do Git
output/                       # relatórios/PDFs gerados, fora do Git
requirements.txt
README.md
```

## Documentação e desenvolvimento

- [Glossário e prevenção de vazamento](docs/glossario.md)
- [Execução detalhada das etapas iniciais](docs/execucao_pipeline.md)
- [Bronze e auditoria](docs/bronze.md)
- [Dicionário e regras Silver](docs/silver.md)
- [Decisões de features](docs/feature_engineering_silver.md) e [auditoria de leakage](docs/auditoria_data_leakage_silver.md)
- [Gold e suas premissas](docs/gold.md)
- [Modelo](docs/ml.md) e [resultados](docs/resultados_modelos.md)
- [Relatório de cliente](docs/relatorio_cliente.md)

O desenvolvimento segue uma branch `feat/` por etapa, commits atômicos no
formato `<tipo>(<escopo>): <descrição>` e integração por pull request para
`main`. Exemplos: `feat(relatorio): adiciona consulta individual da gold` e
`test(relatorio): valida encaminhamento e ausencia de score`.
