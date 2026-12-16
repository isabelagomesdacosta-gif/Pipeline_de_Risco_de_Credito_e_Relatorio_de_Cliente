# Etapa 6 — relatório de cliente e documentação

O produto traduz as tabelas Gold em uma consulta individual, com perfil,
contrato, comparação com a carteira, probabilidade de default, faixa de risco,
encaminhamento sugerido e contexto BCB. A interface é HTML/CSS responsiva,
conforme a stack escolhida; o PDF imprime o mesmo conteúdo com estilos A4.
Não utiliza Streamlit ou serviços externos para montar o relatório.

## Execução

```powershell
.venv311\Scripts\python.exe -m src.report.app_relatorio --servir
.venv311\Scripts\python.exe -m src.report.app_relatorio --listar --faixa Alto
.venv311\Scripts\python.exe -m src.report.app_relatorio --linha 2 --pdf --capturas
```

O primeiro comando atende em `http://127.0.0.1:8765`. O navegador permite buscar
por faixa, posição original ou prefixo da chave; a consulta individual aceita
posição ou chave completa. “Baixar HTML” produz um documento independente;
“Exportar PDF” imprime esse documento com um perfil temporário isolado de
Chrome/Edge/Chromium. O perfil pessoal do navegador não é utilizado.

Arquivos gerados ficam em `output/reports`, `output/pdf` e `output/capturas`,
ignorados pelo Git. A seleção por posição usa a numeração preservada da origem,
com lacunas após deduplicação/rejeição. Havendo várias fontes, a consulta pede
uma versão; a CLI aceita `--source-sha256` e `--source-file`. `--porta` altera
a porta local e `--navegador` indica um executável de navegador.

## Contrato de consumo: somente Gold

| Tabela | Uso |
| --- | --- |
| `gold.dim_clientes` | Idade, faixas cadastrais, renda, moradia e histórico |
| `gold.fct_contratos` | Finalidade, montante, juros, razão empréstimo/renda e origem |
| `gold.agg_carteira` | Volume, ticket médio e inadimplência observada da mesma versão |
| `gold.score_clientes` | Probabilidade, faixa, execução, modelo e partição do cliente |
| `gold.contexto_macro_mensal` | Observações mensais BCB, com competência e linhagem |

A checagem da existência de `gold.score_clientes` usa `to_regclass`, uma função
de catálogo; não há leitura de dados de negócio em outra camada. Arquivos
HTML/CSS são recursos de apresentação, e `.env` fornece apenas configuração.
O relatório não lê CSVs, notebooks, joblib, manifestos em disco ou `ml_outputs`.

Uma transação `REPEATABLE READ`, somente leitura, reúne as consultas para evitar
misturar estados entre elas. O usuário PostgreSQL de desenvolvimento pode ter
outras permissões, mas essa transação não efetua gravações. Em uma implantação
futura, uma conta restrita à leitura da Gold seria uma barreira adicional.

As junções entre dimensão e fato verificam chave, arquivo e checksum. O agregado
e a contagem de perfis precisam reconciliar com a quantidade de contratos da
versão. A probabilidade média usa somente scores válidos da mesma execução do
cliente; a cobertura indica quantos registros dessa versão têm score válido.
Não se usa o campo histórico `quantidade_com_score` de `agg_carteira`, pois a
fato conserva seus placeholders e o score fica em tabela separada.

## Conteúdo e interpretação

O perfil mostra idade/faixa, renda/faixa, moradia, emprego e histórico. O contrato
mostra finalidade, montante, juros e empréstimo/renda anual. Datas contratuais,
prazo, prestação e moeda não documentados são identificados como indisponíveis,
sem inferir valores. Flags de imputação descritiva são exibidas quando aplicáveis;
o modelo fez sua própria imputação ajustada no treino.

As comparações com a carteira usam a mesma versão e unidade: idade, renda,
montante, empréstimo/renda e probabilidade média da mesma execução. Diferenças
entre percentuais são expressas em pontos percentuais (p.p.). São descrições,
sem atribuir causalidade ou justificar automaticamente uma recusa pela renda,
idade ou finalidade isolada.

**Score:** a probabilidade de default aparece em percentual. Não há conversão
para uma pontuação arbitrária de 0–1.000. A faixa usa a precisão completa do
score antes do arredondamento visual:

