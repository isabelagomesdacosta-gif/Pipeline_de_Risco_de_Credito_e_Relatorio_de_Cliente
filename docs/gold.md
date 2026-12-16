# Camada Gold — consumo de BI e preparação de ML

## Escopo implementado: gold.dim_clientes

O primeiro modelo da etapa 4 cria uma tabela de perfis para Business
Intelligence (BI), voltada a filtros e segmentações por idade, renda, moradia
e histórico de crédito. Ela lê `silver.credito_imputado_analise`, preservando
os tratamentos descritivos já aprovados. O modelo e seu dicionário estão em
`dbt_project/models/gold/dim_clientes.sql` e `schema.yml`.

**Grão adotado para o estudo:** uma pessoa/cliente por linha elegível da base
tratada, com seu respectivo perfil de crédito. A estrutura dos atributos
cadastrais e financeiros é compatível com essa interpretação, que foi adotada
como **premissa de modelagem** para construir `dim_clientes` e interpretar as
contagens de clientes no projeto.

A fonte não fornece ID real de cliente, e não dispomos de informações
complementares para uma investigação de identidade mais profunda. Por se tratar
de uma base de estudo, consideramos cada registro elegível uma pessoa distinta
**dentro da versão selecionada**, sem apresentar essa unicidade como fato
comprovado na origem. A premissa se aplica após a deduplicação e validação já
realizadas, sem novos agrupamentos por semelhança de atributos.

Operacionalmente, cada perfil é identificado pelo arquivo, checksum da versão
e posição original do representante deduplicado. Assim, os 32.409 perfis da
versão analisada são interpretados como 32.409 clientes sob essa premissa.
Não somamos versões diferentes para contar clientes únicos.

## Chave e vínculo com a origem

`id_perfil_credito` é uma chave técnica determinística calculada com MD5 sobre
a representação JSON da tripla `_source_file`, `_source_sha256` e
`_source_row_number`. A representação estruturada evita ambiguidades de simples
concatenação. A unicidade do resultado e da tripla é verificada pelos testes.

A chave não é CPF, ID real de cliente ou número real de contrato. Uma nova
versão do arquivo tem outro checksum e, portanto, outras chaves. A mesma tripla
produz a mesma chave na reconstrução. A macro pode ser reutilizada no futuro
vínculo com a fato, sem afirmar que versões distintas representam a mesma pessoa.

Todos os arquivos/versões elegíveis presentes na Silver são representados.
Na análise da carteira, selecionar uma versão consistente; somar versões do
mesmo CSV pode contar representações repetidas. A tabela não escolhe
silenciosamente a versão mais recente.

## Perfil e faixas de apresentação

- **Idade:** até 29; 30–39; 40–49; 50–59; 60 anos ou mais.
- **Renda anual:** até 25.000; acima de 25.000 até 50.000; acima de 50.000 até
  75.000; acima de 75.000 até 100.000; acima de 100.000.
- **Moradia:** código original e descrição em português: aluguel, imóvel com
  hipoteca, imóvel próprio ou outra situação.
- **Emprego:** valor tratado, valor observado, flag de imputação e mediana de
  referência. Os 887 valores observados ausentes continuam nulos no auxiliar;
  não são apresentados como informações conhecidas da fonte.
- **Histórico de crédito:** duração em anos e código/descrição do histórico
  anterior de inadimplência. Esse campo não é o alvo do empréstimo atual.

Os limites das faixas coincidem com o EDA. Por exemplo, 29 pertence a “Até 29
anos”, 30 a “30–39 anos”; renda 25.000 permanece na primeira faixa, e 25.000,01
entra na seguinte. A moeda da fonte não está documentada; as faixas não são
classes econômicas brasileiras, limites legais ou políticas de aprovação.

Os códigos originais são preservados. As descrições em português são colunas
adicionais. As macros têm retornos explícitos para ausência e domínio inválido;
os testes de qualidade reprovam esses casos nos campos exigidos desta dimensão,
em vez de classificá-los silenciosamente em uma faixa válida.

## Rastreabilidade e consumo

Os quatro metadados de origem e a linhagem da deduplicação permanecem na tabela.
`_quantidade_ocorrencias` e `_posicoes_origem` descrevem as ocorrências da fonte
representadas pelo registro; não medem contratos ou clientes de uma pessoa.
Não somar essas ocorrências para interpretar o volume de perfis elegíveis.
`_ingested_at` é uma data técnica, sem uso como data contratual ou competência.

Não há alvo, probabilidade, recomendação, valor de empréstimo ou indicadores
BCB nesta dimensão. Métricas contratuais pertencem ao próximo modelo de fato;
probabilidade e faixa de risco dependem do modelo futuro. O histórico anterior
permanece com a premissa de disponibilidade documentada na auditoria Silver.

Esta tabela é de consumo descritivo: não será usada para ajustar a imputação
do ML. A futura ABT deve preservar valores observados para ajustar o
pré-processamento somente no treino.

## Execução e validação

Com o PostgreSQL e as views Silver já disponíveis, execute na raiz:

```bash
python -m src.transformation.construir_gold
```

O executor usa a configuração do `.env`, sem imprimir credenciais. Executa
`dbt build` seleciona `dim_clientes`, `fct_contratos`, `agg_carteira` e
`contexto_macro_mensal`, materializando as quatro tabelas e executando seus testes.
Para testar as tabelas existentes:

