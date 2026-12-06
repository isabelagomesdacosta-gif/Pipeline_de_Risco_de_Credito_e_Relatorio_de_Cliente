# Propostas de features e investigação das hipóteses de negócio

As Fases 13 a 16 de `notebooks/02_eda_silver_negocio.ipynb` usam a base tratada
`silver.credito_imputado_analise`. As features são calculadas em memória, sem
criar colunas no banco, alterar contratos ou definir a ABT da Gold.

## O que a fonte permite representar

O indicador disponível é o montante solicitado dividido pela renda anual.
Reutilizamos `emprestimo_renda_proporcao_calculada` e conferimos a equivalência
da fórmula com a Silver. Não há parcela, prazo, despesas ou estoque total das
dívidas para calcular comprometimento mensal ou serviço da dívida.

| Variável | Fórmula ou regra | Proposta de uso |
| --- | --- | --- |
| Proporção calculada | Montante / renda anual | Candidata numérica já existente |
| Percentual empréstimo/renda | 100 × proporção | Apresentação, sem duplicar a razão no ML |
| `renda_anual_log1p` | ln(1 + renda anual) | Comparar com renda original no treino |
| `valor_emprestimo_log1p` | ln(1 + montante) | Comparar com montante original no treino |
| `flag_consolidacao_dividas` | 1 para DEBTCONSOLIDATION; 0 para demais | Distinguir finalidade; redundante com a dummy equivalente |
| `proporcao_x_consolidacao` | Proporção × flag de consolidação | Interação candidata, sem ganho presumido |
| `faixa_emprestimo_renda` | Cortes fixos em 10%, 20%, 30% e 50% | EDA/BI e candidata categórica a avaliar |
| Faixa de renda | Cortes já usados na segmentação | EDA/BI e candidata categórica a avaliar |
| Faixa etária | Faixas já usadas na segmentação | Contexto exploratório, sem inclusão automática no ML |

Os percentuais se referem à razão entre montante e renda anual, não à parcela
mensal. Os cortes não são limites regulatórios ou políticas de concessão.
A moeda da renda continua não documentada. As fórmulas não consultam o alvo.

## Como as hipóteses são investigadas

- **Menor renda:** cruzamento de faixa de renda com faixa da proporção, exibindo
  inadimplência, volume e medianas. Não mede renda disponível ou despesas.
- **Consolidação de dívidas:** finalidade cruzada com renda e, separadamente,
  com proporção. Uma tabela compara consolidação com demais finalidades dentro
  dessas faixas. As duas estratificações não controlam todos os fatores ao mesmo
  tempo, nem comprovam dificuldade financeira de cada pessoa.
- **60 anos ou mais:** cruzamento entre idade e renda e perfil financeiro por
  idade, com destaque aos 80 registros do grupo. Não são criados atributos de
  doença, aposentadoria ou capacidade de trabalho.

Cada cruzamento reconcilia com os 32.409 registros e 7.088 inadimplentes da
amostra. Células abaixo de 100 registros são sinalizadas; vazias permanecem sem
taxa, sem assumir inadimplência zero. Esse limiar é um alerta descritivo, sem
teste de significância ou exclusão automática.

## Uso futuro e limites

Na execução de 06/12/2026, a consolidação apresentou maior taxa que as demais
finalidades nas cinco faixas de renda e, separadamente, nas cinco faixas da
proporção. Na renda acima de 25.000 até 50.000, a comparação foi 35,53%
(1.866 registros) contra 26,23% (9.683). Isso não prova causalidade nem controla
simultaneamente todos os atributos.

Na menor faixa de renda, a taxa foi 26,3% na proporção até 10% (308 registros)
e 83,1% na proporção acima de 30% até 50% (634 registros). A associação motiva
a avaliação conjunta dos atributos, sem constituir limite de política.

O grupo 60+ apresentou renda mediana de 58.998, acima dos 54.208 do grupo até
29 anos. Portanto, a hipótese de menor renda não foi confirmada como explicação
geral para a taxa do grupo 60+. A proporção mediana foi 15,66%; são apenas
80 registros, e todas as células de renda desse grupo são pequenas.
Não há evidência sobre saúde ou aposentadoria na fonte.

As propostas não são features definitivamente selecionadas. Proporção e
percentual são equivalentes; a flag de finalidade pode duplicar o one-hot.
Logs, faixas e interações devem ser comparados ao modelo base no treino e na
validação, sem ajustar escolhas pela avaliação final.

Taxas de inadimplência dos segmentos e cruzamentos são resultados exploratórios,
não features copiadas para cada registro. As fórmulas não usam o alvo diretamente,
mas ainda exigem confirmar a disponibilidade dos componentes na data da decisão.
A checagem explícita foi realizada nas Fases 17 a 20 e está detalhada em
[auditoria_data_leakage_silver.md](auditoria_data_leakage_silver.md). Ela distingue
candidatos condicionais, bloqueios por incerteza temporal e redundância.

A imputação global desta view é para análise descritiva. O futuro pipeline de
ML deverá usar os valores observados e ajustar o preenchimento no treino.
Nenhuma associação aqui demonstra causalidade ou define regra de aprovação.