| Faixa | Regra | Encaminhamento sugerido |
| --- | --- | --- |
| Baixo | `0 <= p < 0,20` | Aprovação automática |
| Médio | `0,20 <= p < 0,50` | Análise manual / ajuste de taxa |
| Alto | `0,50 <= p <= 1` | Recusa |
| Não avaliado | Ausência ou inconsistência | Análise manual / score indisponível |

Probabilidade ausente, não finita, fora de [0,1], versão divergente, faixa
incoerente ou execução sem identificação/data impedem o uso do score. A ausência
da própria tabela de scores também permite visualizar o cadastro como “Não
avaliado”. A aplicação não atualiza o banco, ajusta juros ou executa a decisão.
O limiar binário 0,42 da etapa 5 é mostrado para auditoria e não substitui os
cortes da política de faixas.

## Benchmark de mercado e limite temporal

As séries BCB são referências contextuais. Para cada série/data, usa-se a versão
mais recentemente ingerida (com desempate determinístico pelo checksum e chave)
e mostram-se até 12 observações recentes. Cada gráfico tem escala própria e
identifica o intervalo; não se compara inclinação ou amplitude entre séries.
Não se mistura a data de competência com a data de contratação de um cliente.

Na carga de referência, a última competência é **dez/2025**: Selic mensal 1,22%,
IPCA mensal 0,33% e inadimplência total 4,20%. São valores armazenados, não uma
consulta atual à internet. Para atualizar o recorte, é necessária nova ingestão
e reconstrução das tabelas macro. Não há data de publicação histórica completa
para alegar disponibilidade desses valores numa decisão contratual passada.

A série `21082` abrange crédito livre e direcionado e mede saldo da carteira
nacional com atraso superior a 90 dias. A carteira do estudo tem frequência de
registros inadimplentes; o cliente tem uma probabilidade estimada. Como conceitos,
períodos e populações não são comprovadamente compatíveis, não se calcula delta
ou “risco relativo ao mercado” entre esses números. A fonte Kaggle tampouco foi
confirmada como carteira brasileira.

Fonte: [catálogo oficial BCB — 21082](https://dadosabertos.bcb.gov.br/dataset/21082-inadimplencia-da-carteira-de-credito---total)
e [decisão de enriquecimento](enriquecimento_macro_silver.md).

## Rastreabilidade e segurança

O relatório registra chave técnica, arquivo, checksum, posição original, ingestão,
execução do score, método e partição. Registros de treino/calibração/validação
são identificados como participantes do desenvolvimento; somente teste é
apresentado como reservado nesta etapa, com ressalva sobre a EDA anterior.
O checksum da fonte não certifica que regras de transformação e de modelagem
continuam iguais: mudanças exigem revisar a compatibilidade e regenerar scores.

O servidor atende apenas em `127.0.0.1`, valida o cabeçalho Host, usa SQL
parametrizado, aplica escape de HTML e não serve arquivos arbitrários. Respostas
têm `Cache-Control: no-store`, bloqueio de enquadramento e política de conteúdo;
erros de banco não exibem credenciais ou detalhes da conexão. Não há autenticação
ou implantação validada para acesso público. PDFs/HTMLs exportados continuam
sendo arquivos persistentes e devem receber os cuidados adequados aos dados.

## Verificação da entrega

- Sete testes Python de política, limites, score inválido/ausente, seleção,
  transação somente leitura, contrato Gold e escape de HTML.
- Consulta HTTP, busca, download HTML/PDF nas faixas Baixo, Médio e Alto.
- PDFs de duas páginas nas três faixas e no cenário sem score, com conferência
  de texto, limites das páginas e inspeção visual.
- Seleções inválidas rejeitadas; `/.env` indisponível e Host externo recusado.
- Capturas de apresentação desktop e celular e das páginas PDF.

```powershell
.venv311\Scripts\python.exe -m unittest tests.test_relatorio_cliente -v
```

Os cenários de ausência/inconsistência usam dados de teste ou cópias em memória;
não apagam scores do banco. As imagens em `docs/images/` representam a base
pública de estudo, sem identificação real de pessoa. O [README](../README.md)
apresenta execução completa, arquitetura e resultados do modelo.

Referências técnicas: [Chromium headless](https://developer.chrome.com/docs/automation-and-testing/headless)
e [renderização de páginas com PyMuPDF](https://pymupdf.readthedocs.io/en/latest/recipes-images.html).