```bash
python -m src.transformation.construir_gold --test
```

As verificações cobrem chaves únicas/preenchidas, domínios de apresentação,
idade/renda e reconciliação de todos os perfis com a origem. Há casos de
fronteira das faixas que não dependem de existirem na amostra atual. A
reconciliação usa `EXCEPT ALL` nas duas direções para detectar perda, alteração
ou multiplicação de registros, inclusive valores nulos dos auxiliares.

A configuração mantém os modelos Silver como views e materializa os modelos
Gold como tabelas. No target `local`, a macro `generate_schema_name` encaminha
o schema customizado `gold` para `gold`, preservando `silver` nos demais modelos
existentes. Para outros targets, mantém o prefixo padrão de schemas do dbt.
Essa escolha explícita evita criar `silver_gold` no ambiente deste projeto.
Referência: [dbt — custom schemas](https://docs.getdbt.com/docs/build/custom-schemas).

O comando recompõe a tabela Gold a partir das views atuais. Após novas cargas
ou alterações de tratamento, reconstruir antes de consumir os resultados.
Falha de teste gera erro no processo; os testes não corrigem valores sozinhos.

Na execução de 11/12/2026, a construção gerou **32.409 perfis** e os **31 testes**
passaram, sem falhas, avisos ou testes ignorados. A conferência das relações
confirmou uma tabela física em `gold` e a permanência das seis views em `silver`.
Há 887 registros com emprego imputado e seus valores observados continuam nulos
no auxiliar de auditoria. Esses resultados descrevem as fontes dessa execução.

## gold.fct_contratos — métricas do registro de crédito

O grão é uma ocorrência elegível por arquivo/versão/posição. `id_registro_credito`
e `id_perfil_credito` usam a mesma chave técnica e vinculam a fato à dimensão
sem perder ou multiplicar registros. Não são identificadores reais de contratos.

A fonte é a Silver preenchida, para BI. A fato preserva finalidade original e
descrição em português, montante, juros, classificação e proporção original.
Acrescenta a proporção calculada em escala percentual e renomeia o alvo para
`flag_inadimplente`. A proporção é montante/renda anual, não parcela mensal.

Juros preenchidos são uma medida descritiva, não taxa efetivamente contratada.
`taxa_juros_percentual_observada`, a flag e a mediana de referência permitem
distinguir os 3.094 preenchimentos dos valores observados. O consumo que exige
a taxa da fonte deve consultar a coluna observada, admitindo ausência.

Não há junção temporal com BCB ou data de contratação inventada. Enquanto não
existir saída de modelo, `probabilidade_inadimplencia` é `NULL`, e `faixa_risco`
e `recomendacao_sugerida` são “Não avaliado”. O alvo observado não substitui o
score. Os limites 0,20/0,50 acordados no README serão aplicados quando houver
probabilidades válidas, numa entrega futura.

## gold.agg_carteira — adaptação da agregação mensal

Sem datas de contratação, não é possível construir a série mensal de crédito
proposta no enunciado. Implementamos `agg_carteira`, com **uma linha por arquivo
e versão**, em vez de criar `agg_carteira_mensal` com datas técnicas ou fictícias.
Essa adaptação mantém a utilidade analítica e explicita a limitação temporal.

| Métrica | Interpretação |
| --- | --- |
| `quantidade_registros` | Registros elegíveis; interpretados como clientes sob a premissa de uma pessoa por linha na versão selecionada |
| `quantidade_alvos_validos` | Denominador com rótulo 0 ou 1 |
| `quantidade_inadimplentes` | Registros com rótulo 1 |
| `valor_total_emprestimos` | Soma dos montantes da fonte |
| `ticket_medio` | Média dos montantes dos registros elegíveis |
| `taxa_inadimplencia_percentual` | 100 × inadimplentes / alvos válidos; `NULL` se denominador zero |
| `valor_emprestimos_inadimplentes` | Soma dos montantes da fonte cujo rótulo é 1 |
| `quantidade_com_score` | Registros com probabilidade disponível; zero nesta entrega |

O montante dos registros inadimplentes não é saldo devedor atual, exposição no
momento do default (EAD) ou perda esperada. A base não contém saldo, pagamentos,
recuperação ou severidade de perda para estimar essas grandezas. Não se atribui
“exposição ao risco” a essa soma como se fosse uma medida regulatória.
A moeda permanece não documentada. Não somar versões da mesma base como se
fossem carteiras independentes.

## gold.contexto_macro_mensal — referência econômica separada

Materializa as observações BCB no formato longo, uma linha por série, referência
e origem, com nome e unidade de apresentação. Selic é acumulada no mês (% a.m.);
IPCA é variação mensal (%); 21082 é inadimplência da carteira total (%), incluindo
recursos livres e direcionados. IPCA negativo continua válido.

As datas mensais pertencem aos indicadores e não são atribuídas aos contratos.
O relatório poderá selecionar o período e a versão da coleta, identificando-os
explicitamente. A tabela preserva todas as versões e não escolhe silenciosamente
a mais recente. Não estabelece equivalência entre carteira brasileira, população
Kaggle e probabilidade individual, nem garante disponibilidade histórica na
competência de referência.
