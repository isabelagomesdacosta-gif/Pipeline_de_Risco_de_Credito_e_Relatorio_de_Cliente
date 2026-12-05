# Investigação de outliers e anomalias de domínio

**Data de referência:** 05/12/2026. **Escopo:** evidências para definir tratamentos,
sem corrigir, limitar, substituir ou excluir extremos.

O [notebook de diagnóstico](../notebooks/diagnostico_outliers_silver.ipynb) contém
describe, percentis, Q1/Q2/Q3, IQR, boxplots completos e com zoom, correlações
Pearson/Spearman, pares válidos, alertas de domínio e cenários de sensibilidade.
Os gráficos e as tabelas usam valores observados, antes da imputação.

## 1. Base e critérios

Fonte: `silver.credito_deduplicado`, uma versão do arquivo
`data/raw/credit_risk_dataset.csv`, SHA-256
`ce3c6d2167717bf1627d1c0c81cbccd28323cd4aa7b96d542599366d5ff6aac8`.
São 32.416 representantes, com linhagem para 32.581 ocorrências da Bronze.
Há 887 ausências de emprego e 3.095 de juros; não foram preenchidas para calcular
os quartis. O BCB é examinado separadamente em uma coleta de 216 observações.
As consultas usam `REPEATABLE READ, READ ONLY`.

- Q1 = percentil 25; Q2 = mediana; Q3 = percentil 75.
- IQR = Q3 − Q1. Os limites são Q1 − 1,5 × IQR e Q3 + 1,5 × IQR.
- O critério de 3 × IQR é apresentado como sensibilidade estatística adicional.
- Os quartis usam interpolação linear nos valores observados. Ausências não são
  contadas como outliers. O percentual por atributo tem os observados como denominador.
- Idades, rendas, durações, montantes, taxas e proporção são examinados como variáveis
  numéricas ordenadas. O alvo binário não recebe regra de outlier contínuo.

**Distinção:** um outlier estatístico é incomum na distribuição observada; uma
inconsistência de domínio envolve significado ou relação entre campos. Nenhum
dos dois, isoladamente, informa a correção verdadeira a aplicar.

## 2. Quartis e limites observados

| Atributo | Q1 | Q2 | Q3 | Limite inferior 1,5 IQR | Limite superior 1,5 IQR | Alertas | % dos observados |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Idade (anos) | 23 | 26 | 30 | 12,5 | 40,5 | 1.491 | 4,5996% |
| Renda anual, moeda não especificada | 38.542 | 55.000 | 79.218 | −22.472 | 140.232 | 1.478 | 4,5595% |
| Emprego (anos) | 2 | 4 | 7 | −5,5 | 14,5 | 852 | 2,7023% |
| Montante do empréstimo, moeda não especificada | 5.000 | 8.000 | 12.250 | −5.875 | 23.125 | 1.679 | 5,1795% |
| Juros, escala percentual | 7,90 | 10,99 | 13,47 | −0,455 | 21,825 | 6 | 0,0205% |
| Proporção empréstimo/renda | 0,09 | 0,15 | 0,23 | −0,12 | 0,44 | 650 | 2,0052% |
| Histórico de crédito (anos) | 3 | 4 | 8 | −4,5 | 15,5 | 1.139 | 3,5137% |

Considerando sobreposições, 5.538 registros têm pelo menos um alerta 1,5 IQR:
**17,0842% da base**. Com 3 IQR, são 887 registros (2,7363%). A soma dos alertas
por coluna não é uma contagem de pessoas nem de registros distintos.

O limite de idade 40,5 mostra por que o corte automático seria inadequado:
um cliente acima dessa idade pode ser perfeitamente válido. O mesmo cuidado
vale para mais de 14,5 anos de emprego ou 15,5 anos de histórico.

## 3. Extremos e alertas de domínio

O describe completo, incluindo desvio-padrão e percentis 1/5/95/99, está no notebook.
Alguns pontos relevantes:

- idade: mínimo 20, mediana 26, percentil 99 igual a 50 e máximo 144;
- renda anual: média 66.091,6408, mediana 55.000, percentil 99 igual a 225.000
  e máximo 6.000.000, sem atribuição de moeda;
- emprego: mediana 4, percentil 99 igual a 18 e máximo 123;
- montante: mediana 8.000 e máximo 35.000;
- juros: mediana 10,99, percentil 99 igual a 18,62 e máximo 23,22;
- proporção: mediana 0,15 e máximo 0,83; histórico: mediana 4 e máximo 30.

As regras retomadas do EDA 1 identificaram sete registros distintos:

| Alerta | Quantidade | Posições na fonte original |
| --- | ---: | --- |
| Idade acima de 100 | 5 | 82, 184, 576, 748, 32298 |
| Emprego maior que idade | 2 | 1, 211 |

Os cinco casos têm idades 123 ou 144. Os dois casos de emprego têm duração 123
para idades 22 e 21. Não há sobreposição entre essas duas regras, mas todos os
sete também recebem algum alerta estatístico.

Não foram encontrados valores não positivos de idade/renda/montante, emprego
ou histórico negativos, juros negativos, histórico maior que idade, ou proporção
fora de [0,1], conforme as regras examinadas. A faixa da proporção é um alerta
herdado do EDA 1, não um limite universal de contratos.

O registro na posição 32298 reúne idade 144 e renda 6.000.000. Isso exige
investigação do registro, mas não permite concluir que todos os seus atributos
estão errados ou adivinhar uma idade/renda correta. Os 4.086 tempos de emprego
iguais a zero são observações distintas dos NULLs, não invalidados neste diagnóstico.

## 4. Boxplots e correlações

O notebook apresenta boxplots separados por atributo, evitando colocar unidades
incompatíveis no mesmo eixo. O zoom apenas limita o eixo; as estatísticas e os
bigodes continuam usando todos os observados.

Pearson e Spearman são calculados nos pares válidos, com denominadores explícitos.
Categorias e metadados não recebem códigos arbitrários para entrar na matriz.
Correlações não demonstram causalidade nem o desempenho de um modelo multivariado.

Na sensibilidade que apenas desconsidera os sete registros de domínio em uma
cópia na memória:

| Relação | Pearson com todos | Pearson sem os 7 alertas | Spearman com todos | Spearman sem os 7 alertas |
| --- | ---: | ---: | ---: | ---: |
| Renda × idade | 0,17329 | 0,14049 | 0,14469 | 0,14448 |
| Renda × montante | 0,26595 | 0,31673 | 0,40600 | 0,40611 |
| Emprego × idade | 0,16300 | 0,17248 | 0,10705 | 0,10718 |

As alterações mostram influência de registros nas relações lineares; não validam
sua exclusão nem provam qual campo está incorreto. A estabilidade de Spearman
nesses exemplos também não garante robustez para qualquer problema.

A matriz inclui o alvo para exploração; Pearson juros–alvo é 0,33585 e
proporção–alvo é 0,37970. Não escolher tratamentos pelo aumento de correlação
com o alvo. A proporção tem relação matemática com renda e montante, exigindo
cuidado na interpretação. Disponibilidade no instante da previsão continua
condição para usar juros, classificação ou histórico no modelo.

## 5. Impacto hipotético de exclusão

| Cenário diagnóstico | Registros restantes | Removidos | % removido | Inadimplência |
| --- | ---: | ---: | ---: | ---: |
| Base completa | 32.416 | 0 | 0% | 21,86883% |
| Sem os alertas de domínio | 32.409 | 7 | 0,02159% | 21,87047% |
| Sem qualquer alerta 1,5 IQR | 26.878 | 5.538 | 17,08416% | 20,83116% |

