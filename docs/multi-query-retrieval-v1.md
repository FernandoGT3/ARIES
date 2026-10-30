# P0-B1-T — recuperação multiconsulta prospectiva v1

Implementação local `extensions/multi_query/`, contrato `p0-multi-query-v1`.
Engenharia com fixtures autorais, sem aquisição, documentos reais, LIVE, GCP,
autorização humana efetiva ou publicação Git. Não atribui S52 nem executa S50/S51.
Relaciona RR-006 à [estratégia RAG](08-rag-strategy.md) e preserva a separação de
[admissão P0-A](prospective-batch-v1.md) e [lote offline v1](functional-batch-offline-v1.md).

## Decisão e fronteira de compatibilidade

A composição reutiliza **o único construtor StateGraph S42**, os nós e o validador
S48, `GraphPorts`/executor SIMULATED/parsers S49 e as admissões S47/S48. Não copia
nós, não cria classificador ou outro índice. Uma instância `SemanticRetriever`
S48/FAISS é reutilizada para todas as consultas de um documento.

`RetrievalStrategy` em `s48.graph` é um protocolo explícito de `retrieve` e
`context`. O argumento opcional `strategy=None` preserva o caminho legado.
A mesma estratégia deve validar execução e reabertura. O novo workflow seleciona
`MultiQuery`; o workflow S49 e os runners functional_batch/P0-A **não são alterados
nem passam silenciosamente a usar multiconsulta**. Os parsers históricos não
aceitam os novos recibos como se fossem de consulta única.

O ponto de extensão muda o hash de `s48/graph.py` e, transitivamente, os fingerprints
**correntes** S48/S49/functional_batch/prospective_batch. Não se declara igualdade
com os históricos. A baseline `d94aa4931bf4199ffec8761c9bd48cd3d1dce1ac` preserva
as implementações anteriores; bundles históricos devem ser reabertos com esse
checkout/código correspondente e dependências fixadas. O mecanismo `implementation()`
não ganhou allowlist, reparo nem exceção para hashes antigos. Os valores históricos
não foram substituídos. A composição nova acrescenta seus quatro módulos ao
fingerprint herdado de P0-A e possui schema/verificador próprios.

## Entrada governada e API local

`workflow.plan(manifest, index, position, policy)` admite uma posição selecionada
de um manifesto de **seis posições** functional_batch TEST_ONLY. Reutiliza sua
validação integral de direitos, hashes, versões, categorias, contexto e inventários
reservados. Exige `EXCLUDE_RELATED` e `NEW_AUTHOR_FIXTURE` em todas as entradas,
inclusive contexto. `REAL_DOCUMENT` e LIVE são rejeitados. A origem é uma declaração
do operador, não uma classificação automática de autoria. Este caminho não cria
`HUMAN_DECISION` e não serve como autorização para P0-B1-D.

`workflow.run(plan, encoder, tokenizer_path, output)` executa somente a posição
selecionada, preparada previamente; não é um novo coletor ou executor de lote real.
O índice precisa corresponder exatamente ao manifesto contextual autorizado.
O tokenizador deve ser o artefato S48 fixado, validado pelo SHA-256; nenhum download.
`reopen(output, tokenizer_path)` valida sem encoder ONNX, FAISS, grafo, agentes,
preparação ou escrita. Retokeniza localmente para comprovar spans/cobertura e
reproduz produtos escalares/rankings dos vetores persistidos.

## Segmentação e limites

| Parâmetro | Padrão / teto admitido |
| --- | --- |
| Tokens úteis por segmento longo | 210 / 254 |
| Sobreposição | 35 / menor que metade do tamanho útil |
| Tokens por chamada com especiais | 256, verificados sobre o substring efetivo |
| Segmentos/consultas por documento | 24 / 32 |
| Soma de tokens com especiais | 6.000 / 8.192 |
| Caracteres na consulta | 60.000 |
| Hits por segmento / agregados | 3 / 3 |
| Contexto enviado ao consumidor | ContextOptions histórico: 3 chunks; 1.200 caracteres padrão, teto 4.000 |
| Fontes/chunks do índice | S48: 12 / 64 |

Parâmetros experimentais de engenharia, sem calibração científica. CPU/provedor,
modelo, threads e vetores de 384 dimensões permanecem S48. Limites por contagem e
volume não constituem um timeout de parede do encoder local.

Consulta designada = título normalizado + separador newline + corpo preparado,
exatamente como S48. Se couber em 256 tokens com especiais, permanece uma consulta
idêntica. Documentos maiores preferem fronteiras S33 de frases quando alcançam ao
menos metade do orçamento útil; frases longas usam offsets WordPiece e verificação
do substring, sem truncamento. A cobertura inclui whitespace, Unicode e qualificadores;
sobreposição não garante que toda negação caiba na mesma janela, nem compreensão
semântica. O texto primário completo recebido por A05/A06/A08 não muda.

