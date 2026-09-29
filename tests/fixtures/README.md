# Fixture sintética

`raw_document.json` foi criado nesta tarefa exclusivamente para testar contratos.
Não deriva de publicação, pessoa, instituição de saúde ou fonte externa. O domínio
`example.org`, os IDs e os tempos são ilustrativos; não houve coleta real.
O texto pode ser mantido nesta fixture de teste; não constitui corpus científico
nem decisão sobre a licença geral do projeto (OQ-017).

A data parcial, a negação, o Unicode e as quebras de linha permitem conferir
preservação literal. Nenhum teste atribui relevância AMR ou status epidemiológico.

## PubMed — fixtures S9

pubmed/search.xml e pubmed/articles.xml foram escritos manualmente a partir da
estrutura documentada de ESearch/EFetch, com conteúdo, nomes e IDs sintéticos.
Não foram baixados do PubMed e não representam artigos existentes. DOI de exemplo
não deve ser resolvido/citado. O DOCTYPE é ilustrativo e nunca é carregado nos testes.
Incluem abstracts estruturado, simples e ausente, metadata incompleta, Unicode e
datas parciais; variantes menores são geradas pelos testes. Não constituem corpus,
validação científica ou decisão de object storage/licença geral do projeto.


RSS: `rss/news.xml` é inteiramente sintético, URLs example.org, autores fictícios e
nenhum evento real. Reutiliza deliberadamente um ID e texto da fixture PubMed para
validar ausência de fusão cross-source no teste multi-fonte. Não copia conteúdo do
ECDC; não representa raw/object storage nem licença de corpus. Itens cobrem GUID
opaco, fallback URL, permalink, ausência de título/resumo, CDATA/HTML literal e datas.
