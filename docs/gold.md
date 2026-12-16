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

### Decisão de modelagem: por que criar id_registro_credito

`id_registro_credito` foi criado na implementação do projeto; ele não existe
no CSV original do Kaggle. A decisão é manter uma chave técnica compacta,
calculada pela mesma macro de `id_perfil_credito`, para relacionar ABT, fato,
perfil e, futuramente, o resultado do modelo e o relatório do cliente.
Ela permanece fora dos preditores, pois identifica uma linha e não descreve
o risco de crédito.

O requisito é identificar consistentemente o registro. MD5 não é obrigatório:
uma alternativa seria usar diretamente a chave composta por arquivo, checksum
e posição. Optamos pelo identificador compacto para simplificar as junções,
mantendo a tripla original disponível para conferência e rastreabilidade.
Não usamos uma simples numeração que poderia mudar ao reordenar as tabelas.

Exemplo: ao prever o score de uma linha da ABT, a chave permite devolver o
resultado ao registro correspondente da fato. Associar resultados apenas pela
posição de um DataFrame, depois de filtros ou ordenações, poderia atribuir a
previsão ao perfil errado. A chave oferece um vínculo explícito, cuja unicidade
e correspondência são verificadas pelos testes.

### Relação com cibersegurança e seus limites

**Integridade e rastreabilidade:** a identificação consistente contribui para
detectar vínculos quebrados, registros duplicados e associações incorretas entre
perfil, contrato e score. Os metadados permitem localizar a versão de origem
em uma investigação ou reprocessamento. A chave, isoladamente, não detecta toda
alteração: mudar um valor na Gold sem alterar a tripla mantém o mesmo ID. Os
testes de reconciliação com a Silver verificam também os valores preservados.

É importante distinguir três funções:

| Elemento | Função no projeto | Limite |
| --- | --- | --- |
| `_source_sha256` | Checksum SHA-256 do conteúdo do arquivo, para conferir a versão recebida | A comparação exige uma referência confiável; não comprova sozinha quem publicou o arquivo |
| `id_registro_credito` / `id_perfil_credito` | MD5 da tripla de origem para gerar identificadores técnicos compactos | Não é assinatura digital, segredo, autenticação ou prova de identidade |
| Testes de unicidade, relacionamento e reconciliação | Conferir consistência dos dados e das associações | Não substituem controles de acesso ou proteção contra alteração maliciosa |

