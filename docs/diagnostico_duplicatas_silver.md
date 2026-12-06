# Investigação de duplicatas na Silver

**Data de referência:** 05/12/2026. **Escopo:** origem, dimensão, perfis e impactos
de regras de deduplicação. As fases 0 a 7 registram a investigação; a Fase 8
verifica a representação deduplicada implementada, preservando as fontes.

O [notebook de diagnóstico](../notebooks/diagnostico_duplicatas_silver.ipynb)
contém consultas, tabelas, inventário de posições, gráficos e simulações.
Complementa o EDA 1 e a investigação de nulos, com critérios específicos para
repetições; não usa correlação ou boxplot como justificativa de deduplicação.

## 1. Recorte e definições

Crédito: arquivo `data/raw/credit_risk_dataset.csv`, SHA-256
`ce3c6d2167717bf1627d1c0c81cbccd28323cd4aa7b96d542599366d5ff6aac8`,
32.581 registros. BCB: uma coleta de três séries, 216 observações; o checksum
do manifesto e os arquivos selecionados estão registrados na saída do notebook.
As consultas usam transação `REPEATABLE READ, READ ONLY`.

- **Repetição exata:** igualdade dos 12 campos de negócio da fonte, incluindo o alvo,
  sem as colunas técnicas ou as colunas de apoio da imputação.
- **Colisão técnica:** repetição de arquivo + checksum + posição original.
- **Mesmo perfil sem o alvo:** igualdade dos outros 11 atributos; investigada para
  detectar resultados divergentes, sem assumir identidade de pessoa ou contrato.
- **Snapshots:** a comparação é dentro de uma fonte/coleta selecionada. Versões
  diferentes não são removidas por igualdade global de atributos.

O agrupamento trata ausências equivalentes como parte do padrão. Um grupo é uma
ferramenta de análise; não constitui um ID de cliente. A fonte não declara uma
chave de cliente/contrato que comprove a identidade de dois registros iguais.

## 2. Volume e origem das repetições

| Indicador | Resultado |
| --- | ---: |
| Total de registros de crédito | 32.581 |
| Padrões distintos nos 12 campos | 32.416 |
| Grupos repetidos | 165 |
| Ocorrências por grupo repetido | 2 |
| Registros envolvidos | 330 (1,0129% da base) |
| Linhas excedentes, mantendo uma por padrão | 165 (0,5064% da base) |
| Colisões na chave técnica | 0 |

O CSV em disco foi conferido pelo checksum e comparado campo a campo com a
Bronze. Os mesmos grupos repetidos já existem no arquivo original. Portanto,
neste snapshot, não são resultado de reexecução do carregador ou perda de
rastreabilidade. Isso não explica por que foram gerados na fonte.

Bronze, Silver tipada e view de imputação descritiva mantêm os mesmos 165 grupos.
Além de comparar totais, a investigação confirmou a correspondência entre os
padrões nas três representações: nenhuma colisão nova ou separação de grupo.

Os pares têm distância entre 418 e 17.366 posições no CSV. O notebook apresenta
os tamanhos dos grupos e um gráfico de primeira versus última posição. A posição
não é data; o desenho do gráfico não prova cópia, fraude ou sequência temporal.

## 3. Perfis e segmentos

| Indicador | Registros envolvidos em repetição | Registros sem repetição |
| --- | ---: | ---: |
| Volume | 330 | 32.251 |
| Inadimplência | 11,5152% | 21,9218% |
| Ausência de tempo de emprego | 4,8485% | 2,7255% |
| Ausência de juros | 12,7273% | 9,5315% |
| Idade mediana | 24 anos | 26 anos |
| Renda anual mediana, sem moeda atribuída | 50.000 | 55.000 |
| Montante mediano, sem moeda atribuída | 7.125 | 8.000 |

As repetições não têm o mesmo perfil agregado dos demais registros. Os resultados
são descritivos e não estabelecem causa ou justificativa para excluir um segmento.
O notebook detalha moradia, finalidade, classificação, histórico e alvo, usando
o tamanho de cada segmento como denominador.

