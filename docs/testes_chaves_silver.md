# Testes automatizados das chaves Silver

## Identificação dos registros

O Credit Risk Dataset não fornece identificador de cliente ou contrato.
Por isso, verificamos a chave técnica composta por `_source_file`,
`_source_sha256` e `_source_row_number`: arquivo, versão do conteúdo e posição
original. A posição isolada não é única entre arquivos diferentes.

Essa combinação identifica uma ocorrência da fonte. Não demonstra identidade
de cliente, nem substitui a hipótese de negócio adotada na deduplicação.
Nos modelos deduplicados, ela identifica o representante preservado.

As relações Silver são views. Os testes verificam propriedades dos dados;
não criam restrições físicas `PRIMARY KEY` ou `NOT NULL` no PostgreSQL e não
corrigem nem excluem registros.

## Cobertura

O arquivo `dbt_project/models/silver/schema.yml` declara os testes para:

- `credito_tratado`;
- `credito_deduplicado`;
- `credito_validado`;
- `credito_rejeitado_qualidade`;
- `credito_imputado_analise`;
- `macro_mensal`.

Cada modelo tem três testes `not_null`, um por componente da chave, e um
teste `unique_composta` para a combinação completa. A macro SQL reutilizável
está em `dbt_project/macros/test_unique_composta.sql`. Ela retorna os grupos
repetidos; nenhum grupo retornado significa aprovação.

Em `macro_mensal`, também são exigidos `codigo_serie` e `data_referencia`
preenchidos, além da unicidade de arquivo + checksum + código + referência.
A mesma série/data pode existir em arquivos ou versões diferentes, preservando
o histórico de coletas. Esse teste não seleciona uma versão para análise.

São **27 testes: 20 de preenchimento e sete de unicidade composta**.
Uma falha tem severidade de erro. Não aplicamos `unique` isoladamente a cada
componente, porque um arquivo e seu checksum aparecem em várias linhas.

Na execução de 05/12/2026, os 27 testes passaram no PostgreSQL configurado,
sem falhas, avisos ou testes ignorados. Esse resultado se refere aos dados
presentes nessa execução; as verificações precisam ser repetidas após novas
cargas ou alterações nos modelos.

## Execução

Com o ambiente Python ativado e o PostgreSQL configurado no `.env`:

```bash
python -m src.transformation.construir_silver --test
```

Esse comando executa `dbt test` selecionando a tag `chaves_silver`, sem reconstruir
as views. Os modelos precisam existir; para construí-los, use antes:

```bash
python -m src.transformation.construir_silver
```

O processo retorna erro se algum teste falhar. O dbt grava os resultados em
`dbt_project/target/run_results.json`, que é um artefato de execução não versionado.

Essa entrega cobre as chaves. Valores categóricos aceitos e faixas numéricas
permanecem etapas separadas. Um teste `not_null` verifica ausência SQL (`NULL`),
sem substituir validações de texto vazio, formato de checksum ou posição positiva.
