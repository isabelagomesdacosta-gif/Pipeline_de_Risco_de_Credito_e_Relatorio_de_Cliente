# Investigação de nulos na Silver — linha de pensamento

**Data de referência:** 05/12/2026. **Escopo:** investigação de ausências e imputação descritiva por mediana.
As seções 1 a 7 registram o diagnóstico anterior; a seção 8 documenta a aplicação
por mediana e a comparação de duplicatas. A fonte observada permanece preservada.
A seção 9 registra o recálculo após a adoção da deduplicação.
Branch: `feat/03-camada-silver-testes`.

## Objetivo e recorte

Dimensionar as ausências, investigar suas relações com os demais atributos e
avaliar a relevância e a precisão necessárias antes de escolher um tratamento.
O [notebook diagnóstico](../notebooks/diagnostico_nulos_silver.ipynb) contém código,
tabelas, gráficos, explicações e resultados executados. Complementa o EDA 1;
não substitui o futuro EDA 2 completo de negócio e features.

Fonte: `silver.credito_tratado`, restringida a `data/raw/credit_risk_dataset.csv`,
SHA-256 `ce3c6d2167717bf1627d1c0c81cbccd28323cd4aa7b96d542599366d5ff6aac8`.
Volume: **32.581 registros**, uma versão de arquivo, sem misturar snapshots.
A consulta usou transação `REPEATABLE READ, READ ONLY` e conferiu o controle Bronze.
As 165 repetições excedentes do EDA 1 e os alertas de domínio continuam presentes;
as porcentagens são por registro, sem inferir número de pessoas distintas.

## 1. Quanto representam as ausências?

| Atributo ou condição | Registros | Percentual da base |
| --- | ---: | ---: |
| Tempo de emprego ausente | 895 | 2,7470% |
| Juros ausentes | 3.116 | 9,5639% |
| Ambos ausentes — interseção | 68 | 0,2087% |
| Pelo menos um ausente — união | 3.943 | 12,1021% |
| Ambos observados | 28.638 | 87,8979% |

Não foram encontradas ausências nos outros dez campos de negócio, considerando
nulos SQL e strings vazias/com espaços. Os valores vazios numéricos já haviam sido
convertidos para NULL pelo casting. Esta investigação não altera esse tratamento.

Excluir qualquer registro com ausência nesses dois atributos removeria 3.943
linhas, incluindo 905 inadimplentes e 3.038 não inadimplentes. A inadimplência
observada passaria de 21,8164% para 21,6600%. A pequena diferença agregada não
garante preservação dos segmentos ou ausência de viés de seleção.

## 2. Os grupos com ausência têm o mesmo perfil?

| Campo avaliado | Inadimplência com campo observado | Inadimplência com campo ausente |
| --- | ---: | ---: |
| Tempo de emprego | 21,5426% (31.686 registros) | 31,5084% (895 registros) |
| Juros | 21,9379% (29.465 registros) | 20,6675% (3.116 registros) |

O grupo sem tempo de emprego tem renda anual mediana de 36.000, contra 56.000
entre observados, sem moeda atribuída. A ausência desse campo ocorre em 6,7337%
dos registros com moradia `OWN`, contra 2,2498% em `RENT`. Os grupos e suas contagens
completas estão no notebook, incluindo finalidade, classificação e histórico.

**Interpretação:** a ausência de emprego merece investigação como possível sinal
descritivo. Não significa desemprego, não explica a causa da inadimplência e não
autoriza preencher a duração usando o alvo. Não é possível concluir o mecanismo
de ausência nem provar que os dados faltam aleatoriamente apenas por essas tabelas.

## 3. Relação com os demais atributos

O notebook apresenta três figuras: percentual ausente; mapas de calor de Pearson
e Spearman; mapa de associação com categorias por eta-quadrado (η²).

- Pearson mede relação linear; Spearman mede associação na ordenação dos valores.
  Foram usados pares completos para cada comparação, com tabela de denominadores.
