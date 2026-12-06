# Testes de domínio numérico da Silver

## Critérios

As validações detectam valores incompatíveis com o domínio; não removem
registros nem impõem cortes pelos limites do boxplot. Os extremos preservados
nas investigações continuam válidos quando respeitam as regras abaixo.

Os modelos `credito_validado` e `credito_imputado_analise` recebem dez testes
cada: oito verificações numéricas e duas comparações entre atributos.

| Atributo | Regra para valores presentes |
| --- | --- |
| `idade_anos` | Maior que zero e menor ou igual a 122 |
| `renda_anual` | Maior que zero, sem teto de renda |
| `valor_emprestimo` | Maior que zero, sem teto de produto presumido |
| `tempo_emprego_anos` | Não negativo e menor ou igual à idade |
| `taxa_juros_percentual` | Não negativa, sem teto estatístico |
| `emprestimo_renda_proporcao` | Não negativa; zero original é preservado |
| `tempo_historico_credito_anos` | Não negativo e menor ou igual à idade |
| `emprestimo_renda_proporcao_calculada` | Maior que zero quando calculada |

Os oito testes numéricos também reprovam `NaN`, `Infinity` e `-Infinity`.
Não foi fixado limite superior de 1 para as proporções: o valor solicitado
pode exceder a renda anual, e o limite não foi definido como regra do produto.
Não foi presumida idade mínima legal ou obrigatoriedade de taxa de juros
estritamente positiva. A taxa zero não reprova por essa regra.

Os testes não exigem igualdade entre a proporção original e a calculada:
a diferença já é sinalizada em `_proporcao_renda_divergente` e não foi adotada
como motivo de rejeição. As regras não selecionam registros pelo alvo.

## Indicadores BCB

`macro_mensal` recebe dois testes:

- Valores presentes das três séries devem ser finitos.
- Na série 21082, a inadimplência percentual deve estar entre 0 e 100,
  inclusive. A restrição usa o filtro `codigo_serie = 21082`.

Valores negativos do IPCA são permitidos, incluindo os meses preservados na
investigação. Não se aplica a todas as séries uma regra genérica de
positividade, nem se confundem Selic mensal, IPCA e inadimplência total.

## Modelos e ausências

Os testes de domínio do crédito são aplicados às representações destinadas ao
consumo após validação. `credito_tratado` e `credito_deduplicado` preservam as
anomalias observadas; `credito_rejeitado_qualidade` as mantém intencionalmente.
Exigir idade até 122 ou emprego até a idade nessas três views faria reprovar
registros que devem continuar disponíveis para auditoria.

Uma falha nos modelos de consumo sinaliza que a regra foi violada, sem corrigir
os dados automaticamente. Uma renda ou montante inválido em uma carga futura,
por exemplo, exige investigar e definir o tratamento antes de continuar.

Os testes de faixas ignoram `NULL`, pois ausência e valor inválido são regras
distintas. A base validada conserva ausências de emprego e juros para o futuro
ajuste de imputação somente no treino. Uma aprovação não certifica completude,
nem comprova a correção de todos os dados ou das fórmulas derivadas.

## Execução

```bash
python -m src.transformation.construir_silver --test-faixas
```

O comando seleciona a tag `faixas_silver`: **22 testes**, sem reconstruir views.
As regras ficam em `dbt_project/models/silver/schema.yml`. As macros
`test_faixa_numerica.sql` e `test_menor_ou_igual_coluna.sql` contêm o SQL
reutilizável. Os testes têm severidade de erro.

Na execução de 05/12/2026, os 22 testes passaram, sem falhas, avisos ou testes
ignorados. O resultado se refere aos dados presentes nessa execução.

Os testes anteriores continuam disponíveis com `--test` (chaves) e
`--test-categorias` (categorias). Cada comando executa sua seleção e atualiza
o artefato não versionado `dbt_project/target/run_results.json`.
