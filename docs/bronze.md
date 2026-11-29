# Camada Bronze: carga bruta e rastreabilidade

## Escopo desta entrega

Persistir no banco PostgreSQL `financeiro` o CSV de crédito e uma coleta do BCB já salva em disco. O carregador é `src/ingestion/load_bronze.py`; não baixa fontes nem limpa dados. O diagnóstico de qualidade está no notebook [`01_eda_bronze_qualidade.ipynb`](../notebooks/01_eda_bronze_qualidade.ipynb), que consulta a Bronze somente para leitura e apresenta encaminhamentos para revisão dos tratamentos da Silver.

## Execução local

Na raiz do projeto, com o banco e o `.env` já preparados:

```powershell
.\.venv311\Scripts\python.exe -m src.ingestion.load_bronze
```

Se houver mais de uma coleta BCB em `data/raw/bcb/`, selecione explicitamente uma delas:

```powershell
.\.venv311\Scripts\python.exe -m src.ingestion.load_bronze --bcb-dir data/raw/bcb/20261128T174834273759Z
```

`--credit-file` permite indicar outro CSV com o mesmo contrato de colunas. Sem esse parâmetro, a origem é `data/raw/credit_risk_dataset.csv`. Os caminhos padrão são calculados a partir do projeto, e não do diretório de execução.

## Tabelas e tipos

| Tabela | Campos da fonte | Regra de armazenamento |
| --- | --- | --- |
| `bronze.raw_credito` | As 12 colunas originais do CSV | Todos os campos são `TEXT`, preservando strings, campos vazios, zeros, duplicatas e anomalias |
| `bronze.raw_macro_bcb` | `codigo_serie`, `data`, `valor` | Todos os campos são `TEXT`; código adicionado a partir do manifesto, datas e valores mantidos como recebidos |
| `bronze.ingestion_files` | Registro técnico por versão de arquivo e tabela de destino | Guarda contagem, auditoria e metadados da origem; não é uma tabela de negócio |

As 12 colunas do crédito são: `person_age`, `person_income`, `person_home_ownership`, `person_emp_length`, `loan_intent`, `loan_grade`, `loan_amnt`, `loan_int_rate`, `loan_status`, `loan_percent_income`, `cb_person_default_on_file` e `cb_person_cred_hist_length`.

Um campo vazio do CSV continua como string vazia (`''`), não é convertido automaticamente para `NULL`. Um `null` presente no JSON é armazenado como `NULL`. O EDA deverá distinguir vazios de nulos SQL e considerar ambos ao diagnosticar ausência de informação. A inferência de tipos no diagnóstico não deve ser confundida com os tipos físicos deliberadamente textuais da Bronze.

### Colunas técnicas nas duas tabelas brutas

| Coluna | Tipo PostgreSQL | Significado |
| --- | --- | --- |
| `_ingested_at` | `TIMESTAMPTZ NOT NULL` | Instante do início da transação de carga, com informação de fuso; não é data do contrato, competência nem publicação do indicador |
| `_source_file` | `TEXT NOT NULL` | Caminho do arquivo de origem, preferencialmente relativo à raiz do projeto |
| `_source_sha256` | `TEXT NOT NULL` | Checksum SHA-256 do conteúdo original do arquivo |
| `_source_row_number` | `BIGINT NOT NULL` | Posição do registro dentro da fonte, começando em 1 e desconsiderando o cabeçalho CSV; não é um identificador de cliente ou contrato |

Essas colunas não impõem unicidade aos campos de negócio. Registros idênticos na fonte são preservados com suas posições originais.

### Controle técnico de arquivos

`bronze.ingestion_files` contém `target_table`, `_source_file`, `_source_sha256`, `row_count`, `_ingested_at` e `source_metadata` (`JSONB`). Portanto, também possui as colunas de auditoria exigidas para as tabelas Bronze. A chave técnica combina tabela de destino, caminho da fonte e checksum.

No crédito, os metadados identificam o dataset Kaggle. No BCB, guardam uma cópia do manifesto completo e seu checksum: isso preserva os endpoints consultados, o intervalo e o instante de coleta, além dos metadados de cada série. A data de coleta não substitui uma data histórica de publicação.

## Fluxo e integridade

1. Ler o CSV sem inferir tipos e conferir seu cabeçalho e a quantidade de campos por registro.
2. Conferir se o manifesto BCB identifica as três séries esperadas (`4390`, `433` e `21082`), validar os checksums e os volumes dos JSONs e conferir sua estrutura. Valores e datas não são corrigidos nem filtrados por regras de negócio.
3. Abrir uma transação, exigir o schema `bronze` já inicializado e criar as tabelas se não existirem. Um bloqueio transacional coordena execuções concorrentes deste carregador no mesmo banco.
4. Consultar o controle de arquivos. Uma versão já carregada é ignorada somente se a contagem persistida continuar compatível com o controle e a fonte; divergência interrompe a execução.
5. Inserir os dados em lotes, conferir as contagens e registrar a procedência na mesma transação. Qualquer falha desfaz as alterações daquela execução, inclusive cargas anteriores dentro da mesma transação.

Uma versão diferente no mesmo caminho é acrescentada, sem substituir a anterior. Um arquivo idêntico em outro caminho de coleta também é uma origem distinta. Isso preserva snapshots; análises futuras devem selecionar a versão/coleta desejada para não confundir repetição entre snapshots com duplicata dentro da fonte. A carga não aplica `DROP`, `TRUNCATE`, `DELETE` ou substituição de tabelas existentes. Mudanças no contrato da fonte exigem revisão explícita do carregador.

## Verificação local em 29/11/2026

- `bronze.raw_credito`: **32.581 registros**, com 12 campos da fonte e 4 colunas de auditoria.
- `bronze.raw_macro_bcb`: **216 registros**, sendo 72 de cada série, com 3 campos de dados e 4 colunas de auditoria.
- `bronze.ingestion_files`: **4 arquivos**, totalizando **32.797 registros de dados**.
- Os campos de dados foram comparados registro a registro com as fontes e são idênticos; os campos obrigatórios de auditoria estão preenchidos.
- A segunda execução inseriu **zero linhas** nas duas tabelas e preservou os timestamps da carga original.

Esses números descrevem apenas os arquivos conferidos nesta entrega; novas coletas podem ter outros volumes.

## Testes

Os testes de `tests/test_load_bronze.py` verificam checksum divergente, preservação de duplicatas/anomalias/vazios, auditoria, reexecução, acréscimo de uma nova versão, rollback após falha parcial e detecção de perda de linhas de uma carga registrada. Os cenários que usam PostgreSQL criam e removem apenas bancos temporários com prefixo `test_risco_bronze_`.

```powershell
$env:RUN_POSTGRES_TESTS = '1'
.\.venv311\Scripts\python.exe -m unittest discover -s tests -p test_load_bronze.py -v
Remove-Item Env:RUN_POSTGRES_TESTS
```

Não são testes de limpeza ou de qualidade de negócio: esses diagnósticos e regras pertencem às próximas tarefas da etapa 2 e à Silver.
