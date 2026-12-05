# Diagnóstico do alvo e dos domínios categóricos

**Data de referência:** 05/12/2026. **Fonte:** `silver.credito_validado`, arquivo
`data/raw/credit_risk_dataset.csv`, SHA-256
`ce3c6d2167717bf1627d1c0c81cbccd28323cd4aa7b96d542599366d5ff6aac8`.

O [notebook de domínios](../notebooks/diagnostico_dominios_silver.ipynb) começa
pelo alvo binário. A consulta usa transação `REPEATABLE READ, READ ONLY`, confere
origem, volume e chave técnica e compara o alvo com a linha original da Bronze.

## 1. Status de inadimplência

| Código | Significado registrado na fonte | Registros | Percentual |
| --- | --- | ---: | ---: |
| 0 | Não inadimplente | 25.321 | 78,12953% |
| 1 | Inadimplente | 7.088 | 21,87047% |

Não há ausências, códigos fora de 0/1 ou diferenças em relação à Bronze para
os 32.409 elegíveis. O campo é um alvo registrado, não um score ou probabilidade.
Não foram presumidos dias de atraso, horizonte ou data de observação do evento,
que não estão definidos operacionalmente pelos dados disponíveis.

O notebook usa gráfico de frequência. Um contraexemplo mostra que Q1/Q2/Q3 e
IQR são zero nesse alvo: um filtro inadequado por IQR marcaria os 7.088 eventos
positivos. Isso não é uma regra de limpeza e nenhum rótulo foi removido.
O desbalanceamento não torna a classe minoritária inválida.

**Encaminhamento técnico:** preservar os códigos válidos; os testes de domínio
e ausência serão implementados na entrega de qualidade. O alvo não pode ser
preditor de si próprio ou usado para imputar entradas pré-evento. As categorias
de moradia, finalidade, classificação e histórico de inadimplência ainda serão
avaliadas individualmente antes de fechar a padronização dos valores.

## 2. Hipótese de experimento para ML — SMOTE somente no treino

A distribuição de aproximadamente 78%/22% motiva comparar estratégias; não
determina que balancear seja necessário ou que melhore o modelo. SMOTE foi
considerado como experimento, sem adoção definitiva ou reamostragem da Silver.

- Separar os conjuntos antes de aprender pré-processamento ou reamostrar.
- Em validação cruzada, executar reamostragem dentro da parte de treino de cada
  fold, por pipeline do imbalanced-learn; manter validação e teste na distribuição natural.
- Comparar baseline sem reamostragem, pesos de classe e reamostragem com métricas
  pertinentes, sem otimizar apenas acurácia ou recall isolado.
- Para preditores numéricos e categóricos, avaliar SMOTENC; não interpolar códigos
  arbitrários de categorias. Conferir também coerência das variáveis derivadas nos sintéticos.

