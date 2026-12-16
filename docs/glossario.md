# Glossário e conceitos do projeto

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


## Score, faixa de risco e encaminhamento

**Probabilidade prevista de default:** estimativa do modelo para o evento indicado
pelo alvo, entre 0 e 1. No relatório é apresentada em percentual, sem transformá-la
em uma pontuação de 0 a 1.000. A fonte não documenta um horizonte temporal que
permita interpretar essa previsão como risco nos próximos 12 meses, por exemplo.

**Faixa de risco:** classificação dessa probabilidade pelos cortes didáticos de
20% e 50%. O cálculo usa o valor completo, antes do arredondamento visual.
Ausência ou inconsistência de score produz “Não avaliado”, sem aprovação.

**Encaminhamento operacional:** ação sugerida por uma política definida para o
estudo. Aprovação automática, análise manual e recusa são rótulos ilustrativos:
o relatório não efetiva decisões, altera juros ou movimenta dinheiro.

**Limiar binário:** valor a partir do qual a previsão é classificada como 1 para
avaliar métricas. O limiar de 0,42 escolhido na validação da etapa 5 é distinto
das faixas de risco 0,20/0,50. São duas perguntas: classificação para avaliação
do modelo e classificação para a política de encaminhamento do estudo.

**Pontos percentuais (p.p.):** diferença absoluta entre percentuais. Por exemplo,
30% menos 20% é 10 p.p.; não é um aumento de apenas 10% em termos relativos.

**Benchmark de mercado:** referência externa para contextualização. A série BCB
21082 descreve uma proporção de saldos da carteira nacional; a carteira Kaggle
mede frequência de registros e o modelo estima uma probabilidade. Sem população,
período e conceitos compatíveis, não se calcula uma vantagem ou diferença direta.

## Treino, calibração, validação e teste

**Treino:** dados para aprender os parâmetros do modelo e do pré-processamento.
**Calibração:** dados separados para ajustar a escala das probabilidades.
**Validação:** dados para comparar alternativas e selecionar o limiar.
**Teste:** avaliação final da escolha previamente congelada.

**Validação cruzada (CV):** repete divisões internas de treino/avaliação para
comparar hiperparâmetros. **Holdout** utiliza uma divisão. Em ambos, o teste
final permanece separado. O desvio dos folds não é, sozinho, intervalo de confiança.

**Undersampling:** redução amostral da classe majoritária somente no treino.
**SMOTENC:** geração sintética de exemplos da classe minoritária distinguindo
variáveis nominais e contínuas; também restrita ao treino e a cada fold.

**Precisão:** proporção de classe 1 entre os registros sinalizados como 1.
**Recall (sensibilidade):** proporção de inadimplentes identificados.
**F1:** média harmônica de precisão e recall. **ROC-AUC:** medida de ordenação
das probabilidades entre as classes. **AP (average precision):** resumo da
relação precisão–recall ao variar o limiar, útil na análise de classe minoritária.
**Matriz de confusão:** contagens de acertos e erros por classe.
**Brier:** erro quadrático médio das probabilidades; menor é melhor.

Para o protocolo, resultados e ressalvas, consulte [modelagem](ml.md) e
[relatório de cliente](relatorio_cliente.md).
