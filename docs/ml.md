# Etapa 5 — modelo de probabilidade de inadimplência

O experimento lê `gold.abt_credito` e compara regressão logística e árvore de
decisão. O alvo é `flag_inadimplente`: classe 1 indica o evento registrado na
fonte. A probabilidade estimada não tem horizonte temporal contratual validado,
pois o dataset não fornece datas nem documentação suficiente desse horizonte.
O uso é didático; as faixas e métricas não validam uma política real de crédito.

## Execução e arquivos

Na raiz do projeto, com PostgreSQL e `.env` configurados:

```powershell
.venv311\Scripts\python.exe -m src.ml.train_predict --preparar
.venv311\Scripts\python.exe -m src.ml.train_predict --salvar-banco
.venv311\Scripts\python.exe -m unittest tests.test_modelo_risco -v
```

Sem `--salvar-banco`, o treinamento gera artefatos sem escrever scores no banco.
Se houver várias versões na ABT, selecione `--source-sha256 <checksum>`.
O comando de preparação apenas lê a ABT e confere as partições; a separação por
grupos pode levar alguns minutos. A semente padrão é 42.

| Arquivo | Responsabilidade |
| --- | --- |
| `src/ml/data.py` | Leitura consistente, política de preditores e partições |
| `src/ml/pipeline.py` | Imputação, reamostragem, derivadas, codificação e modelo |
| `src/ml/train_predict.py` | Experimentos, seleção, avaliação e artefatos |
| `src/ml/persistence.py` | Validação e gravação transacional dos scores |
| `notebooks/03_modelo_risco.ipynb` | Revisão visual de uma execução concluída |

Os artefatos ficam em `artifacts/ml/<run_id>/`, ignorados pelo Git. O manifesto
registra checksum da fonte e do modelo, versões, semente, partições e critérios.
`ultimo_run.json` aponta para a execução concluída mais recente. Arquivos por
registro e o modelo serializado não devem ser publicados automaticamente.
Carregue modelos serializados apenas de origem confiável: desserialização com
joblib pode executar código. Checksum auxilia a integridade, sem autenticar a
origem ou anonimizar pessoas.

## Dados e prevenção de vazamento

Usamos as entradas observadas da ABT, derivada de `silver.credito_validado`.
Não usamos a imputação global feita para EDA/BI. A política explícita em
`dbt_project/models/gold/schema.yml` restringe os preditores a 12 campos: oito
originais permitidos e quatro derivados. Identificadores, metadados, alvo,
juros, grau de risco e a razão original empréstimo/renda não entram no modelo.
O histórico de inadimplência permanece condicionado à premissa de que já era
conhecido na solicitação; a fonte não permite uma auditoria temporal completa.

Na base atual existem padrões de entrada repetidos mesmo após a deduplicação.
Usamos `_grupo_avaliacao`, construído sem o alvo, para mantê-los juntos em
qualquer divisão. A separação é estratificada por classe e respeita grupos
(`StratifiedGroupKFold`); por isso não usamos diretamente
`train_test_split(stratify=y)`, que não impediria grupos compartilhados.
Isso não reconstrói identidade real de cliente.

| Partição aproximada do total | Uso exclusivo |
| --- | --- |
| 51,2% — treino | Busca de hiperparâmetros e ajuste do estimador |
| 12,8% — calibração | Ajuste sigmoid da probabilidade, sem refazer o estimador |
| 16% — validação | Comparação dos experimentos e escolha do limiar |
| 20% — teste | Avaliação final do vencedor já selecionado |

As proporções são aproximadas devido aos grupos. Todas mantêm a distribuição
natural do alvo. Imputação, codificação e escala são ajustadas novamente em cada
treino interno. Nenhum sintético entra na validação, calibração ou teste.
A exploração anterior do projeto examinou a amostra inteira: o teste reservado
nesta etapa não apaga essa exposição exploratória e não é validação externa.

## Matriz de comparação: 12 experimentos

Combinamos dois modelos, três estratégias de amostragem e dois métodos de busca:

- **Original:** preserva as quantidades de cada classe no treino.
- **Undersampling:** sorteia exemplos da classe majoritária até a razão 1:1;
  descarta informação do treino, sem apagar linhas da fonte.
- **SMOTENC:** cria exemplos sintéticos da classe minoritária até 1:1,
  distinguindo atributos numéricos e categóricos.

SMOTENC significa Synthetic Minority Over-sampling Technique for Nominal and
Continuous features: técnica de sobreamostragem para variáveis categóricas e
contínuas. Os números são escalados para calcular vizinhanças, as categorias
recebem codificação apropriada e a saída retorna à unidade original. Apenas os
sintéticos têm idade e histórico arredondados; durações sintéticas são limitadas
à idade. Esses ajustes são contados nos artefatos e não comprovam realismo dos
perfis gerados. As categorias e os registros originais são preservados.

Depois da reamostragem recalculamos empréstimo/renda, logaritmos de renda e
empréstimo e a interação com consolidação de dívidas. Assim, as relações
matemáticas não ficam inconsistentes por interpolar uma derivada separadamente.

O pipeline usa mediana nas numéricas, moda nas categóricas e One-Hot Encoding
(uma coluna indicadora por categoria, tolerando categorias desconhecidas).
Regressão logística recebe padronização; a árvore conserva a escala original.
O espaço inicial da logística é `C = 0.1, 1, 10` (intensidade inversa da
regularização); o da árvore é profundidade `3, 5, 8`, com pelo menos 50 exemplos
por folha. São baselines pequenos, sem busca exaustiva.