Referências: [prevenção de vazamento na reamostragem](https://imbalanced-learn.org/stable/common_pitfalls.html)
e [SMOTENC para dados mistos](https://imbalanced-learn.org/stable/references/generated/imblearn.over_sampling.SMOTENC.html).
Não foram instaladas dependências de balanceamento, treinados modelos ou gerados
registros sintéticos nesta investigação.

## 3. Situação de moradia

As seções 4 e 5 do notebook investigam `situacao_moradia` nos 32.409 elegíveis.
Foram conferidos domínio, ausências/vazios, espaços/caixa e preservação em relação
à coluna `person_home_ownership` da Bronze. Não foram encontradas diferenças,
ausências, variantes de escrita ou códigos fora dos quatro observados.

| Categoria original | Registros | % da base | Tradução proposta |
| --- | ---: | ---: | --- |
| RENT | 16.374 | 50,5230% | `aluguel` |
| MORTGAGE | 13.366 | 41,2416% | `imovel_com_hipoteca` |
| OWN | 2.563 | 7,9083% | `imovel_proprio` |
| OTHER | 106 | 0,3271% | `outra_situacao` |

O campo é nominal; não há ordem ou distância natural para interpretar um código
1/2/3/4 como escala quantitativa. O diagnóstico usa frequências e cruzamento
descritivo com o alvo, sem boxplot/IQR ou correlação por códigos arbitrários.

### Significado e cautelas de tradução

- RENT corresponde à categoria de moradia alugada.
- MORTGAGE é a categoria associada a hipoteca. A tradução não afirma equivalência
  com uma modalidade brasileira específica ou descreve todas as obrigações do imóvel.
- OWN é a categoria de propriedade; não inferir ausência de outras dívidas.
- OTHER é uma categoria explícita da fonte, distinta de informação ausente.
  Seu conteúdo não é detalhado; não presumir o arranjo de moradia das pessoas.

As traduções são propostas de dicionário e rótulos dos gráficos; não foram
aplicadas aos valores das tabelas ou views. Uma aplicação posterior deve manter
correspondência com o original e tratar códigos novos de forma explícita.

### Perfis e cruzamento com o alvo

| Categoria | Inadimplentes / registros | Inadimplência | Renda anual mediana | Montante mediano |
| --- | --- | ---: | ---: | ---: |
| RENT | 5.176 / 16.374 | 31,6111% | 48.000 | 7.500 |
| MORTGAGE | 1.687 / 13.366 | 12,6216% | 69.000 | 9.200 |
| OWN | 192 / 2.563 | 7,4912% | 47.000 | 7.500 |
| OTHER | 33 / 106 | 31,1321% | 59.500 | 10.000 |

Renda e montante permanecem sem moeda atribuída. As taxas têm o total da própria
categoria como denominador; não demonstram efeito causal da moradia. O grupo
OTHER é muito menor, portanto sua frequência de inadimplência não deve ser
interpretada como uma estimativa igualmente estável à dos grupos maiores.

O notebook também mostra idade mediana e ausências de emprego/juros por grupo.
OWN tem 6,7109% de emprego ausente; OTHER tem 12,2642% de juros ausentes.
Essas diferenças são descritivas e não justificam exclusão ou preenchimento pelo alvo.

**Decisão de preservação:** manter os quatro grupos, inclusive OTHER. Categoria
rara não é duplicata ou erro automático; não agrupar OTHER com NULL, nem substituí-la
pela moda. A aplicação do dicionário em português ainda não foi definida.
Não houve tradução, agrupamento ou exclusão.
O notebook foi executado e o gráfico de frequências/taxas foi inspecionado.

## 4. Finalidade do empréstimo

As seções 6 e 7 do notebook investigam `finalidade_emprestimo`, comparando com
`loan_intent` na linha original da Bronze. Nos 32.409 elegíveis, não há ausências,
vazios, códigos inesperados, diferenças de caixa/espaços ou alteração da fonte.
Foram observadas seis categorias nominais:

| Código original | Registros | % da base | Rótulo proposto |
| --- | ---: | ---: | --- |
| EDUCATION | 6.409 | 19,7754% | `educacao` |
| MEDICAL | 6.042 | 18,6430% | `despesas_medicas` |
| VENTURE | 5.679 | 17,5229% | `empreendimento` |
| PERSONAL | 5.496 | 16,9583% | `pessoal` |
| DEBTCONSOLIDATION | 5.189 | 16,0110% | `consolidacao_dividas` |
| HOMEIMPROVEMENT | 3.594 | 11,0895% | `melhoria_imovel` |

Os percentuais apresentados têm arredondamento. Os rótulos são propostas de
tradução, sem aplicação ao banco. A finalidade registrada não comprova o uso
efetivo do dinheiro. VENTURE não é reinterpretado como uma modalidade específica
de investimento ou financiamento empresarial; o país não é presumido.

### Distribuição do alvo e perfis

| Categoria | Inadimplentes / registros | Inadimplência | Renda anual mediana | Montante mediano |
| --- | --- | ---: | ---: | ---: |
| EDUCATION | 1.106 / 6.409 | 17,2570% | 55.000 | 8.000 |
| MEDICAL | 1.617 / 6.042 | 26,7627% | 50.000 | 8.000 |
| VENTURE | 844 / 5.679 | 14,8618% | 55.000 | 8.000 |
| PERSONAL | 1.093 / 5.496 | 19,8872% | 55.000 | 8.000 |
| DEBTCONSOLIDATION | 1.488 / 5.189 | 28,6760% | 55.000 | 8.000 |
| HOMEIMPROVEMENT | 940 / 3.594 | 26,1547% | 64.000 | 9.000 |

Renda e montante permanecem sem moeda atribuída. O notebook também mostra idade
mediana e ausências de emprego/juros por finalidade. As taxas usam o total da
categoria como denominador, não comprovam causalidade e não são motivo para
excluir uma finalidade com inadimplência mais alta.

Não há ordem numérica natural entre as seis categorias. Não foram aplicados
IQR, boxplot ou correlação baseada em códigos 1/2/3 para decidir sua validade.
O gráfico mostra frequência e inadimplência observadas, com os denominadores.

**Decisão da finalidade:** preservar as seis categorias, sem agrupar ou excluir.
A aplicação do dicionário de tradução ainda não foi definida. Novos códigos e
ausências futuras deverão receber tratamento explícito, sem conversão silenciosa
para uma finalidade existente. Nenhum valor foi alterado.

## 5. Classificação do empréstimo

As seções 8 e 9 do notebook analisam `classificacao_emprestimo`, comparando com
`loan_grade` na Bronze. Foram encontrados somente A/B/C/D/E/F/G nos 32.409
elegíveis, sem ausência, grafia divergente ou diferença da fonte.

Essa classificação já existe no dataset; não é o alvo `status_inadimplencia`
nem um resultado do modelo que será desenvolvido. Os códigos são preservados
como letras, sem tradução para “aprovado”, “baixo risco” ou outra regra inventada.

| Classe | Registros | % da base | Inadimplentes | Inadimplência observada | Juros medianos observados |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 10.702 | 33,0217% | 1.066 | 9,9608% | 7,49% |
| B | 10.384 | 32,0405% | 1.695 | 16,3232% | 10,99% |
| C | 6.436 | 19,8587% | 1.336 | 20,7582% | 13,48% |
| D | 3.619 | 11,1667% | 2.137 | 59,0495% | 15,31% |
| E | 963 | 2,9714% | 621 | 64,4860% | 16,82% |
| F | 241 | 0,7436% | 170 | 70,5394% | 18,535% |
| G | 64 | 0,1975% | 63 | 98,4375% | 20,16% |

Os juros usam somente os observados, sem os preenchimentos por mediana. O valor
18,535% é uma mediana de grupo, não uma taxa contratual criada. A periodicidade
dos juros continua não confirmada.

### Interpretação e cuidados

- F e G são classes menos frequentes, não registros inválidos por raridade.
- As distribuições mostram associação entre classificação, juros e resultado.
  Não comprovam causalidade, regra de aprovação ou uma tabela de preços contratual.
- G contém 63 inadimplentes em 64 registros; isso descreve essa amostra pequena,
  não uma probabilidade universal para futuros clientes da classe.
- A ordenação visual A–G não estabelece distância igual entre classes.
  Não converter para 1–7 por conveniência ou aplicar IQR aos códigos.
- O método e o instante de atribuição não estão documentados suficientemente.
  Confirmar disponibilidade antes de usar a classificação como preditor; uma
  decisão já tomada ou informação posterior pode causar vazamento.

O notebook mostra frequência, inadimplência com denominadores, boxplots de juros
e perfis de idade/renda/montante. Não houve treinamento, agrupamento, tradução
ou exclusão de classes. Nenhuma regra de consistência entre classe e juros foi
inventada a partir dos gráficos.

**Decisão de preservação:** manter as sete letras, sem agrupar classes raras
ou atribuir rótulos de aprovação/risco do projeto. Codificação e elegibilidade
para ML serão avaliadas posteriormente.

## 6. Histórico de inadimplência

As seções 10 e 11 do notebook conferem `historico_inadimplencia` em relação
à coluna `cb_person_default_on_file` da Bronze. Foram encontrados apenas Y/N
nos 32.409 elegíveis, sem ausência, código inesperado, variante de caixa/espaços
ou diferença da fonte.

| Código | Interpretação no campo | Registros | % da base | Tradução proposta |
| --- | --- | ---: | ---: | --- |
| N | Não há inadimplência histórica indicada | 26.680 | 82,3228% | `nao` |
| Y | Há inadimplência histórica indicada | 5.729 | 17,6772% | `sim` |

Não confundir o indicador com duração do histórico de crédito ou com o alvo
de inadimplência do empréstimo avaliado. A tradução é proposta, sem aplicação
ao banco. Ausência futura não será convertida automaticamente em N.

### Cruzamento com o alvo

| Histórico | Alvo 0 | Alvo 1 | Inadimplência dentro do grupo |
| --- | ---: | ---: | ---: |
| N | 21.761 | 4.919 | 18,4370% |
| Y | 3.560 | 2.169 | 37,8600% |

As combinações Y/0 e N/1 não são, por si só, contradições. O resultado de um
empréstimo não precisa ser igual ao indicador histórico. Não foi adotada uma
regra para substituir um campo pelo outro, escolher rótulos ou excluir combinações.
A associação é descritiva, sem demonstração causal ou de ausência de vazamento.

Os grupos têm idade mediana 26 e duração mediana do histórico de crédito 4 anos.
As rendas anuais medianas são 55.200 em N e 54.000 em Y; montantes medianos
8.000 e 8.400, sem moeda atribuída. Juros medianos observados são 10,36% e 14,26%,
com periodicidade não confirmada. Os perfis não controlam confundidores.

### Preservação e elegibilidade são decisões distintas

**Decisão de domínio:** preservar Y e N separados, sem exclusão,
agrupamento ou imputação; definir o dicionário antes da tradução. A verificação
não encontrou valores a corrigir.

**Elegibilidade no ML:** confirmar quando o indicador foi atualizado, quais
eventos incorpora e se estava disponível antes da previsão. O nome “histórico”
não comprova que ele antecede o evento do alvo. Na ausência de confirmação,
mantê-lo como candidato sujeito a restrição, não como preditor já autorizado.
Não inventar datas contratuais ou usar o próprio alvo para preencher esse campo.

O notebook contém gráfico de frequências, cruzamento com o alvo, percentuais
dentro dos grupos e perfis. Foi executado sem erros e a figura foi inspecionada.
Nenhuma categoria, rótulo ou linha foi alterada. A preservação do indicador
histórico foi definida; o uso no ML permanece sujeito à verificação temporal.

### Desbalanceamento do indicador histórico

Foram registrados 82,3228% N e 17,6772% Y. Essa distribuição é de uma variável
explicativa candidata e é distinta dos 78,12953%/21,87047% do alvo. A predominância
de N não justifica converter Y em N, excluir linhas ou sintetizar uma frequência
uniforme na Silver. A hipótese de SMOTE/SMOTENC discutida para o ML refere-se
ao alvo `status_inadimplencia`, exclusivamente no treino e dentro dos folds,
não a equilibrar separadamente cada preditor categórico. Não houve reamostragem.

Com esse diagnóstico, os 12 campos originais foram inspecionados individualmente.
Isso não conclui traduções, testes automatizados, enriquecimento macroeconômico
ou o EDA 2 completo; essas entregas continuam separadas da revisão de domínios.

## 7. Continuação na base macroeconômica — código da série

Após a revisão dos 12 campos originais de crédito, o diagnóstico segue para
`silver.macro_mensal`. As seções 12 e 13 do notebook conferem `codigo_serie`
em uma única coleta de três arquivos, selecionada pelo checksum do manifesto.
Não foi realizada nova chamada à API.

| Código | Descrição utilizada pelo coletor do projeto | Unidade | Observações |
| --- | --- | --- | ---: |
| 433 | IPCA — variação mensal | % | 72 |
| 4390 | Selic acumulada no mês | % a.m. | 72 |
| 21082 | Inadimplência da carteira de crédito — total | % | 72 |

São 216 observações, sem código ausente, inesperado ou diferença semântica
em relação à Bronze após a conversão para inteiro. Não há colisão de chave
técnica no recorte. Os checksums e arquivos selecionados estão na saída do notebook.
O catálogo de descrições é importado do coletor, sem duplicar ou redefinir seus códigos.

O código é um identificador, sem interpretação de magnitude, risco ou distância.
Não aplicar IQR nem balanceamento ao código. A série 21082 inclui recursos livres
e direcionados e não deve ser rotulada como exclusiva de recursos livres.
Igual quantidade de registros não comprova cobertura mensal completa ou validade
de valores: datas e medidas exigem verificações próprias.

**Encaminhamento:** preservar os três identificadores e manter seus significados
e unidades. Nenhum código foi alterado. O próximo campo a examinar é
`data_referencia`, separando competência de coleta/publicação e verificando
periodicidade, lacunas e chaves dentro de cada coleta.

## 8. Data de referência dos indicadores BCB

As seções 14 e 15 do notebook investigam `data_referencia` em uma única coleta,
com consulta somente leitura. A data DATE na Silver é comparada com a string
DD/MM/AAAA da mesma observação na Bronze, pela chave técnica de origem.

| Série | Observações | Primeira referência | Última referência | Competências distintas | Lacunas | Repetições por série/mês |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| 433 | 72 | 2020-01-01 | 2025-12-01 | 72 | 0 | 0 |
| 4390 | 72 | 2020-01-01 | 2025-12-01 | 72 | 0 | 0 |
| 21082 | 72 | 2020-01-01 | 2025-12-01 | 72 | 0 | 0 |

O manifesto solicita o intervalo 2020-01-01 a 2025-12-31, que abrange 72 meses.
As três séries estão presentes em todos eles. Não foram encontradas:

- datas ausentes na Bronze ou na Silver;
- formato bruto fora de DD/MM/AAAA ou falha de conversão;
- diferenças entre a data convertida da Bronze e a data da Silver;
- observações fora do intervalo solicitado;
- referências posteriores à data da coleta;
- duplicatas de série + data ou de série + competência;
- competências extras ou faltantes no intervalo solicitado.

As datas estão em ordem crescente na fonte e todas as 216 observações usam o
dia 1 do mês. A regularidade foi conferida por competências, sem presumir meses
com exatamente 30 dias. Uma mesma referência em três séries diferentes é esperada
e não constitui duplicata. O mapa de cobertura foi gerado e inspecionado.

### Referência, coleta, ingestão e publicação

| Informação | Evidência da coleta analisada | Interpretação |
| --- | --- | --- |
| Referência | 2020-01 a 2025-12 | Competência mensal de cada indicador. |
| Coleta | 2026-11-28 17:48:34 UTC | Instante registrado no manifesto da extração. |
| Ingestão | 2026-11-29 11:52:28 UTC | Carimbo de carga na Bronze. |
| Publicação histórica | Não fornecida pelo recorte | Não pode ser deduzida dos outros carimbos. |

O primeiro dia representa a referência da competência; não comprova que o valor
já estivesse publicado naquele dia. A diferença entre coleta e ingestão descreve
o pipeline, não o atraso de divulgação do BCB. A cobertura completa refere-se
somente ao intervalo solicitado, não a uma atualização até a data atual.

**Encaminhamento técnico:** preservar as datas corretamente convertidas, sem
imputação, deslocamento para o fim do mês ou geração de observações artificiais.
Competência diagnóstica foi derivada apenas na memória; a coluna `ano_mes` não
foi criada no banco nesta investigação. Ausências em futuras coletas exigirão
examinar a janela solicitada e a disponibilidade antes de escolher um tratamento.

O uso temporal no ML ainda depende de publicação/revisões e das datas reais dos
contratos. A base de crédito não fornece as datas necessárias; não foi criado
JOIN, safra ou data contratual fictícia. O próximo campo macroeconômico a revisar
individualmente é `valor_indicador_percentual`, com regras específicas por série.

## 9. Confirmação de completude e duplicatas da base complementar

Na coleta de manifesto SHA-256
`699c9c4bbe7f6e06eff0dd7e9295bb465f0c54abe4f5b3be0672ff066374b947`,
foram reconferidas 216 observações, 72 por série, na janela janeiro/2020 a dezembro/2025.

| Verificação | Resultado |
| --- | ---: |
| Nulos em código, referência ou valor | 0 |
| Nulos nas quatro colunas de auditoria | 0 |
| Valores NUMERIC não finitos | 0 |
| Repetições exatas nos três campos de dados | 0 |
| Excedentes de série + data | 0 |
| Colisões de arquivo + checksum + posição | 0 |

As seções 16 e 17 do notebook registram a checagem por coleta. A mesma data
nas três séries não é duplicata. Novas coletas podem conter observações revisadas;
não foram misturadas para a análise e não são eliminadas globalmente.

Não há indicação de imputação ou deduplicação nesta coleta. A validade dos
valores e a disponibilidade histórica continuam critérios separados. Os intervalos
observados são −0,68 a 1,62 no IPCA, 0,13 a 1,28 na Selic e 2,16 a 4,24 na
inadimplência total, em suas respectivas escalas percentuais. Nenhum tratamento
ou atualização da coleta foi aplicado para essa confirmação.

## 10. Valores dos indicadores — análise por série

As seções 18 e 19 do notebook examinam `valor_indicador_percentual` por código,
sem misturar unidades ou populações. Os 216 valores NUMERIC da Silver correspondem
exatamente aos textos convertidos da Bronze, sem ausência, falha de conversão
ou valor não finito. Foram preservados arquivo, checksum e posição de origem.

| Série | Medida | Observados | Mínimo | Q1 | Q2 | Q3 | Máximo |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 433 | IPCA mensal (%) | 72 | −0,68 | 0,2375 | 0,425 | 0,715 | 1,62 |
| 4390 | Selic acumulada no mês (% a.m.) | 72 | 0,13 | 0,375 | 0,9 | 1,035 | 1,28 |
| 21082 | Inadimplência da carteira total (%) | 72 | 2,16 | 2,6375 | 3,255 | 3,4325 | 4,24 |

Quartis interpolados e medianas podem ter mais casas que as observações; não
representam aumento da precisão dos dados recebidos. O describe completo,
incluindo desvio-padrão e percentis 1/5/95/99, está no notebook.

### Extremos estatísticos e domínio

| Série | Limite inferior 1,5 IQR | Limite superior 1,5 IQR | Alertas | Negativos | Zeros |
| --- | ---: | ---: | ---: | ---: | ---: |
| IPCA | −0,47875 | 1,43125 | 2 | 8 | 0 |
| Selic | −0,615 | 2,025 | 0 | 0 | 0 |
| Inadimplência total | 1,445 | 4,625 | 0 | 0 | 0 |

Os dois alertas IQR do IPCA são março/2022 (1,62%, posição 27 do arquivo da série)
e julho/2022 (−0,68%, posição 31). A variação mensal negativa pode indicar queda
do índice; não é ausência nem erro por sinal. Não foi investigada uma explicação
causal para os movimentos econômicos. Os oito meses negativos não são removidos
por uma regra genérica de positividade.

Na Selic, a unidade mensal é preservada. Não houve multiplicação por 12,
anualização ou substituição por uma meta de política monetária. O limite IQR
inferior negativo é estatístico, não uma previsão ou regra de validade adotada.

Na inadimplência total, todos os valores observados estão em [0%,100%]. A série
inclui crédito livre e direcionado; não é uma probabilidade individual, nem uma
média diretamente comparável ao alvo do Kaggle sem compatibilidade de conceito,
população e período.

### Evolução no tempo e mudanças consecutivas

O gráfico apresenta boxplot e trajetória de cada série, com os alertas marcados.
As mudanças foram calculadas em pontos percentuais somente entre competências
consecutivas, sem confundir diferença de taxas com variação relativa em porcentagem.

Entre as maiores mudanças observadas:

- IPCA: de 0,67% para −0,68% em julho/2022, diferença −1,35 ponto percentual;
  de 0,16% para 1,31% em fevereiro/2025, diferença +1,15 ponto percentual.
- Selic mensal: +0,25 ponto percentual em março/2023 e −0,25 em abril/2023.
- Inadimplência total: −0,36 ponto percentual em junho/2020 e +0,26 em janeiro/2025.

O ranking é diagnóstico, sem limiar de exclusão. Um mês pode ter grande mudança
sem ser extremo no IQR global, e vice-versa. A trajetória e os limites usam toda
a janela retrospectiva 2020–2025; não são parâmetros temporais já válidos para ML.

**Decisão:** preservar as 216 observações, incluindo os dois alertas
do IPCA, enquanto não houver evidência verificável de erro. Não foi demonstrada
necessidade de imputar, suavizar, limitar ou excluir valores. Esse encaminhamento
não é certificação independente da resposta do BCB nem prova de disponibilidade
histórica em cada data.

Não houve nova coleta, alteração de valores ou enriquecimento de contratos.
Publicação e revisões históricas continuam pendentes para uso temporal, e não
foram criadas datas contratuais fictícias.

## 11. Conferência de auditoria e reconciliação da linhagem

As seções 20 e 21 do notebook registram a decisão sobre o BCB e a conferência
dos metadados das versões de origem selecionadas. Foram examinadas as duas
tabelas Bronze e seis representações Silver, sem alterar os dados.

- As quatro colunas técnicas de origem estão preenchidas, com caminhos e
  checksums válidos, posições positivas e timestamps iguais aos do controle
  de ingestão. Não há colisões na chave técnica arquivo + checksum + posição.
- Os quatro arquivos existentes em `data/raw/` correspondem aos checksums
  cadastrados. Contagens e posições contínuas desde 1 conferem com a Bronze:
  32.581 linhas de crédito e 72 observações em cada arquivo BCB.
- A linhagem dos 32.416 representantes deduplicados cobre as 32.581 ocorrências
  originais, sem sobreposição. Cada representante conserva a menor posição do
  grupo e a lista das ocorrências que representa.
- A partição entre 32.409 registros elegíveis e sete rejeitados recompõe os
  32.416 representantes. Todos os rejeitados têm motivo registrado.
- A representação imputada mantém os 32.409 elegíveis e seus metadados; as
  216 observações macroeconômicas mantêm os metadados da Bronze.

Essas verificações reproduzíveis passaram para as fontes selecionadas. Posições
de arquivo identificam ocorrências, sem estabelecer identidade de cliente ou
contrato. A reconciliação comprova a cobertura da linhagem implementada, sem
validar por si só a hipótese de negócio usada para deduplicação.

A revisão de campos foi concluída, mas permanecem entregas da Silver:
padronização dos valores categóricos, testes automatizados dbt, EDA 2 de negócio
e features e definição do uso macroeconômico diante da ausência de datas
contratuais na fonte de crédito. As verificações exploratórias deste notebook
não substituem esses testes automatizados.