Entre as finalidades, 1,3017% dos registros de EDUCATION e 1,2939% de VENTURE estão
envolvidos em repetição, contra 0,6103% de HOMEIMPROVEMENT. Na classificação, A e B
concentram 148 e 128 registros envolvidos; F e G não apresentam repetições.
Grupos pequenos não devem ser interpretados sem considerar suas contagens.

## 4. Perfis iguais com resultados divergentes

Retirando apenas o alvo da comparação, continuam 165 grupos com 330 registros.
Não foram encontrados grupos com os 11 atributos iguais e alvos divergentes.
Isso confirma a consistência interna dos pares neste recorte; não comprova que
sejam o mesmo contrato. Nenhum rótulo foi escolhido, alterado ou agregado.

## 5. Simulação de uma ocorrência por padrão

Foi usado o menor `_source_row_number` como desempate reproduzível em uma cópia
na memória. Esse critério técnico não constitui justificativa de negócio para excluir.

| Indicador | Todas as ocorrências | Uma ocorrência por padrão, simulação |
| --- | ---: | ---: |
| Registros | 32.581 | 32.416 |
| Inadimplentes | 7.108 | 7.089 |
| Inadimplência | 21,8164% | 21,8688% |
| Ausência de emprego | 895 | 887 |
| Ausência de juros | 3.116 | 3.095 |
| Mediana de emprego | 4 anos | 4 anos |
| Mediana de juros | 10,99% | 10,99% |

A simulação retiraria 165 linhas: 19 inadimplentes e 146 não inadimplentes.
A taxa aumentaria aproximadamente 0,0524 ponto percentual; as medianas não mudam.
Os 330 envolvidos incluem as ocorrências que seriam mantidas, portanto não são
o volume de uma exclusão de excedentes.

O impacto agregado pequeno não prova que excluir seja correto. Remover contratos
distintos com atributos coincidentes poderia distorcer a frequência legítima.
Manter repetições do mesmo evento, caso sejam de fato redundantes, também pode
atribuir peso indevido. Essa distinção depende da hipótese de negócio adotada.

## 6. Separação de treino e avaliação

Na simulação aleatória por linha, com semente 42 e proporção de teste de 20%,
58 padrões idênticos aparecem nos dois conjuntos, envolvendo 116 registros.
Foram 26.064 linhas de treino e 6.517 de teste, sem treinamento de modelo.

Essa sobreposição indica um risco a avaliar ao definir a unidade de separação;
não mede otimismo nas métricas nem comprova identidade de clientes. A política
de agrupamento deve respeitar a definição final de negócio e a disponibilidade
dos atributos. O alvo não será usado como preditor ou para selecionar resultados.

## 7. Indicadores macroeconômicos

Na coleta BCB selecionada, há 72 observações de cada série 433, 4390 e 21082,
de janeiro de 2020 a dezembro de 2025. Não foram encontradas:

- colisões da chave técnica;
- chaves série + referência ausentes;
- repetições de série + referência dentro da coleta;
- conflitos de valor para a mesma série e referência.

Uma nova coleta pode repetir ou revisar uma competência. A política futura deve
preservar a origem e definir a versão utilizada, sem eliminar snapshots legítimos.

## 8. Ordem e alternativas de tratamento

1. Identificar grupos nos valores observados, com recorte explícito de arquivo/coleta.
2. Decidir se as repetições serão preservadas com indicadores ou tratadas como
   redundância sob uma hipótese didática documentada. Igualdade não prova identidade.
3. Se aprovada uma representação canônica, manter o vínculo de todas as ocorrências
   ao registro escolhido e preservar a Bronze; definir o desempate sem favorecer o alvo.
4. Revisar as regras de domínio e recalcular estatísticas de imputação após os
   tratamentos aprovados. Nesta simulação, as medianas permaneceram iguais.