Cada segmento contém versão/política, ordem, offsets Unicode na consulta concatenada,
spans em `normalized_title`/`prepared_text`, texto e hash, identidade/versão/raw hash/
prepared hash, identidade/configuração do tokenizador e encoder. O newline separador
não é evidência primária. Uma projeção temporária PreparedDocument serve apenas à
API de busca S48; nunca é admitida, persistida como documento primário ou entregue
aos agentes. O registro externo vincula cada prova de busca ao documento original.

## Agregação e contexto

A fusão usa RRF, `k=60`, com soma de `1/(60+rank)` dividida pelo número de consultas
textuais únicas. Cada texto idêntico tem um voto; todas as ocorrências mantêm
proveniência. Frações exatas evitam desempate por arredondamento. Empate = `chunk_id`
ascendente. Scores vetoriais de consultas diferentes não são somados. A normalização
remove aumento mecânico da escala por quantidade de consultas, mas não demonstra
neutralidade estatística ou benefício causal para documentos longos.

Deduplicação por `chunk_id`: uma evidência contextual recuperada por várias consultas
aparece uma vez, com todas as origens (segmento, rank e score vetorial). As provas
originais de cada segmento preservam o ranking S48 e suas referências de direitos,
fonte, índice e versão. Chunks distintos não são promovidos a eventos independentes;
relações documentais declaradas são verificadas pelo manifesto. Não se infere
identidade epidemiológica por similaridade.

Falha de qualquer segmento aborta a recuperação inteira; nenhum resultado parcial
alimenta agentes, sem retry/fallback. Código sanitizado, quantidade concluída e
posição da falha são persistidos, sem mensagem de exceção privada. Limite de
segmentação falha antes de consultas. Índice vazio ou documento vazio produz contexto
vazio válido; irrelevância, abstenção, invalidez e erro operacional continuam distintos.
O contexto tem versão própria, hash da recuperação e a marca
`UNTRUSTED_DATA_NOT_DOCUMENT_EVIDENCE`. A05/A06/A08 usam os prompts e parsers S49
sem alterações. A09 continua consultivo e sem score para extrações generativas
não elegíveis; `alert_authorized=false`.

## Consumo e limites independentes

| Observação | Evidência |
| --- | --- |
| Recuperado | Provas por segmento e hits |
| Selecionado | Ranking RRF deduplicado |
| Incluído | Contexto após orçamento e envelope real do nó |
| Enviado ao endpoint | `sent_to_endpoint=[]` em SIMULATED |
| Acesso interno do modelo | Não observado; não inferido |
| Citado | Referências do retorno SIMULATED, nunca alegadas como LIVE |
| Validado | Parser e prova de contexto na execução/reabertura |

`retrieval_consumed=false` permanece em SIMULATED. Não há inferência gpt-oss-20b
nesta composição. O limite independente S49 de **16.000 caracteres do prompt**
permanece: recuperação de 3.000 tokens pode passar e A05 falhar por orçamento de
prompt. Isso não autoriza truncamento, alteração dos agentes ou ampliação automática.

## Persistência e reprodutibilidade

Plan, result e receipt privados sob `data/`, escrita exclusiva S39, sem overwrite.
Plano contém manifesto/índice, posição, política e software; resultado contém estado
real do grafo, diagnóstico de recuperação, hash lógico e proveniência SIMULATED.
Mesmo plano concluído reabre sem execução. Plano divergente ou diretório incompleto
bloqueia; claim concorrente não produz segundo resultado. Não se promete exactly-once
distribuído. Reabertura exige direitos ainda válidos e tokenizador fixado disponível.

Hashes e replay detectam adulteração e divergência, mas não são assinatura humana
nem prova criptográfica de que um vetor foi produzido pelo modelo; a prova real
local é separada dos testes com vetores simulados. Não há recibos retrospectivos.

## Verificação e continuidade

`tests/test_multi_query.py`: WordPiece real com vocabulário autoral pequeno para
regressão offline; teste opt-in com artefatos S48 fixados, encoder verdadeiro e
StateGraph completo. Casos 256/257/422/1.500/3.000 tokens, overlap, Unicode, limites,
fusão/deduplicação, direitos/isolation, roteamentos, falhas, adulteração, concorrência
e reabertura. Resultados executados e fingerprints: [checkpoint local](development.md#p0-b1-t--recuperação-multiconsulta-local).

P0-B1-D ainda requer aquisição/admissão real, direitos por fase, inventários humanos
e integração governada própria. P0-B2 requer autorização LIVE independente. S50-A,
S51-A e P1 podem consumir a proveniência futura; não foram implementados. Nenhuma
validação científica, benefício RAG ou execução dos seis documentos reais é alegada.
