# Auditoria de Data Leakage — EDA 2

Data Leakage (vazamento de dados) ocorre quando a construção ou avaliação do
modelo usa informação indisponível no momento da previsão. A auditoria está nas
Fases 17 a 20 de `notebooks/02_eda_silver_negocio.ipynb`, com verificações
executáveis e inventário de todas as colunas presentes na análise.

## Cenário e alcance das evidências

O cenário de trabalho é uma solicitação de crédito antes da decisão/precificação
final e antes da inadimplência. Essa hipótese operacional permite definir um
conjunto conservador, mas a fonte não fornece datas individuais, horizonte ou
prazo de atraso do alvo. Nenhuma variável cadastral fica automaticamente
certificada como disponível na data da previsão.

Além do próprio alvo, não há campo demonstrado por timestamps como posterior à
inadimplência. Não se afirma que histórico de inadimplência é o desfecho atual,
ou que juros e classificação surgem necessariamente depois do default. A decisão
é excluir juros e classificação preventivamente enquanto sua disponibilidade
no cenário escolhido não for comprovada. O histórico é mantido como candidato
sob a premissa explícita de eventos anteriores conhecidos na solicitação,
aceita na revisão do projeto, sem comprovação temporal individual na fonte.

## Decisão por grupo de campos

| Campos | Decisão para os candidatos a preditores |
| --- | --- |
| `status_inadimplencia` | Somente alvo `y`; fora de `X` |
| `taxa_juros_percentual` | Bloqueada: precificação pode depender da decisão do credor |
| `classificacao_emprestimo` | Bloqueada: construção e disponibilidade não comprovadas |
| `historico_inadimplencia` | Candidata condicional: assume histórico anterior conhecido na solicitação; cronologia individual não comprovada |
| Idade, renda, moradia, emprego, finalidade, montante e duração do histórico de crédito | Candidatos condicionais à observação na solicitação |
| Proporção calculada, logs de renda/montante e interação com consolidação | Candidatas que herdam a elegibilidade dos componentes |
| Proporção original | Fora do baseline por definição incompleta; não é prova de vazamento |
| Percentual equivalente à razão e flag isolada de consolidação | Fora do baseline por redundância, não por vazamento demonstrado |
| Faixas e descrições para apresentação | Mantidas na EDA, sem seleção automática para o ML |
| Metadados, linhagem, diagnóstico de divergência, auxiliares e parâmetros globais de imputação | Auditoria fora de `X` |
| Séries BCB | Contexto do relatório; sem junção temporal ou uso como preditores |

Se o montante representar valor final aprovado, em vez do solicitado, deve-se
reavaliar sua disponibilidade e a de todas as derivadas. Nenhum campo é apagado
da Silver ou dos diagnósticos: a exclusão é da matriz candidata de preditores.

## Verificações implementadas

- Cada coluna do quadro tratado e das features propostas recebe decisão e motivo.
- `X_candidato` contém oito atributos de base e quatro derivados por lista explícita.
- `y_candidato` e as chaves de auditoria ficam separados, com mesmas linhas e índices.
- O alvo, juros, classificação e os auxiliares não entram em X. O histórico
  anterior permanece candidato sob a premissa temporal declarada.
- A construção das features é executada sem o alvo/campos bloqueados e com o alvo
  invertido. As saídas devem permanecer iguais. Isso verifica dependência direta
  nas fórmulas, sem comprovar temporalidade ou ausência de proxies.
- A fonte do quadro candidato é `credito_validado`, preservando as 887 ausências
  de emprego para ajuste no treino. A EDA continua na view preenchida.
- Há diagnóstico de vetores de preditores iguais e de grupos com rótulos diferentes,
  sem eliminar registros ou corrigir conflitos.

O quadro candidato é uma demonstração em memória, não a ABT da Gold e não um
conjunto final aprovado para produção. A presença de alternativas como logs e
interação não comprova ganho nem exige usar todas simultaneamente.

### Resultado da execução de 06/12/2026

As verificações passaram para os 32.409 registros. Foram inventariados 35 campos
e demonstrados 12 candidatos. Com o histórico anterior incluído, o diagnóstico
encontrou 32.381 vetores X distintos, com 28 grupos repetidos envolvendo 56
registros. Um grupo tem alvos distintos.
Nenhum registro foi eliminado e nenhum rótulo foi alterado. A decisão sobre
agrupamento e separação de treino/avaliação ainda deve ser implementada.

## Riscos que dependem do desenho de avaliação

As medianas globais são adequadas à descrição da amostra, mas não devem ser
reutilizadas no treino e na avaliação. Separar os dados e ajustar imputação,
padronização, codificação, seleção e eventual reamostragem no treino de cada fold.

A deduplicação existente considera o alvo nos 12 campos originais. Isso não
garante vetores X únicos após restringir os preditores, nem identidade por pessoa.
Investigar os grupos antes da divisão; não usar o alvo para definir esses grupos
ou apagar rótulos conflitantes. Não foi implementado split nesta entrega.

A EDA já examinou os rótulos da amostra inteira. Uma divisão posterior não
produz avaliação completamente cega às hipóteses escolhidas. Congelar decisões
antes de avaliar e preferir dados externos ainda não examinados para validação
independente. Sem IDs de pessoas, a independência por cliente não é comprovável.

Taxas por segmento não se tornam features copiadas da amostra inteira. SMOTE ou
SMOTENC, se adotado, deve ocorrer somente no treino de cada fold. Datas de coleta
BCB não substituem datas contratuais ou de publicação dos indicadores.

## Conclusão e referências

A checagem explícita identifica exclusões preventivas, separa alvo/preditores e
registra riscos do processo. Não certifica ausência total de vazamento, nem
comprova cronologia onde a fonte não a fornece. A falta de vazamento também não
garante representatividade, equidade ou capacidade de generalização.

Referências consultadas em 06/12/2026:

- [Kaggle — Credit Risk Dataset](https://www.kaggle.com/datasets/laotse/credit-risk-dataset).
  A descrição resumida identifica histórico de inadimplência, sem cronologia por
  registro. Nesta consulta, a página completa não retornou texto legível pela
  ferramenta de navegação.
- [Scikit-learn — Data leakage](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage).
  Recomenda separar avaliação e ajustar transformações no treino; pipelines
  ajudam a preservar essa separação.

A seleção conservadora por disponibilidade é uma decisão deste projeto, não
uma afirmação das referências de que os dois campos bloqueados são pós-evento.
