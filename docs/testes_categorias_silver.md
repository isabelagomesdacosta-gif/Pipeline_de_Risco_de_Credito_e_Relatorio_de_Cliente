# Testes de valores categóricos aceitos na Silver

## Regras adotadas

Os testes `accepted_values` declarados em `dbt_project/models/silver/schema.yml`
comparam os valores com os domínios registrados na investigação da fonte atual.
Essa regra explicita o conjunto esperado para o pipeline; não garante que uma
versão futura da fonte mantenha o mesmo domínio.

| Campo | Valores aceitos |
| --- | --- |
| `situacao_moradia` | `RENT`, `MORTGAGE`, `OWN`, `OTHER` |
| `finalidade_emprestimo` | `EDUCATION`, `MEDICAL`, `VENTURE`, `PERSONAL`, `DEBTCONSOLIDATION`, `HOMEIMPROVEMENT` |
| `classificacao_emprestimo` | `A`, `B`, `C`, `D`, `E`, `F`, `G` |
| `status_inadimplencia` | `0`, `1` (numéricos) |
| `historico_inadimplencia` | `N`, `Y` |
| `codigo_serie` | `4390`, `433`, `21082` (numéricos) |

Os cinco campos de crédito são verificados em `credito_tratado`,
`credito_deduplicado`, `credito_validado`, `credito_rejeitado_qualidade` e
`credito_imputado_analise`: 25 testes. O código das séries é verificado em
`macro_mensal`: um teste. Ao todo são **26 testes de categorias**.

Na execução de 05/12/2026, os 26 testes passaram, sem falhas, avisos ou testes
ignorados. O resultado se refere aos dados presentes nessa execução.

As verificações incluem os rejeitados porque a rejeição por idade ou emprego
não dispensa a conferência dos outros campos. As categorias raras permanecem
válidas; frequência e desbalanceamento não são critérios de rejeição.

O teste compara os valores exatos. Variações de grafia, caixa ou espaços que
resultem em outra categoria devem ser investigadas, sem correção silenciosa.
Uma nova categoria faz o teste falhar e exige revisão da fonte e do dicionário.

## Execução e interpretação

```bash
python -m src.transformation.construir_silver --test-categorias
```

O comando executa somente os testes com a tag `categorias_silver`, com severidade
de erro, sem reconstruir views ou alterar dados. Os testes de chaves continuam
disponíveis com `--test`. Os dois comandos devem ser executados separadamente.

O teste `accepted_values` do dbt não reprova valores SQL `NULL`; a obrigatoriedade
de preenchimento é uma regra distinta, declarada com `not_null` quando aplicável.
Um resultado aprovado aqui não comprova ausência de nulos nesses campos.

A tradução dos valores categóricos não faz parte desta entrega. Os testes usam
os valores atuais em inglês. Quando o dicionário em português for implementado,
as regras deverão acompanhar os valores esperados de cada modelo.

Os resultados são registrados pelo dbt em `dbt_project/target/run_results.json`,
um artefato de execução não versionado. Esta entrega complementa os testes de
chaves, sem implementar ainda as validações de faixas numéricas.
