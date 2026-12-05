# Decisão sobre o enriquecimento macroeconômico

## Escopo adotado

O `LEFT JOIN` histórico entre contratos e indicadores BCB não será realizado na implementação atual. Escolhemos o **Credit Risk Dataset**, cujo CSV contém 12 campos de negócio, sem data de contratação ou competência. Não existe uma chave temporal verificável para associar cada registro à Selic, ao IPCA e à inadimplência do mês correspondente.

Essa é uma adaptação documentada do escopo, e não uma junção concluída nem um impedimento geral para usar `JOIN` com essa base. As tabelas de crédito e os indicadores BCB permanecem separados; os indicadores serão usados como contexto do relatório, com período explicitado.

## Distinção da alternativa Home Credit

O enunciado apresenta **Home Credit Default Risk**, com `application_train.csv` e `bureau.csv`, como alternativa mais robusta para praticar `JOIN` com histórico de crédito externo. Essa alternativa não foi escolhida.

A junção entre esses dois arquivos tem finalidade diferente do enriquecimento temporal com o BCB. O enunciado também propõe esse enriquecimento para a combinação principal; a escolha do Credit Risk Dataset exige adaptar esse item pela ausência de datas contratuais. Portanto, não se afirma que toda junção proposta no projeto se destinava exclusivamente ao Home Credit.

## Rastreabilidade e prevenção de vazamento

`data_referencia` pertence aos indicadores BCB; `_ingested_at` registra a ingestão técnica. Nenhum desses campos informa quando um contrato foi firmado. Não serão atribuídos meses de download, ingestão, mês atual ou datas sorteadas aos contratos como se fossem datas observadas.

Se o enriquecimento histórico for retomado com outra fonte, serão necessárias uma chave confiável para vincular as datas aos contratos, seleção explícita da versão BCB, unicidade dos indicadores por competência e verificação de disponibilidade na data da decisão. Competência não equivale a data de publicação; revisões posteriores também precisam ser consideradas para evitar vazamento de dados.

## Uso dos indicadores no relatório

A série 21082 corresponde à inadimplência da carteira total, incluindo recursos livres e direcionados. É uma medida agregada e não equivale à probabilidade individual prevista pelo modelo. Sua apresentação deve informar período, definição e população, sem sugerir equivalência direta com o score do cliente. A compatibilidade da população do Kaggle com a carteira brasileira não foi comprovada.
