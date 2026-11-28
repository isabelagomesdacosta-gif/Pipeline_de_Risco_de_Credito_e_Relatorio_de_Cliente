# Pipeline_de_Risco_de_Credito_e_Relatorio_de_Cliente
Construção de um fluxo de Analytics Engineering, desde a ingestão de dados brutos até a geração de um score de inadimplência e um relatório individual por cliente.

## Escopo e arquitetura

Projeto prático de nível intermediário, com carga horária máxima de 30 horas. O objetivo é apoiar a análise da carteira e a avaliação individual de risco por meio de uma base confiável, documentada e testada, um modelo simples e interpretável de inadimplência e um relatório de cliente.

Fluxo previsto: CSV de risco de crédito do Kaggle e indicadores oficiais do Banco Central do Brasil (BCB), Selic e IPCA → Bronze (dados brutos e metadados) → Silver (limpeza, tipagem, testes e integração temporal) → Gold (base de consumo e ABT) → modelo preditivo → `gold_score_clientes` → relatório individual.

## Decisão sobre as fontes de dados — opção 4.1

**Decisão registrada em 28/11/2026:** adotar a combinação principal de crédito pessoal (pessoa física), conforme a opção 4.1 do enunciado.

- **Base principal:** [Credit Risk Dataset, de laotse, no Kaggle](https://www.kaggle.com/datasets/laotse/credit-risk-dataset), com ingestão em lote (batch). A coluna `loan_status` é o alvo indicado pelo enunciado; sua codificação e significado serão conferidos na documentação e nos dados.
- **Fonte complementar:** API pública do Sistema Gerenciador de Séries Temporais (SGS) do Banco Central do Brasil (BCB). Séries propostas no enunciado: `4390` (Selic), `433` (IPCA) e `21082` (indicador de inadimplência). Antes da ingestão, validar no catálogo oficial a descrição, a população de referência, a unidade, a periodicidade e a disponibilidade de cada série.
- **Justificativa:** a combinação atende ao limite de 30 horas e ao objetivo de gerar uma previsão individual de risco, com menor esforço de entendimento de negócio. A alternativa 4.2 exige conhecimentos contábeis de fundos que não fazem parte da bagagem de domínio informada pela autora.
- **Limite de escopo:** a alternativa 4.2 (CVM/FIDCs e BCB SCR.data) e a base alternativa Home Credit ficam fora da implementação atual.

### Condições para o enriquecimento macroeconômico

Na exploração inicial, verificar se a base contém datas reais de referência dos registros. A integração na Silver depende de compatibilidade temporal e de informações disponíveis na data da previsão. Se essas datas não existirem, não atribuir safras fictícias como se fossem observadas: documentar a limitação e definir o uso dos indicadores como contexto do relatório, ou explicitar uma simulação didática antes de implementá-la.

A comparação com indicadores nacionais também exige verificar se conceitos de inadimplência, períodos, população e unidades são compatíveis. Uma taxa agregada de mercado não equivale à probabilidade individual prevista pelo modelo. A escolha das fontes não confirma, por si só, que o dataset represente uma carteira brasileira.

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

## Continuidade no VS Code

- A pasta local está vinculada ao repositório GitHub e a branch `main` acompanha `origin/main`.
- As extensões Codex, GitHub Pull Requests e GitHub Actions foram verificadas na preparação do ambiente.
- O PostgreSQL 18 nativo do Windows foi instalado e respondeu na porta `5432` durante a preparação. A opção da stack acima é PostgreSQL via Docker; o contêiner ainda precisa ser preparado. Verificar o uso da porta antes de iniciá-lo.
- O ambiente Python 3.11 foi criado e o download da base Kaggle foi concluído e conferido. Próximas tarefas: coletar os indicadores do BCB e preparar a carga Bronze conforme o cronograma. A disponibilidade do Docker e a conexão do dbt ainda precisam ser verificadas; os metadados das fontes, a unidade de análise e a definição operacional de inadimplência ainda precisam ser validados.
- Manter no desenvolvimento e na documentação as regras de prevenção de vazamento de dados descritas abaixo.

## Glossário e conceitos do projeto

A documentação explica as siglas na primeira ocorrência e relaciona os termos técnicos ao negócio, para que pessoas sem experiência prévia em crédito ou aprendizado de máquina também possam acompanhar a análise.

### ABT — Analytical Base Table (Tabela de Base Analítica)

É a tabela que reúne os dados preparados para treinar ou aplicar o modelo de risco de crédito. Ela organiza as informações usadas para estimar a probabilidade de inadimplência.

Por exemplo, cada linha pode representar um contrato de crédito, com colunas como renda do cliente, valor do empréstimo, taxa de juros e indicadores econômicos. A unidade de análise definitiva — cliente, contrato ou outra — será definida após a avaliação da fonte de dados e documentada para evitar interpretações ou contagens incorretas.

- **Variáveis de entrada (features):** informações que o modelo usa para fazer a previsão, disponíveis no momento da avaliação de risco.
- **Variável alvo (target):** resultado que o modelo aprende a prever. No treinamento, indica se houve inadimplência dentro de um período de acompanhamento a ser definido. O alvo não pode ser usado como variável de entrada; na aplicação a novos casos, o resultado futuro ainda é desconhecido.

## Prevenção de vazamento de dados

Vazamento de dados ocorre quando informações indisponíveis no momento da previsão são usadas na construção ou avaliação do modelo, produzindo resultados artificialmente bons.

Na estruturação do projeto, deverão ser definidas e documentadas as seguintes regras:

- Estabelecer a data de referência da avaliação e o período futuro em que será observada a inadimplência.
- Construir a ABT apenas com informações disponíveis até a data de referência, excluindo o alvo e dados que revelem seu resultado futuro.
- Integrar Selic e IPCA considerando a data de publicação dos indicadores, além do período a que se referem.
- Separar treino e avaliação antes de ajustar transformações aos dados. Imputação, normalização, codificação e seleção de variáveis devem ser ajustadas somente no treino e depois aplicadas à avaliação.
- Definir a divisão de treino e avaliação conforme a unidade de análise e o uso pretendido, verificando a ordem temporal e a presença de registros do mesmo cliente nos conjuntos.

Prevenir vazamento torna a avaliação mais confiável, mas não elimina outros vieses. A representatividade dos dados e as diferenças de desempenho entre perfis de clientes também deverão ser avaliadas.