- Na amostra observada, Spearman entre juros e inadimplência é 0,3201, e entre
  tempo de emprego e inadimplência é −0,0976. A relação isolada não determina a
  importância em um modelo nem constitui um critério de exclusão de atributos.
- A classificação do empréstimo está fortemente associada aos juros: η² = 0,9033.
  Cerca de 90,33% da variação observada dos juros está entre médias das classes
  nesta amostra. Não é acurácia, validação de imputação ou explicação causal.
- A associação entre tempo de emprego e moradia tem η² = 0,0559; as demais
  categorias têm valores menores nesse atributo. Não há evidência suficiente
  para reconstruir com precisão a duração real de emprego de cada registro.

As categorias foram tratadas como grupos, sem inventar uma ordenação numérica.
η² varia de 0 a 1, não tem sinal e não é diretamente comparável com correlação.
As medidas incluem os outliers existentes e podem ser influenciadas por eles,
pelas repetições e pelo padrão de ausência. Não houve imputação para os gráficos.

## 4. Relevância e precisão necessárias

| Atributo | Uso possível | Precisão observada e cautela |
| --- | --- | --- |
| Tempo de emprego | Descrição do vínculo e possível variável de modelo, junto a renda e perfil. Não comprova estabilidade ou capacidade de pagamento. | Todos os observados têm valores inteiros em anos; mediana 4. Há 4.105 zeros reais. NULL não pode virar zero por conveniência. Uma estimativa não recupera a duração verdadeira. |
| Taxa de juros | Análise de preço do crédito e relatório de contratos; possível variável apenas se disponível no momento da previsão. | Até duas casas decimais na escala percentual, mediana 10,99. Preservar 16,02 como 16,02%, sem arredondamento ou mudança de escala. Não apresentar taxa imputada como taxa contratada. Periodicidade não confirmada. |

O tipo NUMERIC continua adequado para preservar as casas decimais sem impor
arredondamento. No tempo de emprego, permitir frações futuras não significa
que a fonte atual tenha precisão mensal. Precisão de armazenamento não equivale
à exatidão da informação ou de um preenchimento estimado.

## 5. Disponibilidade e vazamento de dados

Antes de prever na aprovação, confirmar se os juros e a classificação já existem
naquele instante: ambos podem refletir a própria precificação/decisão de crédito.
Em monitoramento de contratos existentes, o cenário de disponibilidade pode ser
outro. Essa distinção será definida antes da seleção final de features.

Uma relação forte juros–classificação permite estudar um futuro preenchimento
por grupos, mas não o valida nem autoriza sua adoção. Qualquer estimador deverá
usar somente dados de treino, respeitando folds, disponibilidade das entradas e
avaliação independente. O alvo nunca será utilizado para preencher um preditor
disponível antes do resultado. Estes resultados são exploratórios em toda a base;
não foram treinados modelos ou escolhidos hiperparâmetros.

## 6. Decisões de modelagem pendentes

1. Confirmar o instante da previsão e a elegibilidade de emprego, juros e classificação.
2. Avaliar manter NULL na Silver e, futuramente, indicadores de ausência explícitos.
3. Se o modelo exigir imputação, comparar métodos ajustados só no treino; manter
   dados observados separados das estimativas no consumo analítico/relatório.
4. Justificar qualquer exclusão por impacto no volume e nos segmentos, sem usar
   apenas um limite arbitrário de percentual ausente.
5. Avaliar robustez das associações após a decisão específica sobre outliers e
   duplicatas. Não antecipar esse tratamento nesta investigação.

## 7. Boxplots e describe — comparação de média e mediana

Para comparar as alternativas de imputação, o notebook
agora inclui `describe()`, boxplots com escala completa e zoom, linhas de média
e mediana, assimetria e análise de sensibilidade. As tabelas usam observados,
sem imputação. A escolha do melhor método não foi validada em um modelo.