**MD5 tem limitações criptográficas:** a RFC 6151 registra que ele não deve ser
usado quando resistência a colisões é um requisito de segurança. Aqui sua função
é gerar IDs técnicos no estudo; não o tratamos como mecanismo de proteção. Os
testes verificam a unicidade nos dados presentes, sem garantir impossibilidade
matemática de colisões ou resistência a um adversário. Uma evolução com esse
requisito exigiria rever a estratégia de chave e migrar os vínculos de forma
coordenada. [Referência: RFC 6151](https://www.rfc-editor.org/rfc/rfc6151.html).

**Checksum não é autenticação:** comparar um hash com uma referência confiável
ajuda a detectar mudanças no conteúdo. Se alguém puder substituir tanto o dado
quanto o checksum registrado, a comparação isolada não assegura autenticidade.
Uma assinatura digital ou um código de autenticação de mensagem (MAC), quando
necessários, cumprem funções distintas. Não foram implementados por esta decisão
de chave. [Referência: NIST SP 800-175B Rev. 1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-175Br1.pdf).

**Confidencialidade e autorização:** um ID em formato de hash não anonimiza os
atributos financeiros nem funciona como senha ou token de acesso. No futuro
relatório, conhecer a chave de um registro não deve conceder acesso aos seus
dados. Se houver acesso por usuários, será necessário verificar a autorização
para o registro solicitado; identificadores complexos não dispensam essa
verificação. Esse cuidado previne referências diretas inseguras a objetos
(IDOR — Insecure Direct Object Reference).
[Referência: OWASP — prevenção de IDOR](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html).

Essas considerações explicam a importância e o alcance da chave, sem afirmar
que o pipeline já tenha autenticação, autorização por registro ou anonimização
implementadas. A premissa de uma pessoa por linha continua sendo uma hipótese
do estudo, sem comprovação de identidade real.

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
`dbt build --select path:models/gold`, materializando os cinco modelos
implementados e executando seus testes. Para testar as tabelas existentes:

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

## gold.abt_credito — base analítica para ML

**Grão:** uma pessoa por registro elegível na versão selecionada, sob a premissa
de estudo; a chave técnica continua sendo arquivo/versão/posição. A fonte é
`silver.credito_validado`, com valores observados. A ABT não lê a fato ou a dimensão
preenchida para construir seus preditores. Assim, preserva 887 nulos de emprego
para imputação ajustada somente no treino. Isso é intencional e não desfaz o
tratamento descritivo usado em BI.

O `config.meta` do modelo em `schema.yml` identifica as listas de uso:

- **12 candidatos a preditores:** idade, renda anual, moradia, emprego,
  finalidade, montante, duração do histórico, histórico anterior de inadimplência,
  proporção calculada, logs de renda/montante e interação proporção × consolidação.
- **Alvo:** `flag_inadimplente`, isolado dos preditores.
- **Chave:** `id_registro_credito`, fora de X.
- **Grupo de avaliação:** `_grupo_avaliacao`, fora de X, sem uso do alvo no cálculo.
- **Metadados:** origem, versão, posição e timestamp, fora de X.

Não usar `SELECT *` como X. Juros, classificação, proporção original, parâmetros
globais de imputação, scores e indicadores BCB não estão nas colunas candidatas.
O histórico é aceito sob a premissa explícita de eventos anteriores conhecidos
na solicitação, sem comprovação temporal por registro.

As transformações são determinísticas, sem aprender estatísticas da amostra:
`ln(1 + renda)`, `ln(1 + montante)` e proporção multiplicada pela flag de
consolidação. Elas reproduzem as propostas do EDA, sem seleção definitiva de
features ou comprovação de ganho preditivo. Não foi treinado modelo.

### Grupos e prevenção de contaminação na avaliação

`_grupo_avaliacao` é uma assinatura dos oito preditores de base, sem alvo,
identificadores ou dados de precificação. Preditores numéricos são normalizados
para que 4 e 4,0 não criem assinaturas diferentes. As quatro derivadas são
funções desses mesmos componentes. Os testes conferem consistência entre
assinaturas e vetores de base.

Vetores repetidos permanecem na ABT, inclusive com alvos diferentes. Na futura
divisão, investigar esses grupos e impedir sobreposição entre treino e avaliação;
uma divisão estratificada simples, sozinha, não garante essa separação.
A assinatura não identifica pessoas. Embora o estudo assuma uma pessoa por linha,
a ausência de ID real impede verificar independentemente essa hipótese ou
garantir independência por indivíduo em uma aplicação real.

A EDA já examinou os rótulos da amostra inteira. A avaliação futura deve reconhecer
essa limitação, congelar decisões antes de avaliar e preferir dados externos ainda
não analisados para validação independente. A ausência de datas/horizonte do alvo
continua impedindo certificar disponibilidade temporal. Os candidatos são
condicionais, não um conjunto aprovado para decisão real de crédito.

## Estado da etapa 4 e próximos passos

**Entrega da etapa 4 revisada em 16/12/2026:** dimensão, fato, agregação adaptada,
contexto macroeconômico separado e ABT foram revisados. Na revalidação final,
os 125 testes Gold passaram, sem falhas, avisos ou testes ignorados. Permanecem
as premissas e limitações de fonte documentadas nesta seção e no README.

Na execução completa de 11/12/2026, os **cinco modelos** foram materializados
e os **125 testes de dados passaram**, sem falhas, avisos ou testes ignorados.
As quatro fórmulas derivadas da ABT foram comparadas numericamente às funções
do notebook EDA 2, com tolerância de 1e-12, e coincidiram.

| Tabela | Linhas |
| --- | ---: |
| `gold.dim_clientes` | 32.409 |
| `gold.fct_contratos` | 32.409 |
| `gold.agg_carteira` | 1 |
| `gold.contexto_macro_mensal` | 216 |
| `gold.abt_credito` | 32.409 |

O agregado da versão analisada contém 7.088 registros inadimplentes, taxa de
21,870468%, soma de montantes de 310.882.900 e ticket médio de 9.592,486655,
na moeda não documentada da fonte. O montante dos registros inadimplentes soma
76.933.675; não corresponde a saldo ou perda. Não há registros com score.

A ABT preserva 887 ausências de emprego e os 28 grupos repetidos de preditores
(56 registros), um com alvos distintos, já identificados na auditoria. A assinatura
permite tratá-los no desenho da avaliação sem excluir registros agora.

Os testes cobrem chaves, referências entre dimensão/fato/ABT, domínios,
conservação dos dados com a Silver, agregação financeira, fronteiras das faixas,
ausência de score inventado, colunas permitidas na ABT e consistência dos grupos.
O artefato `dbt_project/target/run_results.json` é gerado pela execução e não é
versionado. Os 75 testes Silver continuam disponíveis no executor dessa camada;
não se confundem com os 125 executados nesta construção Gold.

Os cinco modelos Gold implementam os produtos compatíveis com a fonte atual.
A agregação mensal real e o enriquecimento histórico BCB não foram executados;
foram adaptados para agregado por versão e contexto BCB separado, respectivamente.

O modelo preditivo, sua divisão de treino/avaliação, o ajuste de pré-processamento,
o preenchimento do score e o relatório final permanecem para as próximas etapas.