O corte estatístico combinado reduziria bastante a base e mudaria seu perfil.
Não é uma proposta de exclusão. As medianas de emprego e juros permanecem 4 e
10,99 nesses cenários; isso não torna intercambiáveis as distribuições ou os grupos.
Não se deve otimizar limpeza para obter determinada taxa de inadimplência.

## 6. Indicadores BCB no tempo

Os quartis e limites são calculados por série, sobre os 72 meses de janeiro/2020
a dezembro/2025, como descrição retrospectiva. Não há cruzamento com contratos.

| Série | Q1 | Q2 | Q3 | Alertas 1,5 IQR |
| --- | ---: | ---: | ---: | ---: |
| 433 — IPCA mensal | 0,2375 | 0,425 | 0,715 | 2 |
| 4390 — Selic acumulada no mês | 0,375 | 0,9 | 1,035 | 0 |
| 21082 — Inadimplência da carteira total | 2,6375 | 3,255 | 3,4325 | 0 |

Os alertas do IPCA são março e julho de 2022. O gráfico mostra as competências
no contexto da série; não foi feita atribuição causal aos movimentos. Uma variação
mensal negativa não é invalidada por si só. Qualquer tratamento exigiria verificar
a série e seus metadados, sem eliminar automaticamente eventos econômicos legítimos.
Em modelagem temporal, os limites aprendidos não poderão usar observações futuras.

## 7. Alternativas para decisão

- **Idade 123/144:** investigar e avaliar invalidação do campo ou segregação do
  registro com justificativa e rastreabilidade. Não inventar correção, como 144 → 44.
- **Emprego 123 maior que idade:** investigar qual campo é inconsistente;
  avaliar invalidação do tempo e indicador de qualidade, sem substituir automaticamente.
- **Renda e outros extremos plausíveis:** preservar como hipótese inicial;
  comparar transformação, modelos robustos ou limitação somente se houver
  justificativa e validação, sem usar IQR como prova de erro.
- **Pontos macroeconômicos extremos:** preservar enquanto se verifica contexto
  e metadados; não aplicar regras de crédito a séries de unidades/significados diferentes.

Ordem a avaliar ao implementar regras: domínio → rechecagem de igualdades e NULLs
→ deduplicação/linhagem → recálculo da imputação descritiva. Se um campo for
invalidado, o novo NULL e seu motivo precisam ser distinguíveis da ausência original.
No ML, qualquer limite ou transformação aprendida deve ser ajustado só no treino.

**Resultado:** notebook executado e validado, cinco figuras inspecionadas, sete
atributos numéricos analisados e três séries BCB examinadas separadamente. Os dados
e modelos das camadas permanecem preservados; a escolha de tratamentos fica pendente.

## 8. Regra adotada — idade máxima de 122 anos

