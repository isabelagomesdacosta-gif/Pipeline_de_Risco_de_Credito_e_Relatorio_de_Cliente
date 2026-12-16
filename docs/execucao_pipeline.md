# Execução detalhada da ingestão, banco e Silver

Este documento preserva as configurações, decisões de implementação e verificações
das etapas iniciais. Os números datados identificam as respectivas cargas; o
[README](../README.md) apresenta a execução completa e o estado atual do produto.
Os comandos abaixo são executados na raiz do repositório.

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

Inicialização local conferida em 28/11/2026: banco `financeiro` e schemas `bronze`, `silver`, `gold` e `ml_outputs`. O inicializador não cria tabelas nem carrega os arquivos de `data/raw/`; essas responsabilidades pertencem à ingestão e ao dbt.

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

Carga local conferida em 29/11/2026: **32.581 registros de crédito** e **216 observações macroeconômicas** (72 por série). A reexecução não inseriu novas linhas. Nenhuma limpeza, tipagem de negócio ou deduplicação foi aplicada; o notebook de qualidade e o Plano de Higienização estão em `notebooks/01_eda_bronze_qualidade.ipynb`.

Consulte [docs/bronze.md](../docs/bronze.md) para os tipos, as colunas de auditoria, a seleção de coletas, o controle de versões e as verificações realizadas.

### Notebook EDA 1 — Qualidade

O notebook [`notebooks/01_eda_bronze_qualidade.ipynb`](../notebooks/01_eda_bronze_qualidade.ipynb) analisa a Bronze em uma transação PostgreSQL somente leitura. Segue fases de ambiente, volume/tipos, ausências, duplicatas/chaves, anomalias e síntese, com tabelas, gráficos e interpretações. Seleciona uma única versão de crédito e uma única coleta BCB para não misturar snapshots. Nenhuma limpeza é aplicada às tabelas.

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
Vazios nos campos convertidos viram `NULL`, sem imputação. Essas duas views fazem padronização e tipagem; o tratamento de domínios e a imputação são responsabilidades de views posteriores. Não há enriquecimento temporal dos contratos.
A view `credito_deduplicado` mantém uma ocorrência por padrão exato dos 12 campos
observados e por arquivo/checksum, com rastreabilidade de todas as posições originais.

```powershell
.\.venv311\Scripts\python.exe -m pip install -r requirements.txt
.\.venv311\Scripts\python.exe -m src.transformation.construir_silver
```

Veja o [dicionário de colunas e unidades da Silver](../docs/silver.md) para revisar
as correspondências, as limitações dos metadados e a execução local.

Para análise descritiva, a view complementar `silver.credito_imputado_analise`
preenche emprego e juros pela mediana após a deduplicação, com valores originais,
flags e parâmetros visíveis. A origem `credito_validado` continua sem imputação para permitir ajustar
o preenchimento apenas no treino do modelo. A investigação e a comparação
de duplicatas estão em [diagnostico_nulos_silver.md](../docs/diagnostico_nulos_silver.md).

A validação retira do consumo idades acima de 122 anos e tempos de emprego
maiores que a idade, preservando sete rejeitados em `credito_rejeitado_qualidade`,
com motivo e linhagem. A base `credito_validado` tem 32.409 registros. As decisões estão no
[diagnóstico de outliers](../docs/diagnostico_outliers_silver.md).

A proporção original é preservada. `credito_validado` acrescenta
`emprestimo_renda_proporcao_calculada` (montante dividido pela renda anual positiva)
e um indicador técnico de divergência com a fonte, também propagados à view imputada.

