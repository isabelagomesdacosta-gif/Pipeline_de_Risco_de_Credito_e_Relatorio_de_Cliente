# Comparação inicial dos modelos de risco

Execução de 16/12/2026. Os resultados descrevem esta amostra e este protocolo; não constituem validação de uma política real de crédito.

Execução: `20261216T135745Z_b23af6bb`. Semente: 42. Registros elegíveis: 32.409.
Fonte SHA-256: `ce3c6d2167717bf1627d1c0c81cbccd28323cd4aa7b96d542599366d5ff6aac8`.

## Seleção na validação

Critério primário: average precision (AP). F1 usa o limiar selecionado na própria validação; não representa uma avaliação independente. Maior AP/ROC-AUC/F1 é melhor; menor Brier é melhor.

| Experimento | Parâmetro | AP | ROC-AUC | F1 | Limiar | Brier | Segundos* |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `arvore__smotenc__cv_5` | 8 | 0.7238 | 0.8468 | 0.6382 | 0.42 | 0.1046 | 35.6 |
| `arvore__smotenc__holdout` | 8 | 0.7238 | 0.8468 | 0.6382 | 0.42 | 0.1046 | 12.1 |
| `arvore__original__cv_5` | 8 | 0.7132 | 0.8418 | 0.6229 | 0.24 | 0.1051 | 8.0 |
| `arvore__original__holdout` | 8 | 0.7132 | 0.8418 | 0.6229 | 0.24 | 0.1051 | 5.7 |
| `arvore__undersampling__cv_5` | 8 | 0.7049 | 0.8294 | 0.6193 | 0.32 | 0.1089 | 7.1 |
| `arvore__undersampling__holdout` | 8 | 0.7049 | 0.8294 | 0.6193 | 0.32 | 0.1089 | 5.4 |
| `logistica__original__cv_5` | 0.1 | 0.6243 | 0.8155 | 0.5683 | 0.31 | 0.1236 | 12.6 |
| `logistica__original__holdout` | 0.1 | 0.6243 | 0.8155 | 0.5683 | 0.31 | 0.1236 | 7.9 |
| `logistica__smotenc__cv_5` | 0.1 | 0.6151 | 0.8160 | 0.5662 | 0.30 | 0.1247 | 38.2 |
| `logistica__smotenc__holdout` | 0.1 | 0.6151 | 0.8160 | 0.5662 | 0.30 | 0.1247 | 13.7 |
| `logistica__undersampling__cv_5` | 0.1 | 0.6143 | 0.8157 | 0.5697 | 0.29 | 0.1247 | 12.4 |
| `logistica__undersampling__holdout` | 0.1 | 0.6143 | 0.8157 | 0.5697 | 0.29 | 0.1247 | 8.5 |

*Tempo inclui busca, ajuste, calibração e métricas do experimento; depende da máquina e não é benchmark controlado. Parâmetro: C na logística e profundidade na árvore.

## Avaliação final

Vencedor congelado antes do teste: **`arvore__smotenc__cv_5`**, parâmetro `8`, limiar **0.42**.

| Referência no teste | ROC-AUC | AP | Precisão | Recall | F1 | Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| selecionado | 0.8566 | 0.7464 | 0.7401 | 0.6044 | 0.6654 | 0.0991 |
| limiar_05 | 0.8566 | 0.7464 | 0.7564 | 0.5846 | 0.6595 | 0.0991 |
| limiar_02 | 0.8566 | 0.7464 | 0.5438 | 0.7130 | 0.6170 | 0.0991 |
| dummy_prevalencia_treino | 0.5000 | 0.2188 | 0.0000 | 0.0000 | 0.0000 | 0.1709 |

Matriz no limiar selecionado: TN=4763. FP=301. FN=561. TP=857. O teste contém 6.482 registros.

## Leitura dos resultados

A árvore com SMOTENC teve AP de validação 0,7238, contra 0,7132 da árvore sem balanceamento: diferença de aproximadamente 0,0106, sem teste de significância. Na logística, a distribuição original foi melhor que as duas alternativas de balanceamento pelo critério AP. Undersampling não foi a melhor opção em nenhum dos dois modelos nesta execução.

Os seis pares holdout/CV escolheram os mesmos hiperparâmetros e produziram resultados finais iguais. O identificador `cv_5` venceu o empate por ordem alfabética após AP, F1 e Brier iguais; isso não demonstra ganho da CV sobre holdout. A CV acrescenta resultados por fold e custa mais processamento.

No teste, o vencedor identificou 857 dos 1.418 inadimplentes (recall de 60,44%) e deixou de identificar 561. Dos registros sinalizados, 74,01% eram classe 1, com 301 falsos positivos. Esse equilíbrio ainda precisa de custos de negócio e validação externa para fundamentar decisões reais.

A estratégia vencedora foi selecionada pela validação, sem escolher retrospectivamente a maior métrica do teste. Os resultados de holdout e CV podem coincidir quando selecionam o mesmo parâmetro. A diferença entre as estratégias nesta execução não prova superioridade geral, significância estatística ou inutilidade da validação cruzada.

A calibração e a seleção do limiar têm conjuntos próprios. As faixas 0,20/0,50 são convenções separadas do limiar binário; o objetivo F1 não incorpora custos financeiros. O notebook apresenta a calibração, as curvas e a interpretação do estimador base.

Foram produzidos 32.409 scores. vinculados pela chave técnica e identificados por partição. Apenas os registros de teste sustentam as métricas finais. A tabela conserva o score mais recente por chave. não um histórico completo por execução.

A EDA anterior examinou toda a amostra; não há teste temporal ou externo. A fonte não permite confirmar horizonte do default, identidade real ou disponibilidade temporal completa. Antes de novo ajuste após consultar este teste, ele deve ser tratado como já observado, e uma nova avaliação independente deve ser planejada.

Veja [método e limitações](ml.md) e [notebook de revisão](../notebooks/03_modelo_risco.ipynb).