5. Revalidar as colisões após transformações e a política de separação do modelo.
   No ML, imputação e demais transformações aprendidas continuam ajustadas no treino.

**Conclusão técnica:** há repetições comprovadas de atributos na fonte, sem evidência
de erro de carga. Não há chave declarada que permita confirmar contratos duplicados.
A escolha de excluir ou preservar exige explicitar essa limitação.

As verificações incluem correspondência do CSV com a Bronze, volumes do controle,
auditoria, preservação de grupos nas transformações e execução do notebook com
duas figuras inspecionadas. Os modelos e registros das camadas permanecem preservados.

## 9. Regra adotada e verificação da implementação

Foi adotada a hipótese didática de que padrões idênticos nos 12 campos observados
representam redundância na base analítica. A decisão considera o baixo impacto
de volume e as evidências de igualdade exata, sem afirmar que igualdade confirme
o mesmo cliente/contrato. A Bronze e `credito_tratado` preservam todas as ocorrências.

A view `silver.credito_deduplicado` aplica `ROW_NUMBER` por arquivo/checksum e
pelos 12 atributos, mantendo a menor posição original. Cada representante expõe
`_quantidade_ocorrencias` e `_posicoes_origem`, cobrindo todas as linhas agrupadas.
Não há agrupamento entre arquivos ou versões, nem escolha de rótulo majoritário.
NULL é distinto de zero; valores numéricos mantêm precisão exata.

| Representação | Registros | Excedentes exatos no snapshot |
| --- | ---: | ---: |
| Bronze / Silver tipada | 32.581 | 165 |
| Silver deduplicada | 32.416 | 0 |
| Imputação descritiva após deduplicação | 32.416 | 0 |

O notebook preserva o diagnóstico pré-tratamento, incluindo uma simulação de
imputação na fonte completa para comparação. A Fase 8 consulta as duas views
de consumo atuais e valida o resultado da regra. Essa distinção impede confundir
os volumes anteriores com os volumes após tratamento.

Verificações executadas:

- cada representante corresponde ao menor número de posição do padrão original;
- a soma das quantidades representadas é 32.581, sem perda de linhagem;
- cada posição da fonte aparece uma vez no mapeamento dos representantes;
- os 12 campos de cada representante correspondem à origem;
- nenhuma repetição exata ou nova colisão após imputação no snapshot;
- medianas recalculadas: 4 anos e 10,99%; 887 e 3.095 preenchimentos;
- casos sintéticos: igualdade com NULL, distinção de zero, preservação de diferenças
  numéricas e de alvo, isolamento de arquivos/versões e resultado independente
  da ordem de leitura das linhas.

Ordem implementada: tipagem → deduplicação nos observados → recálculo dos
parâmetros → imputação descritiva. Tratamento de anomalias de domínio permanece
uma entrega posterior. No ML, usar os observados deduplicados e ajustar imputação
somente no treino, dentro dos folds. Nenhum dado bruto foi apagado.

## 10. Regra de idade posterior à deduplicação

A representação deduplicada continua com 32.416 linhas. A regra de domínio
posterior retira cinco idades acima de 122 do consumo, gerando 32.411 elegíveis
em `credito_validado`, sem modificar atributos ou criar novas igualdades.
Os rejeitados permanecem auditáveis em `credito_rejeitado_qualidade`.
A Fase 8 do notebook mantém a reconciliação da deduplicação na fonte completa
e considera o filtro de idade ao comparar com a view imputada de consumo.
A Fase 9 do notebook de outliers valida a separação elegíveis/rejeitados.

## 11. Regra de emprego posterior à deduplicação

O consumo validado passa a 32.409 linhas após rejeitar também dois registros com
tempo de emprego maior que idade. A deduplicação continua reconciliada com os
32.416 representantes, sem alterar os 165 pares da fonte. A comparação com o
consumo imputado considera as duas regras de domínio. Sete rejeitados permanecem
auditáveis e o filtro de linhas não gera novas igualdades.