**Decisão:** retirar da base de consumo registros com `idade_anos > 122`.
O [Guinness World Records](https://www.guinnessworldrecords.com/world-records/oldest-person-female-)
registra Jeanne Louise Calment com 122 anos e 164 dias como maior idade humana
plenamente autenticada. O projeto usa 122 anos completos como limite operacional
de plausibilidade; o recorde não é prova de um limite biológico absoluto.
A referência é o recorde histórico, sem depender de quem detém o título de pessoa viva.

O filtro preserva idades até 122, inclusive, e não exclui apenas por idade acima
do limite estatístico de 40,5 anos. NULLs não são rejeitados por esta regra:
ausência de idade exigirá política própria. Não houve correção de valores por suposição.

A implementação cria duas views a partir dos observados deduplicados:

- `silver.credito_validado`: linhas elegíveis para consumo e para a imputação descritiva.
- `silver.credito_rejeitado_qualidade`: linhas rejeitadas, com
  `_motivo_rejeicao = 'idade_acima_122'`, atributos originais e linhagem.

Foram rejeitados cinco registros: posições 82, 184 e 32298 (idade 144),
e 576 e 748 (idade 123). A base de consumo passa de 32.416 para **32.411 linhas**.
A idade máxima observada restante é 94. A Bronze, a view tipada e a representação
deduplicada de diagnóstico continuam preservadas.

As medianas são recalculadas depois do filtro: 4 anos e 10,99%, sem alteração.
Os preenchimentos são 887 para emprego e 3.094 para juros. A redução de um
preenchimento de juros ocorre porque a posição 748 tinha taxa ausente.

O filtro elimina linhas inteiras, sem alterar atributos e sem criar novas
igualdades, portanto é aplicado após a deduplicação. A Fase 9 do notebook
reconcilia elegíveis e rejeitados com a origem. Foram conferidas as fronteiras
121/122/123/144 e NULL, a preservação dos valores e a cobertura dos cinco rejeitados.
As fases anteriores conservam o diagnóstico antes dessa regra.

## 9. Próximo atributo — tempo de emprego

Na base elegível após a regra de idade:

| Medida | Valor |
| --- | ---: |
| Observados | 31.524 |
| Ausentes | 887 |
| Mínimo | 0 anos |
| Q1 | 2 anos |
| Q2 / mediana | 4 anos |
| Q3 | 7 anos |
| Percentil 99 | 18 anos |
| Máximo | 123 anos |
| Limite superior 1,5 IQR | 14,5 anos |
| Registros acima desse limite | 852 |

Dos extremos, dois registros violam a relação tempo de emprego ≤ idade:
posição 1 tem idade 22 e emprego 123; posição 211 tem idade 21 e emprego 123.
Os demais valores acima de 14,5 não são invalidados apenas pelo boxplot.

**Alternativas avaliadas antes da decisão da seção 10:** invalidar somente o tempo inconsistente, segregar
os dois registros ou preservá-los com alerta. Qualquer novo NULL deverá guardar
seu motivo e ser considerado no recálculo da imputação. A regra de emprego
não foi aplicada nesta decisão de idade.

## 10. Regra adotada — tempo de emprego maior que a idade

**Decisão:** retirar do consumo os registros cujo `tempo_emprego_anos > idade_anos`,
preservando-os para auditoria. Foram considerados a inconsistência entre os campos
e o impacto restrito a dois registros. O limite estatístico de 14,5 anos não é
usado como corte de validade: durações altas que respeitem a idade permanecem.

Os dois casos são a posição 1 (idade 22, emprego 123) e a posição 211 (idade 21,
emprego 123). O motivo é `tempo_emprego_maior_idade` na view de rejeitados.
Não houve tentativa de adivinhar a duração correta ou mudar a idade.

| Representação | Registros |
| --- | ---: |
| Deduplicada antes das regras de domínio | 32.416 |
| Consumo validado após idade e emprego | 32.409 |
| Rejeitados por idade acima de 122 | 5 |
| Rejeitados por emprego maior que idade | 2 |

Nesta fonte não há sobreposição entre os dois motivos. A implementação registra
todos os motivos separados por ponto e vírgula se uma linha violar ambas as regras
em outra versão, sem duplicar o registro rejeitado.

Ausência em emprego ou idade não implica violação dessa relação. Igualdade entre
emprego e idade não é rejeitada por esta regra específica; um critério adicional
exigiria definição própria. O maior tempo de emprego observado restante é 41 anos.
As ausências continuam 887 em emprego e 3.094 em juros; a imputação descritiva
permanece com medianas 4 e 10,99, calculadas sobre os elegíveis.

A Fase 9 do notebook reconcilia os sete rejeitados e os 32.409 elegíveis com os
32.416 representantes originais. Foram conferidos fronteiras de igualdade/excesso,
NULLs e sobreposição de motivos. A Bronze e as representações de diagnóstico
permanecem preservadas. Os demais atributos aguardam definição de tratamento.

## 11. Renda anual — verificação e preservação

A renda máxima inicial, 6.000.000 na posição 32298, pertence ao registro com
idade 144 já rejeitado pela regra de idade. Não foi definida regra adicional
de corte, correção ou transformação para renda anual. A renda não é um motivo
de rejeição nesse registro.

Os demais valores, inclusive altos, são preservados. O máximo restante é
2.039.784, sem moeda especificada. A ausência de tratamento adicional não
significa que todos os extremos desapareceram ou que foram comprovados como
corretos; registra a decisão de preservar os valores observados nesse atributo.
A Fase 10 do notebook documenta essa verificação.

## 12. Atributo em avaliação — valor do empréstimo

Após idade e emprego, a base validada contém 32.409 registros. A Fase 11 do
notebook analisa `valor_emprestimo` isoladamente, sem novo tratamento.

| Medida | Valor na unidade monetária não especificada |
| --- | ---: |
| Observados | 32.409 |
| Ausentes / não positivos | 0 / 0 |
| Mínimo | 500 |
| Média | 9.592,4867 |
| Desvio-padrão | 6.320,8851 |
| Q1 | 5.000 |
| Q2 / mediana | 8.000 |
| Q3 | 12.250 |
| Percentil 95 | 24.000 |
| Percentil 99 | 29.792 |
| Máximo | 35.000 |
| Limite superior 1,5 IQR | 23.125 |
| Valores acima do limite | 1.678 (5,1776%) |

São 183 registros no máximo observado de 35.000. Valores redondos são frequentes,
mas o arquivo não documenta um teto contratual. O campo representa montante;
não equivale a parcela ou saldo devedor. Nenhum limite brasileiro foi presumido.

Os gráficos incluem boxplot completo, zoom nos mesmos dados, histograma e
correlações com os demais atributos numéricos, com pares válidos explícitos.
Pearson com renda é 0,31673 e Spearman é 0,40611. Com a proporção empréstimo/renda,
são 0,57263 e 0,65393, relação que inclui dependência matemática entre campos.
Com o alvo, são 0,10560 e 0,08442, sem inferência causal ou de ganho preditivo.

| Grupo descritivo | Registros | Renda anual mediana | Proporção mediana | Inadimplência |
| --- | ---: | ---: | ---: | ---: |
| Acima do limite estatístico | 1.678 | 97.000 | 0,27 | 36,1740% |
| Dentro dos limites | 30.731 | 54.000 | 0,14 | 21,0895% |

Excluir montantes altos alteraria um grupo com maior frequência de inadimplência.
Isso não demonstra erro de dado nem constitui critério para excluir ou preservar
por conveniência do alvo. A proposta técnica para discussão é preservar os valores
observados enquanto não houver evidência adicional de erro ou limite contratual.
Transformações para ML exigem validação separada e ajuste somente no treino.

**Decisão do montante:** preservar os valores observados, inclusive os 1.678
acima do limite estatístico. Não há evidência suficiente para corte, correção,
arredondamento, limitação por IQR ou transformação de `valor_emprestimo` na Silver.
As duas figuras adicionais foram inspecionadas; os modelos não foram alterados.

## 13. Atributo em avaliação — taxa de juros

A Fase 12 do notebook registra a decisão do montante e examina os juros
observados da base validada, sem usar os valores preenchidos na distribuição.
A periodicidade da taxa continua não confirmada: os valores não são rotulados
como mensais ou anuais.

| Medida | Valor |
| --- | ---: |
| Registros elegíveis | 32.409 |
| Juros observados | 29.315 |
| Ausentes | 3.094 |
| Negativos / zeros | 0 / 0 |
| Mínimo | 5,42% |
| Média | 11,0171% |
| Q1 | 7,90% |
| Q2 / mediana | 10,99% |
| Q3 | 13,47% |
| Percentil 99 | 18,62% |
| Máximo | 23,22% |
| Limite superior 1,5 IQR | 21,825% |
| Alertas globais | 6 (0,02047% dos observados) |

Os seis alertas são:

| Posição na fonte | Taxa | Classe |
| --- | ---: | --- |
| 6450 | 22,11% | G |
| 13500 | 22,11% | G |
| 18830 | 22,06% | F |
| 27426 | 22,11% | G |
| 27852 | 22,48% | G |
| 29278 | 23,22% | G |

### Contexto por classificação

| Classe | Juros observados | Mediana | Mínimo | Máximo | Alertas pelo limite da própria classe |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 9.712 | 7,49% | 5,42% | 9,63% | 0 |
| B | 9.335 | 10,99% | 6,00% | 12,69% | 5 |
| C | 5.807 | 13,48% | 6,00% | 16,11% | 323 |
| D | 3.308 | 15,31% | 6,00% | 18,49% | 112 |
| E | 880 | 16,82% | 6,00% | 20,69% | 7 |
| F | 214 | 18,535% | 15,01% | 22,06% | 28 |
| G | 59 | 20,16% | 17,34% | 23,22% | 3 |

O limite global mistura distribuições diferentes. O recorte por classe também
produz alertas, inclusive em taxas baixas de algumas classes. Isso requer
contexto de contrato, versão, prazo e política de precificação antes de concluir
que uma combinação está errada. Não foram criadas regras de rejeição por classe
ou pelo IQR. A classe G tem somente 59 taxas observadas, limitando generalizações.

Os gráficos incluem boxplot global, histograma, boxplots por classificação e
mapa Pearson/Spearman com os outros campos numéricos, acompanhado dos denominadores.
Com o alvo, Pearson é 0,33581 e Spearman é 0,32084. As associações não comprovam
causalidade, erro de dado ou ganho de um modelo. Disponibilidade da taxa na data
da previsão continua condição para a seleção de features.

**Proposta para discussão:** preservar as taxas observadas e manter os seis casos
como alertas documentados enquanto não houver evidência verificável de erro.
Não substituir taxas altas por mediana somente por serem extremas. O preenchimento
descritivo das 3.094 ausências continua separado dos observados; seu valor é 10,99%.

**Decisão dos extremos de juros:** preservar as taxas observadas, inclusive os
seis alertas globais, sem corte, exclusão, arredondamento ou substituição por
mediana. O preenchimento das ausências continua separado dos valores observados.

## 14. Atributo em avaliação — proporção empréstimo/renda

A Fase 13 do notebook examina `emprestimo_renda_proporcao` nos 32.409 elegíveis,
com describe, quartis, boxplot, histograma, correlações e verificação aritmética.
Os valores são proporções: 0,15 equivale a 15%. O conceito não é prestação mensal
sobre renda mensal; não aplicar limites desse outro conceito ao campo.

| Medida | Proporção |
| --- | ---: |
| Observados | 32.409 |
| Ausentes | 0 |
| Zeros | 8 |
| Negativos / acima de 1 | 0 / 0 |
| Mínimo | 0 |
| Média | 0,170248 |
| Q1 | 0,09 |
| Q2 / mediana | 0,15 |
| Q3 | 0,23 |
| Percentil 99 | 0,50 |
| Máximo | 0,83 |
| Limite superior 1,5 IQR | 0,44 |
| Alertas IQR | 649 (2,0025% da base) |

### Verificação contra montante/renda anual

A descrição da fonte não estabelece formalmente a fórmula. Foi testada a
hipótese de razão simples `valor_emprestimo / renda_anual`, com tolerância
absoluta de 0,005: meia unidade da segunda casa decimal, ou 0,5 ponto percentual.
A classificação usa Decimal e a comparação multiplicada pela renda positiva,
evitando falsos alertas de ponto flutuante no limite.

| Resultado da hipótese aritmética | Registros |
| --- | ---: |
| Compatíveis com arredondamento de duas casas | 31.981 |
| Diferença acima da tolerância | 428 (1,3206%) |

Nos 428 casos, a proporção informada é menor que a calculada. Apenas quatro
desses casos também estão entre os 649 alertas IQR. Portanto, coerência
aritmética e valor extremo são investigações distintas.

Exemplos das maiores divergências:

| Posição na fonte | Montante | Renda anual | Informada | Razão calculada |
| --- | ---: | ---: | ---: | ---: |
| 5 | 35.000 | 54.400 | 0,55 | 0,643382 |
| 11874 | 35.000 | 60.350 | 0,49 | 0,579950 |
| 11254 | 30.000 | 56.403 | 0,45 | 0,531887 |
| 13006 | 35.000 | 63.750 | 0,47 | 0,549020 |
| 24151 | 27.050 | 54.400 | 0,42 | 0,497243 |

Na posição 5, isso representa 55% informados versus aproximadamente 64,34%
calculados. Não é explicável apenas pelo arredondamento de duas casas da razão
simples. Ainda não comprova qual campo está incorreto ou que a fórmula testada
seja a definição original: não houve substituição automática por valor calculado.

Os oito zeros são compatíveis com razões positivas pequenas arredondadas para
0,00. Eles não representam ausência e não devem ser transformados em NULL apenas
por valerem zero. O notebook mostra suas rendas, montantes e posições de origem.

### Relações e implicações para a decisão

Pearson com montante é 0,57263 e com renda é −0,29477; Spearman é 0,65393 e
−0,36711. Há dependência matemática entre os conceitos; isso não demonstra
causalidade. Com o alvo, Pearson é 0,37958 e Spearman é 0,31647.

Os 649 alertas IQR têm montante mediano 16.750, renda anual mediana 32.500 e
inadimplência 74,5763%. Os demais têm montante mediano 8.000, renda mediana 56.000
e inadimplência 20,7935%. Esses perfis não são fundamento para remover grupos
por conveniência da distribuição do alvo. Não presumir que alto risco é erro de dado.

**Proposta para decisão:** não excluir pelo IQR; preservar a coluna original.
Discutir uma variável derivada separada, com fórmula explícita e indicador de
divergência, caso o projeto adote a razão simples como feature. Isso permitiria
distinguir informação da fonte de cálculo do projeto, sem declarar corrigidos
os 428 casos sem comprovação da definição original.

**Decisão da proporção:** preservar a coluna original e acrescentar uma calculada
com fórmula explícita. Não excluir pelo IQR nem substituir os valores recebidos.
A implementação é documentada na seção 15.

## 15. Implementação — proporção calculada e indicador de divergência

Em `silver.credito_validado`, foram acrescentadas duas colunas, também expostas
em `silver.credito_imputado_analise`:

| Coluna | Tipo | Regra |
| --- | --- | --- |
| `emprestimo_renda_proporcao_calculada` | NUMERIC | `valor_emprestimo / renda_anual`, quando a renda é positiva; NULL quando não é possível calcular. |
| `_proporcao_renda_divergente` | BOOLEAN, admite NULL | Diferença absoluta acima de 0,005 entre original e razão simples; NULL se os componentes necessários estiverem ausentes ou a renda não for positiva. |

`emprestimo_renda_proporcao` permanece exatamente como recebido e tipado. A divisão
não recebe ROUND para duas casas nem multiplicação por 100. A tolerância define
somente o indicador de comparação; não altera o original ou o cálculo.

A comparação usa `abs(original * renda - montante) > 0.005 * renda`, nos casos
verificáveis. Isso evita classificar pela divisão arredondada. Diferença igual
à tolerância não é marcada. O indicador é técnico, não uma nova regra de rejeição
ou comprovação de erro no campo da fonte.

Resultado no snapshot: 32.409 razões calculadas, 428 indicadores verdadeiros,
31.981 falsos e nenhum indicador desconhecido. Os oito zeros originais permanecem
zero, com razões calculadas pequenas e positivas. A posição 5 conserva 0,55 na
original e apresenta 0,64338235294117647059 na calculada.

A Fase 14 do notebook confere preservação dos campos originais e da auditoria,
volume e propagação das novas colunas à view imputada. A implementação foi
verificada também com renda zero/negativa/ausente, montante e original ausentes,
fronteira exata da tolerância e zero original legítimo. Não houve exclusão de linhas.

A comparação de duplicatas continua usando os 12 campos originais: uma variável
derivada e um indicador técnico não redefinem a identidade dos registros.
Na seleção de features, a proporção calculada deverá ser avaliada quanto à
disponibilidade de renda/montante e redundância com seus componentes e a original.

## 16. Atributo em avaliação — duração do histórico de crédito

A Fase 15 do notebook examina `tempo_historico_credito_anos` na base validada
de 32.409 registros. O campo descreve duração do histórico; não é tempo de
emprego, prazo do empréstimo ou tempo desde a inadimplência. A interpretação
em anos é a adotada e documentada no projeto.

| Medida | Anos |
| --- | ---: |
| Observados | 32.409 |
| Ausentes / negativos / zeros | 0 / 0 / 0 |
| Histórico maior que idade | 0 |
| Mínimo | 2 |
| Média | 5,8112 |
| Desvio-padrão | 4,0579 |
| Q1 | 3 |
| Q2 / mediana | 4 |
| Q3 | 8 |
| Percentil 95 | 14 |
| Percentil 99 | 17 |
| Máximo | 30 |
| Limite superior 1,5 IQR | 15,5 |
| Alertas globais | 1.138 (3,5114% da base) |

Os gráficos mostram boxplot e histograma globais, dispersão histórico × idade,
boxplots por faixa etária e correlações com as demais variáveis numéricas.
Os denominadores dos pares válidos estão no notebook. O alvo não foi utilizado
para escolher limites ou decidir quais históricos preservar.

### Contexto das faixas etárias

| Idade | Registros | Histórico mínimo | Mediana | Máximo | Alertas globais | % da faixa |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 20–29 | 23.362 | 2 | 3 | 10 | 0 | 0% |
| 30–39 | 7.291 | 5 | 8 | 17 | 436 | 5,9800% |
| 40–49 | 1.421 | 11 | 14 | 17 | 407 | 28,6418% |
| 50 ou mais | 335 | 11 | 23 | 30 | 295 | 88,0597% |

O limite global reflete uma amostra concentrada em pessoas mais jovens. Excluir
todos os valores acima de 15,5 atingiria desproporcionalmente as faixas mais velhas.
Os exemplos com histórico de 30 anos aparecem em pessoas com pelo menos 51 anos,
sem violação da relação história ≤ idade nas verificações realizadas.
Isso não certifica a exatidão de cada valor. O padrão em faixas também pode refletir
seleção ou construção da base, não necessariamente a dinâmica de uma carteira real.

Pearson com idade é 0,87824 e Spearman é 0,80656. Essa associação contextualiza
as durações e exige avaliar redundância na modelagem; não é autorização para
excluir extremos ou remover o atributo da Silver. Com o alvo, as correlações
são −0,01644 e −0,02494, respectivamente. A relação isolada pequena não comprova
irrelevância em um modelo multivariado.

Os registros acima do IQR têm idade mediana 41 e histórico mediano 17, contra
26 e 4 nos demais. As inadimplências são 21,7047% e 21,8765%; esses resultados
são descritivos, sem evidência de que retirar um dos grupos melhore o modelo.
Não foi presumida uma idade mínima legal para começar o histórico: o país e a
definição operacional da fonte não estão suficientemente documentados.

**Decisão:** preservar os observados, inclusive acima do IQR, pois não foram
encontradas inconsistências nas verificações. A utilidade e redundância da feature
serão avaliadas posteriormente. Não será aplicado corte, limitação, correção ou
exclusão por histórico longo na Silver.