| Estatística | Tempo de emprego (anos) | Juros (escala percentual) |
| --- | ---: | ---: |
| Observados | 31.686 | 29.465 |
| Média | 4,7897 | 11,0117 |
| Mediana | 4,0000 | 10,9900 |
| Desvio-padrão | 4,1426 | 3,2405 |
| Mínimo | 0 | 5,42 |
| Q1 (25%) | 2 | 7,90 |
| Q3 (75%) | 7 | 13,47 |
| Máximo | 123 | 23,22 |
| Assimetria amostral | 2,6145 | 0,2086 |
| Pontos fora de 1,5 × IQR | 853 (2,6920% dos observados) | 6 (0,0204% dos observados) |

IQR é o intervalo interquartil: Q3 − Q1. Os limites estatísticos são −5,5 e 14,5
anos para emprego; −0,455 e 21,825 para juros. Esses limites não são regras
de validade de negócio. Nenhum dos 853 ou 6 pontos foi removido ou corrigido.
O zoom apenas limita o eixo: o boxplot e as médias continuam usando todos
os observados.

**Emprego:** a distribuição tem assimetria à direita; a mediana é uma candidata
robusta para um teste de imputação simples. Excluir apenas os dois tempos maiores
que a idade, em um cálculo temporário de sensibilidade, mudaria a média de 4,7897
para 4,7822, mantendo a mediana 4. Portanto, os dois erros de domínio não explicam
sozinhos a diferença entre média e mediana. Na faixa do IQR, a média seria 4,4304
e a mediana permaneceria 4; esse recorte é diagnóstico, não uma decisão de corte.
Os 4.105 zeros observados permanecem distintos de valores ausentes.

**Juros:** média e mediana diferem em apenas 0,0217 ponto percentual. A assimetria
é pequena e os seis pontos fora do boxplot quase não alteram a média: dentro da
faixa IQR, seria 11,0094. O gráfico não oferece motivo forte para preferir uma
das duas estatísticas globais. A relação com classificação pode ser mais
relevante para investigar diferenças entre grupos, sempre condicionada à
disponibilidade no momento da previsão e a validação independente.

**Encaminhamento provisório:** considerar mediana para emprego como baseline
de imputação e comparar média/mediana para juros, sem adotar valores globais
deste diagnóstico no pipeline. A definição depende do uso das variáveis e de
validação no treino; o boxplot não mede erro de imputação ou ganho preditivo.
As estatísticas desta seção são diagnósticas. A aplicação descritiva está documentada na seção 8.

**Entrega inicial, antes da seção 8:** notebook executado e inspecionado, quatro figuras conferidas,
checagem de volume e fonte, tabelas de ausências, sobreposição, cenários de
exclusão, segmentos, pares válidos, associações e precisão. Nenhuma alteração
na Bronze ou nos valores observados. A aplicação descritiva está na seção 8.

## 8. Imputação descritiva e efeito nas duplicatas

O preenchimento por mediana foi acompanhado de uma comparação de duplicatas
antes e depois, para avaliar a ordem dos tratamentos.

Foi criada a view `silver.credito_imputado_analise` no modelo
[`credito_imputado_analise.sql`](../dbt_project/models/silver/credito_imputado_analise.sql).
Ela usa `credito_tratado` como origem e preenche somente NULL. Os observados não
são substituídos. A mediana é calculada por arquivo + checksum, usando os valores
centrais ordenados e sua média exata em NUMERIC, inclusive para contagens pares.
Sem observados em um atributo/snapshot, a mediana e o valor permanecem NULL.

| Atributo | Mediana usada | Preenchimentos | Nulos restantes na view |
| --- | ---: | ---: | ---: |
| Tempo de emprego | 4 anos | 895 | 0 |
| Juros | 10,99% | 3.116 | 0 |

Colunas de apoio na nova view:

- `tempo_emprego_anos_observado` e `taxa_juros_percentual_observada`: valores reais,
  inclusive NULL, para distinguir estimativas de observações.
- `tempo_emprego_imputado` e `taxa_juros_imputada`: indicadores booleanos de preenchimento.
- `mediana_emprego_referencia` e `mediana_juros_referencia`: parâmetros do snapshot.

A comparação foi feita nos mesmos 12 campos de negócio, sem auditoria ou colunas
de apoio. Incluir as flags esconderia possíveis igualdades criadas pelo preenchimento.