**Holdout** usa uma divisão interna para escolher o hiperparâmetro.
**CV de cinco folds** usa cinco divisões internas e escolhe pela média de
average precision. Ambos usam o mesmo grid, semente e primeiro fold. Depois,
cada candidato escolhido é ajustado na mesma partição de treino e avaliado na
mesma validação externa. “Sem CV” significa sem média de vários folds na busca,
não treinar e avaliar nos mesmos dados. O desvio entre folds descreve variação;
não é intervalo de confiança nem prova de significância. Uma busca com CV pode
escolher o mesmo parâmetro do holdout e produzir o mesmo modelo final.

## Calibração, seleção e limiares

Balancear o treino altera a frequência das classes e pode distorcer a escala
das probabilidades. Cada estimador recebe calibração sigmoid em uma partição
natural separada. Comparamos Brier antes/depois na validação; a calibração não
garante melhora ou equivalência a uma probabilidade real de crédito.

O vencedor é escolhido pela **average precision (AP)** na validação, com
desempate por F1 e Brier; persistindo o empate, pela ordem alfabética do nome
do experimento, sem alegação de superioridade estatística. AP resume a relação precisão–recall ao variar o limiar
e complementa ROC-AUC quando a classe positiva é minoritária. Não é o mesmo
cálculo que a área trapezoidal sob a curva PR. Maior AP, ROC-AUC e F1 é melhor;
menor Brier e log loss é melhor.

Para cada experimento buscamos limiares de 0,05 a 0,95, de 0,01 em 0,01, pelo F1
da classe 1 na validação; empatando, priorizamos precisão e proximidade de 0,50.
Não foram fornecidos custos de falsos positivos/negativos: esse objetivo é uma
convenção didática, sem otimização financeira. A seleção e o limiar são gravados
antes da avaliação final. O teste compara somente o vencedor e uma referência
ingênua, com limiar selecionado e referências predefinidas 0,50 e 0,20. Não se
usa o teste para escolher outro modelo ou ajustar o limiar.

Precisão mede quantos sinalizados são de fato classe 1; recall mede quantos
inadimplentes foram identificados; F1 combina essas duas medidas. A matriz de
confusão mostra acertos e erros por classe. Acurácia balanceada e a referência
ingênua ajudam a contextualizar o desbalanceamento. Coeficientes da logística
ou importâncias da árvore descrevem o ajuste e não efeitos causais; atributos
correlacionados e dummies podem dificultar a interpretação isolada.

As faixas de risco permanecem `p < 0,20` = Baixo, `0,20 <= p < 0,50` = Médio e
`p >= 0,50` = Alto. Esses cortes são diferentes do limiar de classificação
binária otimizado por F1. Um registro Médio pode ter classificação positiva
dependendo desse limiar; não existe contradição entre os dois campos.

## Scores e rastreabilidade

Aplicamos o mesmo artefato avaliado a todos os registros elegíveis, sem novo
treino com o teste. `gold.score_clientes` tem uma linha por
`id_registro_credito` (a chave técnica já definida na Gold), probabilidade,
faixa, execução, modelo, amostragem, método de validação, limiar, classificação,
partição e vínculo com a fonte. Não inventamos CPF ou número real de contrato.

Parte dessas previsões pertence a dados de treino, calibração e validação:
somente a partição teste sustenta as métricas finais apresentadas. A coluna
`particao_avaliacao` conserva essa distinção. O resultado não substitui a
rotulagem original `flag_inadimplente`.

Uma transação grava o manifesto em `ml_outputs.execucoes_modelo` e faz UPSERT
dos scores pela chave, verificando vínculo com a fato e contagem. A tabela de
scores conserva a previsão mais recente por chave; o manifesto mantém os dados
de cada execução, mas não constitui histórico completo de scores por execução.
A fato não é modificada: o relatório pode relacioná-la a `gold.score_clientes`
pela chave. Reconstruções da Gold por dbt exigem conferir novamente a
compatibilidade de versões antes do consumo dos scores.

## Verificações da primeira execução

Passaram sete testes automatizados: exclusividade dos grupos, imputação que
não aprende com avaliação, preservação de categorias/originais e recomputação
da razão no SMOTENC, undersampling, limites das faixas, escolha do limiar e
clonagem independente do pipeline. O notebook foi executado sem erros e suas
sete figuras foram revisadas.

A reconciliação no PostgreSQL confirmou 32.409 chaves únicas, scores em [0,1],
faixas e classificação coerentes com seus cortes, partições com as mesmas
contagens do manifesto e vínculo com a fato da mesma versão. Após conferir o
checksum e recarregar o artefato gerado pelo próprio projeto, 100 previsões
distribuídas pela amostra coincidiram com os valores gravados no banco.

## Referências técnicas

- [Imbalanced-learn: vazamento e reamostragem](https://imbalanced-learn.org/stable/common_pitfalls.html).
- [Imbalanced-learn: SMOTENC](https://imbalanced-learn.org/stable/references/generated/imblearn.over_sampling.SMOTENC.html).
- [Scikit-learn: StratifiedGroupKFold](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html).
- [Scikit-learn: escolha do limiar](https://scikit-learn.org/stable/modules/classification_threshold.html).
- [Scikit-learn: calibração](https://scikit-learn.org/stable/modules/calibration.html).

Os resultados da primeira execução estão no [registro comparativo](resultados_modelos.md).