| Indicador | Antes | Depois |
| --- | ---: | ---: |
| Total de registros | 32.581 | 32.581 |
| Linhas excedentes idênticas | 165 | 165 |
| Registros envolvidos | 330 | 330 |
| Grupos repetidos | 165 | 165 |

**Novas colisões criadas pela imputação: zero.** Além de comparar totais,
foi verificado se algum grupo após imputação reunia padrões antes distintos.
Não ocorreu. Em simulação temporária sem as repetições exatas, as medianas
também continuam 4 e 10,99; nenhuma exclusão foi aplicada ao banco.

**Implicação para a ordem:** não há aumento de duplicatas neste snapshot que
exija mudar a sequência por esse motivo. Mesmo assim, identificar e registrar
repetições deve usar os valores originais, antes de imputar. Depois de aprovar
regras de duplicatas e domínio, recalcular as estatísticas necessárias. A ausência
de chave de pessoa/contrato continua impedindo excluir por mera igualdade de atributos.

**Separação do ML:** esta é uma view descritiva com medianas globais do snapshot,
para análise descritiva. Não deve ser usada como entrada de treino/avaliação:
o pipeline futuro usará os observados de `silver.credito_tratado` e ajustará a
imputação apenas no treino e dentro dos folds. Não apresentar juros imputados
como taxa real contratada no relatório de cliente.

Verificações: três modelos dbt executados com sucesso; notebook reexecutado
com conferência de todos os observados, auditoria, zeros e contagens; casos sintéticos
de mediana par/ímpar, precisão decimal exata, snapshots isolados e atributo totalmente
ausente validados em consultas somente leitura. A Bronze e `credito_tratado` não
receberam preenchimentos. Nenhuma linha foi excluída.

## 9. Recálculo da imputação após deduplicação

A regra de deduplicação passou a anteceder a imputação descritiva. Os números
de 895 e 3.116 preenchimentos na seção 8 descrevem a aplicação anterior na fonte
completa; o consumo atual usa `silver.credito_deduplicado`, com 32.416 registros.

| Atributo | Ausências após deduplicação | Mediana recalculada | Nulos após imputação |
| --- | ---: | ---: | ---: |
| Tempo de emprego | 887 | 4 anos | 0 |
| Juros | 3.095 | 10,99% | 0 |

Os observados, as flags e as posições de origem continuam rastreáveis. Não foram
criadas novas duplicatas pelo preenchimento. A Fase 7 do notebook foi atualizada
para ler os observados deduplicados e a view imputada na mesma transação somente
leitura. As fases anteriores preservam a investigação da fonte completa, com
32.581 registros, para manter a evidência que fundamentou a decisão.

A entrada futura do ML será `credito_deduplicado`, com NULLs observados, nunca
a view preenchida por estatísticas globais. O ajuste da imputação continuará
restrito ao treino. Ver o [diagnóstico de duplicatas](diagnostico_duplicatas_silver.md)
para o critério de representação e as verificações da linhagem.

## 10. Recálculo após a regra de idade

Após retirar do consumo os cinco registros com idade acima de 122, os observados
elegíveis passam a ser lidos de `silver.credito_validado`, com 32.411 linhas.
As medianas continuam 4 anos e 10,99%. São 887 ausências de emprego e 3.094 de
juros preenchidas; uma ausência de juros pertencia a um dos rejeitados por idade.
A Fase 7 do notebook acompanha o consumo atual. Os diagnósticos anteriores
permanecem identificados por etapa, sem substituir fatos históricos por novos volumes.
O ML usará a base validada observada, com imputação aprendida somente no treino.

## 11. Recálculo após a regra de tempo de emprego

Dois registros com emprego maior que idade foram retirados do consumo, que passa
a 32.409 linhas. Ambos tinham emprego e juros observados: as ausências elegíveis
permanecem 887 e 3.094, com medianas 4 e 10,99. A Fase 7 do notebook foi conferida
contra as views atuais. Os registros rejeitados permanecem auditáveis; nenhuma
ausência original foi convertida em erro de domínio.
