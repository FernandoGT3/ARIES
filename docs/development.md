# Desenvolvimento local — Foundation, ingestão e preparação

## S50-A — apresentação read-only de lotes, 05/11/2026

Implementação local em `demo/s50/` reabre `functional-batch-query-v1` e
`prospective-batch-query-v1` pelos próprios validadores e gera a projeção
allowlisted `s50-a-presentation-v1`. O servidor S38 ganhou endpoints isolados que
aceitam somente origem configurada e identidade SHA-256; nenhum caminho vem do
navegador. O frontend ganhou schemas Zod próprios, rota `/s50`, overview, lista,
detalhe A05/A06/A08, evidências, RAG, A09 consultivo e limitações. S35/S37 seguem
inalterados.

Direitos de exibição redigem resultados e evidências por documento. O adaptador
não expõe texto de chunks, prompts, respostas brutas, grants, credenciais ou URIs
internas. Reabertura falha fechada em adulteração, revogação explicitamente
fornecida ao contrato de origem ou incompatibilidade; não existe consulta a um
registro externo de revogações. Expiração segue exatamente a semântica do
validador da origem;
troca/falha de origem cancela e elimina cache S50. A implementação não executa
coleta, preparação, embeddings, indexação, recuperação, grafo ou agentes.

[Contrato, operação e limites](s50-a-read-only-presentation-v1.md). Testes usam
fixtures autorais; nenhuma GCP, LIVE, documento novo, commit ou push foi realizado.

## P0-B2 — tokenizer generativo exato, 03/11/2026

`s49.generative_tokens.LlamaCppTokenCounter` reutiliza o preflight, executor,
workload e driver S49. Na construção, confere o GGUF de 12.109.566.624 bytes e
SHA-256 `27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901`,
a árvore runtime `9c4cc8eeaf5828fabc5e0a57be56bd6f09488016bb387103c7caecd995ebfd60`,
o `llama-tokenize` `87bc2f547db1444bb90ffb7237b6851fc0f743830f7b068a5df2b7c410e73393`,
build 11429/commit `d81235049384534c167caea52b85a694f6103d14` e o template
`a4c9919cbbd4acdd51ccffe22da049264b1b73e59055fa58811a99efbd7c8146`.
O renderer restrito às duas mensagens S49, sem ferramentas e reasoning `low`, foi
comparado byte a byte com o Jinja efetivo extraído do GGUF. Uma fixture autoral foi
tokenizada pelo binário real sem geração; o prompt inclui roles, delimitadores,
tokens especiais e data UTC do template.

O driver versionado recebe os caminhos privados do runtime e GGUF, instancia o
contador e exige identidade igual à selada no plano. `Preflight.operational()`
rejeita objetos controlados que apenas declarem `exact=True`. Contador ausente,
TEST_ONLY ou divergente falha antes de qualquer leitura cloud, criação de output/
audit, START_INTENT, scheduling, watchdog, autorização ou transporte. A05 conta o
payload efetivo; A06/A08 repetem o mesmo gate após seus upstreams. Permanecem 16K
caracteres LIVE, proteção por bytes, janela 32.768, reserva integral de 1.024 para
reasoning+final, três chamadas, 60K acumulados e zero retry/fallback.

O adaptador e a fronteira foram verificados apenas com fixtures e artefatos locais.
Nenhuma geração, endpoint, GCP, documento real, autorização, commit ou push ocorreu.
Uma futura sessão ainda exige plano novo com a identidade exata, direitos
HUMAN_DECISION, autorização operacional, readback guest de runtime/GGUF/`--jinja`
e todos os gates S41/S42/S43.

## P0-B2-T — projeção governada e preflight, 03/11/2026

O contrato [`p0-b2-governed-live-projection-v1`](p0-b2-governed-live-projection-v1.md)
compõe apenas fixtures autorais com decisões PROCESS_LIVE/TRANSMIT vinculadas ao
mesmo destino. A projeção, mesmo HUMAN_DECISION, não é aprovação operacional; em
TEST_ONLY ela é rejeitada antes do executor LIVE. O plano S49 agora aceita uma
identidade MultiQuery opcional e versionada. Execução usa o hook já presente em
S48, e reabertura recompõe segmentação/RRF sem encoder, FAISS ou busca. Planos sem
a opção conservam o schema e o comportamento históricos.

O preflight injetável sela modelo/runtime/template/janela/saída e ocorre antes de
consumir cada tentativa. Naquele checkpoint, o contador generativo real ainda não
estava integrado; a seção P0-B2 acima registra a evolução prospectiva posterior.
Permanecem 16K caracteres, reserva de bytes, 1024 tokens de saída, três chamadas,
60K acumulados e zero retry/fallback. Nenhuma política 32K SIMULATED foi portada.

Testes direcionados S49/MultiQuery passaram com 164 casos e um skip opcional; o
único erro inicial foi a proibição de socket loopback pelo sandbox, e o caso
isolado passou em ambiente local autorizado. As regressões de composição,
transições, lote prospectivo e isolamento passaram com 149 casos. Nenhum endpoint
externo, geração, documento real, GCP, PREPARE, INDEX, commit ou push foi usado.

Fingerprint prospectivo S49/P0-B2-T:
`56e5dd3a9ca53203b202526617f2aca8267a95eda804618d299109adb0656f2c`.
Os fingerprints históricos S49
`ea17cb23e441fc5939d1c6dd719d3faac89b3b11c612fb99a0b2973ece001083`
e P0-B1-D
`0d63d9be54348703927da6aea196184a7b5153d3ade9675e963a15321c571da6`
continuam evidências das respectivas baselines e exigem seus verificadores
originais; não foram reinterpretados como fingerprints do checkout prospectivo.

## P0-B1-D — ponte histórica individual N2/C1R, 03/11/2026

O commit produtor `e99abd941e0d2f7064d02dbfb4b19af5329ae776` reproduziu o
fingerprint PREPARE histórico
`0ffdd2a5e0bd97dbdb2b4f7dc7a1cf074e9ba965bfc65e720a6559f61ccbd3cc`.
Uma exportação Git privada e hash-pinned permitiu reabrir N2/C1R pelo código
original em subprocesso isolado. O contrato
`p0-historical-individual-preparation-v1` sela plano, aprovação, resultado,
receipt, hashes físicos/lógicos e snapshot; a interface corrente revalida o
registro sem alterar a identidade do produtor.

As provas privadas independentes mantêm `execution_authorization=false`. A nova
referência `HISTORICAL_INDIVIDUAL_PREPARATION` distingue produtor e consumidor,
confere posição/recibo/registros/prova e preserva o hash da referência PREPARE ao
qual os direitos prospectivos já estavam vinculados. `CURRENT_PREPARATION`
continua rejeitando software antigo. Em memória, a composição real com o bundle
histórico de quatro registros, N2 na posição 3 e C1R na posição 4 resultou
`READY_FOR_EXECUTION_PLAN`, com CALIBRATION_60=60, históricos=8, sete exclusões
S51, `EXCLUDE_RELATED`, direitos ativos e políticas atuais.

Foram 47 regressões direcionadas aprovadas. A regressão ampliada passou com 360
testes e dois skips opcionais; a única falha inicial foi ambiental, pois o sandbox
bloqueou o socket loopback S49, e o teste isolado passou com permissão local. A
suíte completa fechou com 2.585 testes, 82 subtestes e dois skips opcionais. Ruff,
format, mypy core e extensão, compileall, 1.586 links/âncoras, dependências e diff
check passaram. Nenhum manifesto ou plano da segunda execução foi persistido,
nenhum PREPARE/INDEX/embedding/agente foi executado e não houve LIVE, GCP, commit,
push ou CI remoto.

## P0-B1-D — correção pós-piloto local

A primeira `EXECUTE_SIMULATED` real permanece preservada como resultado parcial:
seis registros individuais válidos, sem `result.json`/`receipt.json` final porque
o agregado expandido excedeu 1 MiB. A correção prospectiva persiste um resultado
v2 compacto referenciando os registros completos e os revalida na reabertura;
mantém compatibilidade de leitura com resultados v1 curtos. A opção SIMULATED A08
agora seleciona até três unidades literais completas/1.200 caracteres sem alterar
o parser ou o caminho histórico. Diagnóstico read-only confirmou excessos A05 de
4.871/1.006/1.629 caracteres para N1R/N2/C1R. Nenhum retry real, decisão, PREPARE,
INDEX, LIVE, GCP, commit ou push. Plano novo e autorização independente continuam
obrigatórios após publicação futura do software.

O candidato `governed-agent-budget-v3` eleva prospectivamente A05/A06/A08 para
32.000 caracteres apenas no plano composto SIMULATED. Primário 8.000, três chunks,
RRF, mensagens, parser e LIVE permanecem iguais. Os envelopes A05 preservados
medem 20.871/17.006/17.629. Fixture autoral de 7.707 caracteres, três chunks e
upstream completo mediu A05 19.253, A06 17.303 e A08 26.341. Logo 32K basta sem
truncamento ou omissão; 64K não foi adotado. O excedente em 32.001 falha antes da
chamada.

## P0-B1-D — PREPARE N2/C1R concluído, 30/10/2026

Após a materialização dos planos registrados na seção histórica seguinte, duas
decisões HUMAN_DECISION específicas autorizaram somente PREPARE. N2 e C1R foram
preparados em bundles privados independentes e reabertos sem reprocessamento. N2
produziu PreparedDocument `16fec067f4fd1692b37f8fd7e1793ddee21a4ff91edb6bd0aaadfda86047c542`;
C1R, `70a043e75d431554bd84c4426b9fad99b445fb64aa4e61fcdb81767ad123cc71`.
O tokenizador fixado mediu 986/7 segmentos para N2 e 1.129/8 para C1R; todos os
segmentos ficaram abaixo de 256 WordPiece com especiais. Ambos excedem o legado
S37 de 4.000 caracteres, mas cabem no primário prospectivo de 8.000. O envelope
completo A05/A06/A08 continua não observado, pois depende de resultados upstream.

Os quatro preparados históricos A1/A2/N1R/C2 e o contexto/index R1 conservaram
seus hashes e provas de transição. N2/C1R mantêm EMBED, DISPLAY,
PROCESS_SIMULATED e TRANSMIT negados. Não houve INDEX adicional, execução do
grafo, inferência, GCP ou publicação de dados privados. O manifesto das seis
posições e a autorização EXECUTE_SIMULATED continuam pendentes.

## P0-B1-D — admissão editorial e planos PREPARE, 30/10/2026

`prospective_batch.admission` reconhece `editorial_excerpt` somente com o bloco
`p0-editorial-excerpt-admission-v1`. O verificador reabre a resposta privada exata,
confere URL/versão/hash, aplica o `reviewed-editorial-ranges-v2`, exige cobertura
contígua INCLUDE/EXCLUDE com motivos e compara a recomposição, metadata, omissões,
direitos e permissões ao RawDocument. Os cinco escopos anteriores não mudaram.
PreparationService e PreparedDocument permanecem os existentes.

Fixtures autorais cobrem resposta alterada, hash, gap/overlap/tail, resultado,
justificativa, direitos, permissão, NEWS/OFFICIAL_COMMUNICATION e reabertura. Os
dois snapshots privados existentes também foram reabertos: N2 4.857 caracteres,
SHA `c15b7858d45e49a5e6b9b86977c91aa83cf7b901118108d2867ff8209a2793a1`;
C1R 5.600, SHA `dbab38f9d9854ea1b83fb069f885396fbf40bf648824e3eda095ef0268d1474f`.
Os planos PREPARE separados têm hashes lógicos
`39d9921e0d2b5b3d24906bb08a2053e238d3d13ca6d06c1dc98739b6d34e6905`
(N2) e `a9c0cb01860c7f7adb99f6ff5a1ee8f65599bd0c9cd42735dccf5033125e48fd`
(C1R). O produtor prospectivo corrente é
`0ffdd2a5e0bd97dbdb2b4f7dc7a1cf074e9ba965bfc65e720a6559f61ccbd3cc`;
o destino planejado `governed_multi_query`, ainda sem autorização de consumo, é
`d71fdc94c66c2bc64a361871fedf2bc64e9a92064002cebd56385fc5ac185125`.
Não foi criado HUMAN_DECISION e `prepare()` não foi chamado.

Uma primeira materialização não aprovada foi preservada e supersedida antes de
qualquer decisão porque a verificação final adicionou o modo privado obrigatório
da resposta ao fingerprint produtor. Somente o diretório privado v2 e os hashes
acima constituem a proposta final; nenhum dos dois conjuntos foi executado.

Os rascunhos BLOCKED anteriores permanecem históricos. R1, os cinco preparados,
as duas provas de transição e os arquivos de aquisição mantiveram seus hashes.
A08 32K continua igual. Não houve INDEX, agente, LIVE, GCP, commit, push ou CI.
[Contrato](governed-multi-query-v1.md#admissão-prospectiva-de-editorial_excerpt).

## P0-B1-D — A08 32K e recortes editoriais, 30/10/2026

Política opt-in `governed-a08-budget-v2` implementada no builder, plano, executor
SIMULATED e reabertura existentes. A05/A06 continuam em 16.000; A08 admite até
32.000 codepoints das mensagens exatas, com primário até 8.000. S37 legado 4.000
e caminho LIVE preservados. Nenhum prompt, parser ou modelo alterado.
Fixture longa atravessa o orçamento A08; a resposta padrão sintética integral
continua inválida pelo teto de saída de 1.200. Seleção literal autoral separada
passa pelo parser, sem alegação científica. [Contrato e composição](governed-multi-query-v1.md#a08-orçamento-prospectivo-v2-e-aquisição-editorial).

Aquisição autorizada de somente duas páginas GOV.UK: HTTP 200, canonical esperado,
indicação OGL e faixas reais verificadas por recomposição. N2: 4.857 caracteres;
C1R: 5.600, incluindo qualificadores e notas de amicacina. HTMLs, atribuições,
faixas e candidatos permanecem privados. Nenhum anexo ou fonte adicional.

Bloqueio comprovado naquele checkpoint: P0-A não admitia `editorial_excerpt`. Os dois rascunhos de
revisão estão BLOCKED/CONTENT_SCOPE_REQUIRED; não são planos PREPARE aprováveis.
Nenhuma decisão humana foi criada, nem escopo falseado como full_text.
A extensão e os planos por hash foram fechados depois, na seção corrente acima.

Os 29 arquivos PREPARE/INDEX e quatro arquivos da transição anterior mantiveram
hashes. Novo vínculo separado revalida o produtor original contra o destino
corrente, preservando a prova lógica. Índice R1 inalterado, sem reindexação.
Runtime LIVE continua gate P0-B2: 32.768 tokens configurados na receita local
não equivalem a 32.000 caracteres admissíveis, nem confirmam o runtime atual.
Sem agentes sobre documentos reais, PREPARE/INDEX adicionais, GCP, Git ou CI remoto.

Verificações finais: 295 testes direcionados/regressivos aprovados, um opt-in S48
ignorado e um teste loopback separado aprovado (296 casos aprovados no total).
Ruff/format, mypy de oito fontes, compileall, 1.584 links/âncoras e diff-check
aprovados. Fingerprint corrente da ponte:
`1c11b0a9bacb83826ac451830f396714c83e5c9c7a8599dde181dd391273ad4d`.
Os valores históricos continuam ligados ao código produtor original. O índice
Git permaneceu vazio e os arquivos privados ignorados.

## P0-B1-D — compatibilidade prospectiva de entrada

Em 30/10/2026, política opt-in e hooks limitados ao executor SIMULATED e
verificador GraphPorts permitem um primário até 8.000, sem alterar 4.000 legado
ou 16.000 nas mensagens. A política é parte do plano e da reabertura. Nenhum
novo grafo/executor; LIVE rejeita o hook. Projeção por etapa diferencia orçamento
do resultado do parser. [Contrato](governed-multi-query-v1.md#evolução-prospectiva-de-entrada-30102026).

Fixture autoral equivalente a 7.707 caracteres passa A05/A06, mas A08 excede
16.000 com upstream válido; bloqueio antes da chamada, sem corte do documento.
Isso não mede resultados de N1R real. R1 não foi reconstruído; 29 arquivos
PREPARE/INDEX privados mantiveram hashes e passaram com verificador original.
Naquele checkpoint, o software corrente ainda exigia a transição governada
explícita agora registrada ao fim deste documento; não foram alterados
planos/decisões históricos. N2/C1R têm propostas de blocos
editoriais, sem HTML materializado, offsets inventados, snapshots ou PREPARE.

Validação final deste incremento: 272 testes direcionados/regressivos aprovados,
um skip opcional do encoder fixado. Ruff/format, mypy dos sete módulos envolvidos,
compileall, 1.581 links/âncoras e diff --check aprovados. Socket loopback do teste
S49 exigiu execução fora da restrição de sockets do sandbox; nenhum endpoint
externo ou recurso GCP foi acionado. Não houve execução de agentes sobre documentos
reais, commit, push ou CI remoto.

## P0-B1-D — ponte governada local

Baseline observada `42ece6753b92552897a56a76bdb7c53c6bf82b46`, main alinhada à
referência local origin/main. P0-B1-T já publicado; a referência d94 do pedido
representa sua baseline anterior. Nenhum commit ou push nesta entrega.

[Contrato](governed-multi-query-v1.md), extensão `extensions/governed_multi_query/`
e `tests/test_governed_multi_query.py`: plano próprio envolve recibos reais P0-A,
mantém permissões por fase e usa MultiQuery no StateGraph existente em SIMULATED.
Fixtures autorais verificam rotas, limites, direitos, concorrência, bundles
incompletos/adulterados e reabertura sem agentes/encoder. Encoder da composição
substituído nos testes; não se afirma execução real MiniLM sobre os candidatos.

Aquisição delimitada de 30/10 produziu snapshots privados A1/A2/N1R/C2 e contexto
R1, com licença, regra de extração, datas e hashes. N2/C1R permanecem bloqueados
por citações de terceiros sem licença individual identificada. Não há aprovação
INDEX ou EXECUTE_SIMULATED. As decisões PREPARE posteriormente autorizadas por
hash produziram cinco PreparedDocuments e foram reabertas com recibos íntegros.
Nenhum índice, embedding, recuperação ou agente real foi executado.

Medição com o tokenizador WordPiece fixado: A1 416 tokens/3 segmentos; A2 391/3;
N1R 1.571/10; C2 781/5; R1 217/1. A1/A2/C2/R1 são compatíveis com o envelope A05
sem contexto. N1R soma 7.707 caracteres de título+corpo e falha no limite S37 de
4.000 com `INPUT_TOO_LARGE`; nenhum truncamento foi aplicado. A06/A08 aguardam
upstream e índice. Plano INDEX R1 `6f5d6defafe6e67e25a1989f7b659f715e4b670dba45ad09d1b7edf6c1cd90d8`
foi materializado sem autorização ou execução.
S51 recebe somente exclusões prospectivas, sem inventar os 30 membros.

Históricos e módulos S48/S49/functional_batch/prospective_batch/multi_query não
foram editados. Software corrente e fingerprints históricos não se confundem.
S50-A deverá aplicar permissões de exibição; S51-A permanece independente.

Verificação final local:

- 14 testes próprios aprovados; regressão combinada anterior de ponte/P0-A/v1/
  multiconsulta: 154 aprovados e um opt-in ignorado (antes do teste editorial).
- Suíte geral: 2.395 aprovados, 82 subtestes, dois opt-ins ignorados e 55 falhas
  ambientais de sockets no sandbox. Reexecução dos módulos demo_ui/S38/S49 com
  sockets locais permitidos: 170 aprovados, incluindo todas as 55 falhas.
- Os dois opt-ins MiniLM/ONNX/FAISS foram executados separadamente: dois aprovados
  com fixtures autorais; nenhum documento real preparado ou indexado.
- Ruff, format (452 arquivos), mypy core (142) e extensão (3), compileall,
  1.575 links/âncoras e git diff --check aprovados.
- Oito referências de inventário/planos históricos consultadas mantiveram hashes.
  Fingerprint da ponte: `d4bdc576569935afce13c4a8f6ea24e57169d5592be4bb2e07445f4ceecdbed4`.
  Fingerprints correntes dos módulos herdados permaneceram iguais ao início;
  não substituem os fingerprints históricos vinculados às baselines originais.

## P0-A — composição prospectiva local

Baseline observada: `3cfb59053e6ff1d9b21ae538a0f32748c27b3fad`, main alinhada à
referência local origin/main e sem alterações antes da tarefa. Quality
`40933194499` é evidência anterior, não nova execução remota.

[Contrato](prospective-batch-v1.md), implementação `extensions/prospective_batch/`
e testes `tests/test_prospective_batch.py`. Inspeção direcionada confirmou
reutilização de RightsRecord, SnapshotCollector/ingest, PreparationService,
S48 build_index, s49.workflow.run, projeção por item functional_batch e storage
S39. As lacunas eram aprovação independente por fase e vínculo entre preparação,
índice e manifesto posterior, sem alterar o gate REAL_DOCUMENT da v1.

O módulo local usa decisões privadas PREPARE/INDEX/EXECUTE_SIMULATED por hash;
origem real não implica geração real. Nenhuma decisão humana P0-B foi emitida.
Somente fixtures autorais/TEST_ONLY foram usadas; encoder substituído na composição,
FAISS/grafo/parsers/SQLite reais. Não houve aquisição, documento real, GCP,
Recovery A, inferência remota, frontend ou execução científica.

Verificações desta implementação:

- Ruff e formatação globais, mypy do core (142 arquivos) e da extensão (3 arquivos).
- Compileall de src/tests/scripts e da nova extensão; diff sem whitespace inválido.
- Primeira regressão combinada: 388 passed, 1 skipped (modelo local S48 opt-in),
  1 falha ambiental de socket no teste histórico S49 loopback. O teste isolado
  passou ao executar fora da restrição de sockets; não houve endpoint remoto.
- Regressões P0-A finais: **57 passed**. Suíte completa local: **2.384 passed,
  82 subtests passed, 1 skipped**, em 399,05 s. O único skip é o modelo S48 opt-in;
  os testes loopback passaram com a permissão local adequada. Nenhum CI remoto.
- Validação documental: 1.557 links/âncoras, zero problemas. Frontend não alterado;
  seus comandos npm não foram repetidos neste incremento Python.

Comandos locais (venv Python 3.12):

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q tests/test_prospective_batch.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTHONPATH=src:extensions:experimental .venv/bin/mypy --follow-imports=silent extensions/prospective_batch
.venv/bin/python -m compileall -q src tests scripts extensions/prospective_batch
.venv/bin/python scripts/check_links.py
git diff --check
```

Os testes de loopback da suíte exigem permissão de sockets locais. Opt-ins de
modelos/rede não foram ativados. API Python prospectiva usa
`PYTHONPATH=src:extensions:experimental`; não há CLI LIVE ou download automático.

Fingerprint histórico S49 recalculado e preservado:
`ea17cb23e441fc5939d1c6dd719d3faac89b3b11c612fb99a0b2973ece001083`.
Fingerprint functional_batch v1 recalculado e preservado:
`0dc353b953bfcfedbef2e8d0fb9f5d53d6700ec64c284cb9dbe2635e8b75a4dc`.
Fingerprint prospectivo P0-A final:
`9edcad995e5dfb8dec7ff53ef8639fdb55fdcc9942402953dcd816a3273ad7fb`.
Nenhum arquivo desses componentes históricos foi modificado. Os recibos privados
históricos não foram reprocessados ou regravados; isso não é nova auditoria LIVE.

Pendências: P0-B precisa de seleção e direitos por artefato, decisões reais por
fase e manifesto congelado. Store-only prepara mas não atravessa o gate S48 de
exibição interna. Autenticidade humana e revogação externa dependem do operador;
hashes locais não são assinatura digital. Portal, feedback, S51 e Recovery A
continuam separados; sem commit, push ou publicação nesta implementação.

## Checkpoint de continuidade pós-reconciliação — 2026-10-29

O handoff externo `ARIES_HANDOFF_MESTRE_ATUALIZADO_2026-10-29(1).md`, não
versionado neste repositório, foi confrontado literalmente com AGENTS, arquitetura,
roadmap, ADRs, contratos, código e testes. SHA-256 do arquivo examinado:
`574e5c8a6c8d2bd45b5bb17be136ee8c4da173ef4dabccaa6bbd9761f80d0320`.
O handoff transporta contexto; não concede autorização operacional, científica ou
de publicação.

Baseline publicada observada: `a5340ce6b4caaafae038c3d087bfa9754e2a3824`,
branch `main` alinhada a `origin/main`; Quality `40924933410` anteriormente
confirmado como success. A composição `functional_batch` foi publicada nesse
commit depois do adendo histórico que ainda a classificava como não publicada.
Fingerprint S49 preservado:
`ea17cb23e441fc5939d1c6dd719d3faac89b3b11c612fb99a0b2973ece001083`.
Fingerprint da composição offline:
`0dc353b953bfcfedbef2e8d0fb9f5d53d6700ec64c284cb9dbe2635e8b75a4dc`.

| Frente | Estado corrente e limite |
| --- | --- |
| S47 | Integração offline histórica com fixtures autorais; não demonstrou lote real completo. |
| S48 | Embeddings locais e FAISS semântico exercitados offline; consumo técnico não prova benefício científico. |
| S49 v18 | A05/A06/A08 LIVE concluídos para uma entrada autoral, com grafo COMPLETE e VM TERMINATED; convergência computacional, não validação epidemiológica. |
| Integração offline v1 | Publicada e CI verificada; seis posições de manifesto, somente fixtures autorais, S49 SIMULATED, projeção privada read-only; REAL_DOCUMENT e LIVE rejeitados. |
| A09 | Baseline consultiva calculável para a identidade S34 elegível; extrações experimentais ficam NEEDS_HUMAN_REVIEW, sem score automático e sempre `alert_authorized=false`. Não há calibração científica para saídas generativas. |
| S50-A/S50-B | Projeção preparada; portal, autenticação e feedback auditável ainda pendentes. |
| S51-A/S51-B | Preparação e execução do Protocolo A pendentes e segregadas do lote técnico e da calibração histórica. |
| Recovery A pós-v18 | Independente e pendente; este checkpoint não autoriza readback ou mutação GCP. |

SCI-Q01–SCI-Q09 permanecem nas [perguntas canônicas](scientific-classification-preparation-v1.md#10-perguntas-ao-orientador)
e na [proposta pós-v18](scientific-evaluation-post-v18-proposal.md). S15/S17
definem tarefa e metas prospectivas, não resultados. Direitos, elegibilidade,
deduplicação, prevenção de vazamento, guia `NOT FROZEN`, S24 pendente e separação
entre irrelevância, abstenção, resposta inválida e erro operacional permanecem
obrigatórios. A05/A06/A08 têm evidência técnica limitada; A09 continua consultivo.

O Protocolo A é exploratório e executável independentemente do Protocolo B, com
referências e denominadores compatíveis. O Protocolo B continua confirmatório e
condicionado a direitos, referência independente, governança humana e aprovações.
Essa separação é diretriz do responsável e proposta acadêmica a discutir com o
orientador; não representa homologação presumida.

Próximos gates: admitir prospectivamente um lote real pequeno com direitos e
isolamento comprovados; integrar consulta S50-A; implementar S50-B sem transformar
feedback em gold automático; preparar e, quando autorizada, executar S51. Nenhum
S52 foi atribuído. Os registros abaixo permanecem históricos e não são reescritos
por este checkpoint.

## Integração funcional por lote — primeira etapa offline

Baseline `4e402bce1ebf6ba2c240327c4e3eff4dd5932cb9`, main limpa no início.
Implementação local em `extensions/functional_batch/`; [contrato e modelo](functional-batch-offline-v1.md).
Nenhum S52: S50 portal/feedback e S51 avaliação exploratória preservados.

O runner compõe ingestão e PreparationService existentes com o único grafo
S42/S48/S49 SIMULATED, valida seis posições e direitos/inventários por artefato,
persiste bundles privados e fornece projeção read-only. Rejeita REAL_DOCUMENT
mesmo com manifesto estruturalmente válido. Fixtures novas não são seis documentos
reais processados. Não há novo modelo, índice, grafo, supervisor ou endpoint.

Regressões específicas: **35 passed**, cobrindo admissão, versões/hashes, direitos,
colisões, política de isolamento contextual, erros individuais de preparação,
A05/A06/A08, abstenção/irrelevância, SKIPPED, projeção, revogação informada,
idempotência, concorrência, adulteração e reabertura sem processamento.
Teste de embeddings substitui somente Encoder.encode; FAISS, contratos,
ingestão, SQLite, grafo e parsers executam realmente offline.

Regressão inicial S47–S49 + lote: 204 passed, 1 skipped (modelo local opt-in),
1 falha ambiental PermissionError no socket loopback de teste S49. A suíte geral
foi então executada fora do sandbox, mantendo o bloqueio de rede externa dos testes.
As últimas mudanças de estado de admissão/revogação receberam novamente os 35
testes específicos. Suíte geral: **2.327 passed, 1 skipped, 82 subtests passed**,
em 350,40 s. O skip exige modelo local S48 opt-in; não é falha de integração.

Ruff/check e format aprovados; mypy core (142 fontes) e extensão (3 fontes)
aprovados; compileall aprovado; links/âncoras e diff whitespace aprovados.
Frontend preservado: 93 testes em seis arquivos e typecheck aprovados.

Fingerprint prospectivo da composição, por `fingerprint(functional_batch.workflow.implementation())`:
`0dc353b953bfcfedbef2e8d0fb9f5d53d6700ec64c284cb9dbe2635e8b75a4dc`.
Fingerprint histórico S49 continua
`ea17cb23e441fc5939d1c6dd719d3faac89b3b11c612fb99a0b2973ece001083`.
Os 259 arquivos do inventário v18, 208 do inventário pós-v16 e 24 do v17 foram
conferidos sem divergência. `s49.verification.inspect` reabriu a v18 com código
original inalterado: COMPLETE, 3 chamadas, TERMINATED. Trata-se de revalidação
histórica, não de leitura administrativa atual nem de nova execução.

Nenhum texto real, recibo, grant preenchido ou completion foi adicionado ao Git.
Outputs de teste ficam temporários/privados. Índice vazio, sem commit/push ou CI
remoto. Recovery A continua pendente; nenhuma GCP, SSH/IAP ou geração ocorreu.
Admissão real futura exige direitos, inventários completos, grupos curados e
índice autorizado; não é concedida pelo rótulo TEST_ONLY nem por testes verdes.

## S49 pós-v18 — fechamento técnico e proposta científica

[Fechamento](s49-v18-technical-closure.md): reabertura canônica confirmou grafo
COMPLETE, três agentes LIVE SUCCEEDED, checkpoints e shutdown TERMINATED. Foram
inventariados 259 arquivos v18; 208 v16 e 24 v17 também preservados. A reprodução
CLI com o recibo real e fronteira execute substituída confirma a busca de campo
inexistente no resumo; nenhuma correção de produção ou nova geração neste incremento.

[Proposta científica](scientific-evaluation-post-v18-proposal.md) complementa os
contratos existentes, com 30 documentos novos propostos e gates humanos explícitos.
O readback GCP deste incremento é somente leitura; Recovery A será apresentada
separadamente para aprovação. Nenhuma remoção de scheduling, START ou SSH.

Verificação proporcional documental: reabertura dos artefatos efetivos, reprodução
CLI offline, rejeição canônica da autorização já consumida, inventários históricos,
fingerprint de software inalterado, links e `git diff --check`. Sem mudanças em
código/configuração; suíte completa de runtime não repetida neste fechamento.

Revisão documental subsequente separou Protocolo A exploratório de Protocolo B
confirmatório, removeu o balanceamento positivo/negativo sem gold e inventariou
15 componentes contra código/testes/execuções. A lacuna principal é a esteira sobre
documentos reais autorizados; nenhum resultado v18, software ou artefato privado foi
alterado. Revisão mantida no working tree para aprovação antes de novo commit.

## S49 — RCA do contrato A06 após v16

[Relatório forense](s49-a06-contract-rca-v16.md): reabertura original confirmou
A05 SUCCEEDED, A06 INVALID_RESPONSE e A08 SKIPPED; ABORTED/GRAPH_INCOMPLETE,
duas respostas LIVE, shutdown TERMINATED. Foram inventariados 208 arquivos v16
antes da alteração. Requisição reconstruída idêntica e resposta original
reproduziram INVALID_LITERAL_EVIDENCE/INVALID_EVIDENCE_SCHEMA. Cópias offline
revelaram também uncertainty null; não houve reparo de resultados históricos.

Readback somente leitura de 29/10 às 01:20:35 UTC: TERMINATED, zero operações,
firewall esperado e scheduling residual 28/10 23:36Z/STOP. Recovery Plan privado
preparado/reaberto, A PENDING; nenhuma mutação, START, SSH, inferência ou v17.

Validação: suíte completa **2.295 passed, 82 subtests passed, 1 skipped**
(opt-in de modelo local S48), em 394,63 s. Regressões finais dirigidas A06,
diagnóstico e checkpoints: **28 passed**. A rodada inicial restrita apresentou
55 PermissionError de sockets (2.239 passed); a repetição autorizada com loopback
permitido passou integralmente, sem cloud. Ruff/check e format, mypy core
(142 fontes) e S49 (15 fontes), compileall, pip check, 1.501 links/âncoras e
`git diff --check` passaram. Mypy ampliado inicialmente precisava de MYPYPATH
para os módulos experimentais; com src:extensions:experimental não houve erro.

O novo request A06 reconstruído com os artefatos efetivos tem 6.457 caracteres,
abaixo de 16.000. Modelo/parâmetros/timeouts preservados. Fingerprint prospectivo:
`ea17cb23e441fc5939d1c6dd719d3faac89b3b11c612fb99a0b2973ece001083`.
Verificação byte a byte: 208 arquivos v16, 77 v15 e inventário anterior de 248
arquivos íntegros (conjuntos podem se sobrepor). Verificador, checkpoint A05,
journal e observador foram reabertos com o código original. Código/contratos
históricos, respostas e aprovações não foram editados. Diff público auditado:
onze arquivos de código/testes/documentação, sem artefatos privados ou segredos.
Commit local de fechamento autorizado; push/CI remoto dependem de aprovação
independente. Nenhuma promoção científica ou preparação v17.

## S49 — observabilidade e checkpoints após v15

A [decisão prospectiva](s49-supervisor-observability-v1.md) mantém o supervisor em
foreground e observa seu canal por processo separado, limitado ao teto. A perda
do launcher ou observador bloqueia gates seguintes; watchdog e STOP não foram
alterados. O observador não pode determinar o sinal/exit code do pai: EOF é
inconclusivo e ausência de recibo não é sucesso. Checkpoints A05/A06/A08 privados
são reabertos após parser e não substituem grafo/recibo S41/readback final.

Readback administrativo de 28/10 às 13:55:38 UTC confirmou VM exata TERMINATED,
zero operações, scheduling residual 13:26Z/STOP e firewall esperado. Recovery
Plan canônico privado foi preparado e validado; não houve remoção, START, SSH ou
geração. Os 77 arquivos históricos v15 continuam intactos. O commit pós-v15
`b4ce29e904f0bb25fb8122804baf50a9b2092f41` foi preservado.

Validação final: **2.283 testes e 82 subtestes passaram; 1 skip** opt-in do modelo
local S48. Regressões dirigidas S49/temporais: **112 passed**. Ruff, formatação
(427 arquivos), mypy core (142) e cinco módulos alterados, compileall, pip check,
1.494 links/âncoras e `git diff --check` aprovados. A primeira rodada completa
identificou uma fixture de concorrência que passava Mock em vez de hash para
spawn; corrigida sem remover a asserção de exclusividade. Loopback exigiu execução
fora da restrição de socket do sandbox. Nenhuma fronteira cloud foi usada por testes.
Fingerprint final: `6538f74322a9269cff351ea1d966e6d3489d66c42ccc40fe202ac33ef73cdc74`.

## S49 — forense do supervisor após v15

A sessão privada v15 de 28/10/2026 alcançou A05 generativo HTTP 200 e usage
2.897/269 tokens, mas o journal termina após `request_sent` de A06. Não há
resposta/timeout A06 nem recibos finais do grafo e do supervisor. O STOP/readback
independente confirmou a VM `TERMINATED`; o scheduling consumido permanece.
[A reconstrução forense](s49-v15-supervisor-forensics.md) separa fatos e hipóteses:
o instante/código/sinal de saída do supervisor não foi registrado. Testes TEST ONLY
reproduzem A06 com timeout regular e perda do processo controlador por sinais;
nenhum deles prova a causa histórica. A única correção prospectiva normaliza a
ausência do recibo S41 em `SESSION_RECEIPT_UNAVAILABLE`, sem fabricar resultado.
RCA inconclusiva, Recovery A futura e nova autorização B pendentes. Nenhuma GCP,
SSH ou geração ocorreu nesta auditoria.

## S49 — convergência do contrato de autorização pós-v13

Em 27/10/2026, a v13 foi preservada como `NO_GO_BEFORE_MUTATION`: a referência
opaca do Shutdown Plan terminava em `EXPLICIT_APPROVAL_PENDING`, enquanto a
emissão manual do recibo a alterou para `EXPLICIT_APPROVAL`. O comparador exato
S43 bloqueou corretamente antes de cloud mutation, `execution-intent`, START ou
geração. A [RCA](s49-authorization-contract-rca.md) demonstra que a segunda
string não era produzida por código versionado e que `PENDING` era parte do
identificador estável, não transição automática de estado.

A correção prospectiva mantém igualdade literal, adiciona binding neutro para
planos novos, helper que copia a referência selada após decisão humana e
validação cruzada dos quatro recibos efetivos antes da fronteira GCP. Sessão,
dossiê, software, grant, limites, hashes, principal, expiração e consumo são
verificados. Checkpoint pendente não substitui aprovação; marcador `used-*`
bloqueia reutilização. Nenhum plano ou recibo histórico foi modificado.

Validação dirigida: 130 cenários S49 passaram, incluindo o transporte loopback
repetido fora da restrição de socket; regressões S41/S42/S43/S49 adicionais:
390 passaram. A suíte backend no sandbox produziu 2.218 aprovações, 82 subtestes,
1 skip opt-in e 55 `PermissionError` exclusivamente em sockets locais; os 55
casos passaram na repetição autorizada dentro de 67 testes dos mesmos arquivos,
totalizando 2.273 casos backend aprovados. Ruff/format (423 arquivos), mypy core
(142 fontes) e módulos S49 alterados, compileall, pip check, links (1.488) e diff
check passaram. O aviso de cache pip sem permissão não representa dependência
quebrada.

Não houve GCP, SSH/IAP, inferência, v14, autorização B, commit remoto ou CI.
Último estado administrativo observado no fechamento v13: VM `TERMINATED`, zero
operações e baseline limpa; não foi reconsultado nesta correção. Modelo, prompt,
parser, RAG, grafo e ciência permaneceram intactos.

## S49 — forense pré-grafo pós-v11

2026-10-27. Baseline `073eaf6f3d5dd63dd0acf41ff6005f4472af474b`;
[análise completa](s49-pregraph-forensic-v11.md). V11 parou após active-seen,
sem confirmação RUNNING pelo controlador, SSH, worker ou geração. Logs locais
preexistentes do SDK comprovam falhas DNS para a API administrativa durante a
sessão; a primeira consulta interrompida não preservou sua exceção específica.
O cleanup podia substituir a causa e o finally S41 sobrescrevia reason com
SHUTDOWN_UNCONFIRMED. A correção preserva primeira falha, etapa e resultado de
shutdown separadamente, em evidências privadas seladas e limitadas. Schema
histórico do recibo, grafo, modelo e parser permanecem intactos.

GCE deferredStop levou 132,912 s; readback TERMINATED ocorreu 54,647875 s após o
teto. Isso não é encerramento bem-sucedido dentro de 40 min. Propõe-se margem
futura de pelo menos 180 s, sujeita à revisão e aprovação, sem garantia absoluta
de latência cloud e sem alterar planos anteriores. Nenhum scheduling foi limpo;
o valor de 27/10 às 14:38:30Z/STOP permanece apenas como observação histórica.

Validação: backend completo **2245 passed, 1 skipped, 82 subtests passed**
(283,74 s). O skip é o teste opt-in de modelo local S48. O entrypoint completo
passou em dez cenários, incluindo loopback, spawn e transporte TEST ONLY.
A primeira execução em sandbox teve bloqueio de socket loopback e uma falha no
cenário parse, cuja causa isolada não foi preservada. Ambos os casos passaram
na repetição com fonte estabilizada e permissão de loopback. Nenhum teste foi removido ou afrouxado.
Regressão final S41/S42/S43/S49: **376 passed** (111,60 s). O endurecimento
final do verificador do suplemento foi revalidado por testes direcionados de
lineage e schema adulterados.
Ruff e format (418 arquivos), mypy core (142 módulos), mypy dos seis módulos de
produção afetados, compileall ampliado e pip check passaram. Links (1476 referências locais) e diff passaram no fechamento. Não foi necessário executar frontend inalterado.

O verificador original extraído de `073eaf6f` reabriu a v11 com zero calls,
SHUTDOWN_UNCONFIRMED e operational_shutdown_verified=false. Os **248 arquivos**
privados fingerprintados antes da alteração mantiveram seus hashes. O inventário
sanitizado dos logs SDK permanece em armazenamento privado ignorado pelo Git.
Não houve consulta/mutação GCP, SSH, inferência, nova janela ou autorização nesta
investigação. Commit exclusivamente local; publicação depende de autorização
independente. Sem push ou CI remoto. LIVE NOT AUTHORIZED; avaliação científica
NOT PERFORMED; A09 não promovido.


## S49 — correção temporal prospectiva após v8

Em 26/10/2026 a auditoria reconstruiu a chamada prematura de v8, às
14:29:36.767064 UTC, antes do início permitido às 14:30. O operador deveria ter
invocado o entrypoint somente dentro da janela. A reprodução corrigiu o relato
inicial: o primeiro gate determinístico é DEADLINE_MISMATCH em S42.open, antes
de start_gate. A janela relativa S41 produziu STOP 23,232936 segundos anterior
ao STOP absoluto S43. O finally converteu o NOT_OPENED do controlador em
UNCONFIRMED e ocultou a causa. Não há stderr original para afirmar que
SESSION_START_NOT_YET_AUTHORIZED foi a exceção efetivamente capturada.

A correção em S49 antecipa janela/reserva para antes de scheduling e reserva
exclusiva; o callback S41 opt-in repete a checagem antes de output/used-marker.
O claim local append-only antes da mutação impede duas tentativas concorrentes.
Sem START_INTENT, o controlador fecha apenas seu watchdog e retorna NOT_OPENED.
Com START_INTENT, inclusive timeout de start, STOP e readback continuam obrigatórios.
Verificadores rejeitam NOT_OPENED associado a geração. Modelo, parser, prompts,
grafo, RAG, contratos científicos, dependências e workflow CI não mudaram.

A primeira versão da limpeza pré-claim afetou nove testes legados S41 que exigem
zero closes quando o preflight rejeita. A correção restringiu esse comportamento
ao callback prospectivo; os testes originais foram preservados e passaram.
Uma execução inicialmente limitada pelo ambiente não abriu o socket loopback do
teste HTTP S49 (PermissionError); a suíte com permissão local foi executada sem
relaxar checks ou realizar acesso GCP. A prova integrada concreta mantém
preflight/open/close, supervisor, worker spawn, grafo e parser reais; somente
administração, guest, HTTP e embeddings são fronteiras TEST ONLY.

O recibo v8 foi reaberto usando o código original 8eeef2c em snapshot local
temporário: status SHUTDOWN_UNCONFIRMED, calls=0, nenhum arquivo de resultado.
Seu estado histórico não foi reescrito. O inventário anterior do trabalho contém
152 arquivos privados v3–v8; todos permaneceram com SHA-256 idêntico após a correção.

Readback somente leitura em 26/10 às 15:27:37 UTC confirmou instance ID
6304499999093095626, TERMINATED, zero operações pendentes e scheduling
15:08:30Z/STOP. Fingerprint observado
8260d240c9ae488de826f70b2911e084d70802a573a97adafb8e47dcb7b7b5f8;
baseline projetada limpa
b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373.
A recuperação A anterior não se repete: esse scheduling requer novo plano e nova
aprovação. Nenhuma mutação GCP, SSH, start ou inferência ocorreu neste trabalho.

O responsável escolheu para revisão 26/10 às 16h20 BRT (19h20 UTC). A proposta
v9 independente preserva 40 min, US$1, até três chamadas condicionais, 60.000 tokens
totais, 1024 tokens de saída/call, HTTP180s/worker185s, temperatura0/seed37 e zero
retries/fallback. STOP19:53:30, GCE/watchdog19:58:30, teto20:00, incidente até20:05
UTC. Escolha da janela não é autorização. Recovery Plan e baseline limpa
prospectiva não comprovam recuperação executada; grants exigem adoção nova.
Hashes e aprovações ficam privados; A/B permanecem pendentes.

[Auditoria e matriz](s49-final-readiness-audit.md) documentam causa, ordem,
concorrência, fronteiras e limites. A publicação de engenharia não promove
A05/A06/A08 LIVE, A09 ou avaliação científica.

Checks finais locais desta correção:

| Verificação | Resultado |
| --- | --- |
| Regressões temporais/ownership/CLI concretos | 20 passed |
| Suíte backend completa após correção | 2214 passed, 82 subtests, 1 skipped opt-in local; 302,74 s |
| Ruff check / format | PASS; 413 arquivos |
| mypy canônico | PASS; 142 fontes |
| mypy S41/S42/S49 com MYPYPATH explícito e follow-imports=silent | PASS; 23 fontes |
| compileall src/tests/scripts/extensions/experimental | PASS |
| pip check | PASS; nenhuma dependência quebrada |
| Links e âncoras | 1466; zero problemas |
| git diff --check e auditoria de privacidade | PASS; nenhum artefato privado no conjunto |

Quality permanece sem deploy/GCP; jobs Python e frontend são verificados no SHA
publicado. O resultado remoto é evidência externa posterior, não inferido destes
checks locais. Frontend não foi modificado nem reexecutado localmente neste escopo.

## S49 v6 — recuperação A concluída; sessão B pendente

Em 25/10/2026 às 19:48:59 UTC, após aprovação explícita somente de A, o guard
administrativo existente removeu o scheduling consumido `16:38:30Z`/STOP.
Identidade, TERMINATED, ausência de concorrência e fingerprints foram revalidados
antes da única mutação; readback independente comprovou ausência de terminationTime,
instanceTerminationAction e maxRunDuration, baseline limpa
`b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373`, VM exata
TERMINATED e zero operações pendentes. Aprovação, intent e recibos privados foram
gravados exclusivamente e reabertos; autorização A consumida, não repetir.

B foi explicitamente mantida pendente para revisão. Não foram criadas aprovações
de sessão/graph/shutdown; nenhum novo scheduling, start, SSH ou geração ocorreu.
Os hashes prospectivos permanecem inalterados. A janela v6 não concede execução
automática: B e preflight real continuam obrigatórios; não reutilizar horários
vencidos. Nenhum commit, push ou CI foi realizado nesta recuperação.

## S49 — prova integrada do módulo operacional e preparação v6

Baseline local: `main`/`origin/main` em
`8eeef2c8744f8443b3463462a827d5c15bed21ef`, índice vazio. A correção publicada do
entrypoint permanece suficiente; não foi encontrado novo defeito de produção.
A lacuna de cobertura foi fechada por teste que inicia o comando real
`python -m s49.operational_driver` em subprocesso, atravessa supervisor S41,
spawn/Pipe, grafo, parser, persistência e verificação. Fronteiras cloud, embeddings
e respostas HTTP são TEST ONLY. Três filhos distintos executam A05/A06/A08;
falha de transporte interrompe dependentes, wrapper inseguro é rejeitado antes de
efeitos e repetição não abre nova sessão nem gera novamente.

Checks desta execução, em 25/10/2026:

| Verificação | Resultado |
| --- | --- |
| Novos casos do módulo operacional | 3 passed |
| Suíte backend completa | 2194 passed, 1 skipped opt-in local, 82 subtests; 292,36 s |
| Ruff check/format | PASS; 411 arquivos |
| mypy canônico | PASS; 142 fontes |
| mypy S49 com MYPYPATH=src:extensions:experimental e follow-imports=silent | PASS; 11 fontes |
| compileall, pip check, diff check | PASS |
| Links/âncoras | 1461; zero problemas |
| Frontend | Não executado novamente; nenhum arquivo afetado |

A tentativa inicial da suíte no sandbox falhou ao criar socket loopback
(`PermissionError` em `test_demo_ui`); a execução completa acima teve permissão
para sockets locais. O teste HTTP S49 encontrou a mesma restrição no sandbox.
Uma invocação suplementar de mypy com PYTHONPATH, mas sem MYPYPATH, não localizou
os módulos experimentais tipados; o comando com caminho de fontes explícito passou.
Nenhum código ou check foi relaxado para contornar essas condições ambientais.

Readback administrativo somente leitura às 19:42:25 UTC confirmou VM/instance ID
exatos, TERMINATED, zero operações pendentes, billing ativo e scheduling consumido
`2026-10-25T16:38:30Z`/STOP. Recibos selados v3/v4/v5 continuam íntegros e abortados
com shutdown TERMINATED. Não houve revalidação histórica com software novo, nova
mutação, SSH ou geração. O dossiê v6 foi preparado para 21:00 UTC/18h BRT, até
40 min/US$1/três chamadas condicionais, sem retries/fallback. Tarifa histórica
não reconfirmada; custo faturado não observado.

Os hashes prospectivos e os inputs foram reabertos. Preflight concreto passou
em TEST ONLY sobre os artefatos efetivos, baseline limpa projetada e aprovações
somente em memória. STOP lógico21:33:30, watchdog/GCE21:38:30, teto21:40; janela
de incidente até21:45 não estende sucesso. Aprovações A/B reais PENDING, diretórios
de execução/auditoria ainda inexistentes. Dossiê, planos e registros continuam
privados/ignorados. Nenhum commit/push/CI novo neste checkpoint de autorização.
**ENGINEERING VERIFIED OFFLINE / LIVE AUTHORIZATION PENDING; SCIENTIFIC EVALUATION
NOT PERFORMED.** Não promover A05/A06/A08 LIVE, A09 ou gates científicos.

## S49 — tentativa LIVE v5 abortada antes do transporte

Em 2026-10-25, a sessão privada `s49-live-graph-20261025T160000Z-v5` executou
recovery autorizado, baseline limpa, GCE STOP, watchdog, `START_INTENT` e uma
única inicialização. `resourceStatus.scheduling.terminationTimestamp` foi
validado; SSH/IAP ficou pronto na terceira tentativa limitada. `/health` observou
503 oficial de loading e depois 200; `/v1/models` autenticado confirmou
`gpt-oss-20b`.

O operador iniciou o fluxo por `/tmp/s49_preflight_and_execute.py --execute`, que
chamava o código versionável mas não possuía guarda `__main__`. O filho `spawn`
reimportou o wrapper e repetiu `execute`; o gate `OUTPUT_MUST_BE_NEW_AND_INDEPENDENT`
falhou corretamente antes do `HttpTransport`. A05 persistiu
`OPERATIONAL_ERROR/EXECUTOR_FAILED`, A06/A08 `SKIPPED`; um slot lógico, zero
resposta, usage, retry ou fallback. Não há evidência de POST ao modelo.

O supervisor terminou `ABORTED/GRAPH_INCOMPLETE`, `calls=1`, em 348,891 s. Seu
recibo lógico é `789c6d8f227625145023c98a2c9de95401d32a7ed51ad1bd1c18a6bb2a7d5519`.
STOP confirmou `TERMINATED` às 16:06:25 UTC; readback independente confirmou a
instância `6304499999093095626`, scheduling `16:38:30Z`/STOP e zero operações
pendentes. Recibos privados foram reabertos sem reexecução.

Correção mínima: `s49.operational.execute` agora exige que o processo principal
seja `s49.operational_driver` antes do preflight/mutações. Testes rejeitam `None`,
`__main__` e wrapper privado, aceitando somente o entrypoint versionável. A sessão
v5 e suas autorizações estão consumidas. Não houve nova tentativa.

## S49 — falha contextual LIVE v4 e correção prospectiva offline

Em 2026-10-24, a sessão privada `s49-live-graph-20261024T183500Z-v4`
executou o entrypoint versionável e uma chamada A05 LIVE. S48 recuperou dois chunks,
ambos foram incluídos e enviados ao endpoint; `gpt-oss-20b` respondeu em 124,806 s
com 2.646 tokens de prompt e 298 de completion. O modelo retornou um par contextual
que não era nenhum dos pares permitidos nem outro campo/hash dos chunks. O parser
reproduziu `INVALID_CONTEXT_REFERENCE`; A05 persistiu
`INVALID_RESPONSE/RESPONSE_REJECTED`, A06/A08 `SKIPPED`, grafo
`GRAPH_INCOMPLETE`, sessão `ABORTED`. Não houve retry/fallback. STOP e readback
independente confirmaram a VM exata `TERMINATED`, zero operações pendentes.

A identidade documental e a estrutura externa da classificação estavam presentes;
o transporte preservou a resposta. Logo, não houve erro de serialização nem
referência originada do índice. O fato comprovado é invenção/recomputação de um
par pelo modelo. O motivo interno não é observável. O prompt anterior mostrava os
pares dentro dos objetos completos de chunk e usava uma instrução genérica; essa
ambiguidade de apresentação é a hipótese operacional corrigida.

Patch mínimo:

- contrato `s49-exact-context-reference-v2`;
- `allowed_context_references` como projeção canônica `[{id,sha256}]` no envelope;
- instrução de cópia literal, sem cálculo/substituição, permitindo `[]`;
- recomposição e comparação da allowlist antes de qualquer POST;
- parser estrito existente preservado, sem fuzzy match, descarte ou reparo.

Validação offline: referências válidas aceitas; desconhecidas, ID/hash divergentes,
duplicadas, ausentes, incompletas e malformadas rejeitadas; allowlist adulterada
bloqueada antes da geração. `LiveExecutor`, worker `spawn`/IPC, `HttpTransport`,
completion e parser atravessaram servidor HTTP somente loopback com allowlist não
vazia. A rota completa A05→A06→A08, offsets, negação, irrelevância, abstenção,
falhas/downstream `SKIPPED`, persistência exclusiva e reabertura permaneceram
válidos. Suíte S49: **67 passed**. Regressão S41–S49: **487 passed, 1 skipped**
(modelo local opt-in). Suíte canônica: **2.187 passed, 1 skipped e 82 subtests**.
Esses testes usam respostas controladas e não são evidência de nova inferência LIVE.

Ruff check/format (410 arquivos), mypy canônico (142 fontes), mypy S49 (11
fontes), compileall, pip check, 1.459 links/âncoras e `git diff --check` passaram.
Uma invocação suplementar de mypy sobre todas as extensões em conjunto apontou
somente `unused-ignore` preexistente em `s48.embedding` para o import sem stubs de
onnxruntime; S49 não apresentou erro e o comentário não foi removido fora do escopo.

Nenhum artefato v4 foi alterado. O novo software/prompt muda fingerprints; dossiê,
planos e autorizações v4 estão consumidos e não podem ser reutilizados. O scheduling
consumido permanece configurado e exige Recovery Plan próprio. Nesta correção não
houve GCP, SSH/IAP, geração, commit, push ou CI remoto. Estado:
**CONTEXT REFERENCE FIX VERIFIED OFFLINE / READY FOR NEW LIVE AUTHORIZATION**.

## S49 — tentativa LIVE supervisionada abortada

**ABORTED / GRAPH_INCOMPLETE — SHUTDOWN VERIFIED / LIVE GENERATION NOT VERIFIED.**
Em 24/10/2026, a sessão privada `s49-live-graph-20261024T163000Z-v3` foi executada
sob dossiê e autorizações hash-bound. A recuperação administrativa terminou às
16:27:08 UTC; o workflow iniciou às 16:30:40 e encerrou às 16:35:34 UTC, em
293,566 s. Houve uma inicialização e um slot de chamada consumido, sem retry.

O StateGraph executou preparação e retrieval S48. Dois chunks autorais foram
incluídos na mensagem A05, com contexto SHA-256
`2073ee3b15c145d7a1740611db51fb7bc11291031551514ac2b7a45c93ab6f55`.
O processo `spawn` reimportou o driver efêmero privado sem guarda de entrypoint e
tentou novamente o preflight; o gate de exclusividade rejeitou corretamente o
diretório de auditoria já criado. O worker terminou antes de produzir resposta,
usage, `access` ou citação. A05 = `OPERATIONAL_ERROR/EXECUTOR_FAILED`; A06 e A08 =
`SKIPPED`. Não há evidência confirmada de POST ao endpoint ou geração do modelo.

O recibo supervisor tem hash lógico
`744b6937664fca9ea2bf0b163b9645f21cfdb085fa649e7030cb35181442e8a1`,
`reason=GRAPH_INCOMPLETE`, `calls=1` e `shutdown=TERMINATED`. Reabertura em outro
processo validou hashes, lineage, estados por agente e encerramento. Readback GCP
de 16:36:20 UTC confirmou instance ID `6304499999093095626`, `TERMINATED`, zero
operações pendentes e scheduling `2026-10-24T17:08:30Z`/STOP ainda configurado.
Recibos, autorizações, entrada, contexto e respostas permanecem fora do Git.

As autorizações foram consumidas. Não realizar retry. Uma nova sessão exige revisão
do driver, novos fingerprints/planos, janela e autorizações. Nenhuma avaliação
científica, alerta, S50/S51, commit, push ou CI remoto foi executado.

## S49 — auditoria final direcionada

**READY_FOR_AUTHORIZATION técnico offline; autorizações operacionais PENDING.**
[Matriz dos oito pontos](s49-final-readiness-audit.md). Auditoria local de
24/10/2026, sem nova consulta/mutação GCP, start, recuperação, SSH ou geração.

Correção comprovadamente necessária em `s49.verification` e CLI: a consulta simples
expõe graph_status, estados/proveniências por nó e shutdown não verificado; opção
--session exige o supervisor. Revalidação acrescenta observações S41, ordenação
temporal, status/shutdown, contagem completa e vínculo de autorização/lifecycle.
TERMINATED SIMULATED não vira evidência operacional. Nenhuma mudança de prompt,
parser, modelo, parâmetros, grafo, propósito ou identificador persistido.

RAG: S49 retrieval_consumed significa envio confirmado ao endpoint. S48 mede
varredura textual instrumentada por outros campos; não são booleanos equivalentes.
As referências da demo são SIMULATED. A08 é sumarização extrativa orientada por
modelo; s49-contextual-llama identifica adaptador, não pesos Meta Llama. Modelo
gpt-oss-20b e backend llama.cpp permanecem separados e fixados.

42 testes S49 passaram (10,97 s); 134 regressões S41/S48/S49 passaram (43,85 s).
Ruff check/format (409 arquivos), mypy core/extensões pertinentes (179 fontes) e
compileall passaram. Suíte completa de 2.157 + 82 subtestes pertence ao fechamento
anterior; não foi reapresentada como execução posterior a esta correção localizada.
Nenhum check foi enfraquecido. CLI/reabertura atuais não executam agentes nem rede.

233 arquivos do software anterior foram arquivados privadamente antes da edição.
Seis bundles S49 e plano antigo reabertos com essa versão, sem atualizar fingerprints.
O código atual rejeita o plano antigo com S49_PLAN_MISMATCH. Registro de substituição
em `data/s49-final-readiness-audit-20261024/supersession.json`, fora dos artefatos
históricos; nenhum grant, recibo ou autorização anterior foi reescrito.

Novo dossiê: `data/s49-live-graph-20261024T170000Z-audit-v2/REVIEW.md`.
Mesma entrada/contexto/parâmetros/limites e janela proposta 17:00–17:40 UTC;
STOP17:33:30, GCE17:38:30, incidente até17:45. Hashes anteriores são obsoletos
para execução, não consumidos nem autorizados. Tarifa atual continua não reconfirmada.

| Artefato v2 | SHA-256 |
| --- | --- |
| Dossiê | 1ded843f2ebab96586b381abb8cfed7ca3babb79e8639e3a2176d68ca1fb3a67 |
| Recovery Plan | 47916d5858338dbeda5a78ef5a4d4ad9c53576b9e2a37dff7d21fad7f4df4a5b |
| Shutdown Plan | 51ec44ade23505294a2684c2b2ed494a199c727f585a388e66cb1a18b8172152 |
| Config | 464d3899d6a8718c9d475c934b03363f56a4aed89df5614aed7b722f217b3c7a |
| Graph Plan | 524122c1d55bf390dbe94dd35a1bf7054f464abb5550f25693fb20f5bfcfeed3 |
| Software | 06f54f94cc4e0488bb445b88432ce30498328886b76f0b85ab991d034feac440 |

Preflight concreto v2 PASS apenas como teste offline com artefatos efetivos,
respostas administrativas gravadas e aprovações TEST ONLY em memória. Lease
17:38:30→17:40, 90s. Outputs operacionais inexistentes; não há aprovação real.
Readback11:54 UTC preservado como evidência anterior, não como estado atual.
Futura execução exige novas aprovações específicas, readback/preflight atual,
recuperação independente e margem temporal suficiente. Sem commit/push/CI.

O registro a seguir é histórico do fechamento anterior e seus hashes foram
substituídos prospectivamente pela tabela acima, sem apagar evidência.

## S49 — convergência generativa offline

**INTEGRATED / VERIFIED OFFLINE; LIVE IN GRAPH NOT EXECUTED.**
Baseline main/origin/main `1a339819383fab8bb90aa1146a2faec5859112ae`, árvore e índice
inicialmente limpos. [Contrato S49](s49-generative-convergence-v1.md), ADR-049.
Novo executor/portas A05/A06/A08 compõem o mesmo grafo S42 pelos hooks S48, com
mensagens/parser S43/S37-v2, normalização/prioridade S47 e supervisor S41. Nenhum
novo banco, framework, dependência, segundo grafo ou infraestrutura. Hooks opcionais
S41/S42 preservam defaults; fingerprints prospectivos são novos, não retroativos.

### Demonstração e reabertura

Diretório privado `data/s49-demo-final-20261024`: uma entrada autoral com negação,
um documento contextual autoral, encoder MiniLM ONNX real local. Baseline real no
mesmo PreparedDocument. A05/A06/A08 SIMULATED: classificação relevant, três menções
e um evento textual negado, resumo literal selecionado. A07 lexical complementar;
A09 NEEDS_HUMAN_REVIEW, score=null, alert_authorized=false. Dois chunks citados e
validados por nó; nenhum foi enviado ao endpoint, retrieval_consumed=false.

| Controle | Estado | Hash lógico |
| --- | --- | --- |
| Sem RAG | COMPLETE | 2c8891dcb38b432b3e4f9851b07ceaa67e8e94bc9a3b59168df47436b31d9f35 |
| RAG semântico | COMPLETE | 5e35a32319fed217919278e6c10e82553265002188556f64b5d504d6864b6aa7 |
| Índice vazio | COMPLETE | 7e3cac349cbdfa7b37e904ed41b40efb3193622eea777230a8f87655455e977c |
| Contexto indisponível | FAILED esperado | e5afcafd5d1221cecb8ca8546619bea4899eb9e87dcf6fdb5a847e947692a34d |
| Resposta inválida | FAILED esperado | 7187354f0276a3b906f76f915f3734a4541a0b8842ea4aa99ee82c6d15cce95d |
| Repetição RAG | COMPLETE | 5e35a32319fed217919278e6c10e82553265002188556f64b5d504d6864b6aa7 |

Seis consultas em processos independentes bloquearam grafo, preparação, embeddings,
FAISS e executores por sentinelas. Hashes físicos permaneceram iguais durante a
reabertura; repetição lógica idêntica. Resultados preliminares/incompletos ficaram
preservados em diretórios próprios, sem sobrescrita. A correção canônica tupla/lista
no estado S48 resolveu incompatibilidade de roundtrip JSON, sem alterar conteúdo.

### Históricos e leitura administrativa

Reabertura S41 com código original `82c43d6` confirmou COMPLETE, três chamadas e
TERMINATED. Tentar o verificador S48 atual falhou corretamente por fingerprint:
duas adições posteriores em src/config, não alteração do recibo. Não contornar esse
gate; usar Git archive original. Verificador original S48 reabriu 12 bundles.
S43 recibo selado: READY_NO_GENERATION, TERMINATED, generation_calls=0. Inventário
de 101 arquivos S41/S43/S48 idêntico antes/depois da revalidação. Relatório privado
`data/s49-history-audit-20261024/report.json`; preservação não implica nova execução.

Leitura administrativa em **2026-10-24T11:54:00Z** confirmou instância numérica
6304499999093095626 TERMINATED, nenhuma operação zonal pendente, scheduling
consumido `2026-10-22T20:53:30Z`/STOP. Fingerprint scheduling
`7e7260f0227c6d71e415a4e2442642725f5913f75fdb76e7468c9118dcb3d63c`;
baseline `b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373`;
firewall `bb298e7033e7823aad0a8935524f7b750cc442d752057b821eea060472471254`.
Nenhuma mutação, SSH ou geração. Runtime/modelo atuais não observados no guest
desligado; expectativas históricas devem ser atestadas na futura sessão.

### Planejamento prospectivo e gates

Dossiê privado `data/s49-live-graph-20261024T170000Z`, proposta do responsável para
24/10 às 14h BRT: start17:00, STOP17:33:30, GCE/STOP17:38:30, teto17:40 e
acompanhamento de incidente até17:45 UTC. Uma inicialização, até40min/US$1,
até três tarefas sobre uma entrada autoral, zero retry/fallback. Tarifa não
reconfirmada; US$0,70+0,30 é limite/margem propostos, não custo observado.

| Artefato | SHA-256 |
| --- | --- |
| Dossiê | d3e39cb1915bc48a7b2163391d49f22d2b1ce1655139881bbf9da8e9e995f24d |
| Recovery Plan | 14a0e6bb05381affcdcae93949c96a34092a39e5ea610411beb45006b44e453b |
| Shutdown Plan | b639f56fb92dcabca3aa200ba59afbff69c83f933eb47755fd27308880832222 |
| Config | ab30295e08768c07c7942081f766a3d220c381e34594fc56b22c9421e97d15d6 |
| Graph Plan | b00de5343054c7f2763f1bab4733f4b5bfff26a860cbb38ca324f3977c8d9bdc |

Preflight de composição PASS sobre esses artefatos efetivos, com respostas
administrativas gravadas e aprovações **TEST ONLY em memória**, sem criar aprovação
real, output, audit ou operação. Lease confirmado: STOP17:38:30/fim17:40 (90s),
STOP principal17:33:30. Isso não concede GO operacional. Duas aprovações humanas
independentes continuam necessárias: recuperação e sessão/grant S49. Nenhuma
autorização histórica foi reutilizada. A baseline limpa do novo plano é projeção
explicitamente identificada; a recuperação ainda não ocorreu.

### Verificação e limites

264 regressões dirigidas S49/S41/S42/S43/S44/S48 passaram. Testes S49 atravessam
workflow S41 real e portas LIVE com geração substituída, sem rede: não são evidência
LIVE. Timeout/cancelamento, modo/proveniência, falha downstream, negação/Unicode,
direitos, adulteração, concorrência e reabertura têm controles negativos.
A tentativa ampla no sandbox anterior teve 54 falhas PermissionError nos sockets
locais S36/S38 e 2.102 testes aprovados; não houve relaxamento de testes.

Reexecução permitindo os sockets locais: **2.157 testes + 82 subtestes PASS**,
366,65 s. Comando: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
ARIES_S48_MODEL=data/s48-model-minilm-1110a243 .venv/bin/python -m pytest -q`.
Ruff check/format PASS (408 arquivos); mypy núcleo e extensões S41/S42/S43/S44/
S47/S48/S49 PASS (199 fontes), compileall e pip check PASS. Validação estrutural
Markdown por parser Prettier, sem reformatar; 1.454 links/âncoras, zero problemas;
git diff --check PASS. A primeira execução Node que tentou invocar git encontrou
EPERM do sandbox; ler a lista previamente produzida pelo Git permitiu o mesmo
parser, sem subprocesso ou mudança nos documentos. Frontend não alterado, checks
específicos frontend não repetidos; testes HTTP locais Python foram incluídos.

Índice vazio; main/HEAD/origin/main local continuam na baseline S48. Nenhum commit,
push, tag, merge ou CI remoto. Dossiê, logs, pesos, índices e recibos estão em data/
ignorado, arquivos privados 0600 e diretórios 0700. Nenhuma credencial foi exposta
ou adicionada; chaves existentes foram verificadas apenas quanto a presença/permissão.

Frontend, core, infraestrutura, modelos, dependências e contratos científicos sem
alteração. Sem métricas, anotações, freeze, feedback ou promoção científica. S43-P
resolvido; S41 LIVE isolado preservado; S49 LIVE no grafo pendente. S50 portal e S51
Protocolo A permanecem tarefas posteriores, com direitos/governança próprios.

## S48 — recuperação semântica e consumo offline

**PUBLISHED / CI VERIFIED — GENERATIVE LIVE NOT EXECUTED.**
Baseline `main`/referência local origin/main:
`e24663dfd0c94cba3b5c6ba04f4532f456072732`, árvore/índice inicialmente limpos.
[Contrato S48](s48-semantic-rag-v1.md) e ADR-048. Pesos não existiam localmente;
licença Apache-2.0/model card e revisão oficial foram verificados antes da aquisição
autorizada. ONNX MiniLM 90.405.214 bytes, revisão
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, SHA-256
`6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452`.
Tokenizer/configs também fixados; runtime CPU local, nenhuma geração remota ou GCP.

Publicação posterior confirmada por consulta remota somente leitura: commit
`1a339819383fab8bb90aa1146a2faec5859112ae` em `main`,
[Quality 40048511800](https://github.com/FernandoGT3/ARIES/actions/runs/40048511800)
`completed/success`, evento `push`, jobs `quality` e `frontend` aprovados. O registro
da execução local abaixo permanece histórico e não é reescrito como CI remoto.

### Evidência da demonstração

Diretório privado ignorado `data/s48-demo-verified-20261023`, três fontes autorais,
cinco chunks e três queries com paráfrase, One Health e negação. Três controles
baseline, nove condições B/vazio/falha e três repetições B: 12 bundles S48.
Mesmo snapshot preparado dentro de cada comparação. B e repetição COMPLETE;
vazio COMPLETE com zero acesso; falha de recuperação FAILED/STOP_FAILURE com
consumidores SKIPPED. Baseline com retrieval_consumed=false. Resultados experimentais
seguem revisão sem score, alert_authorized=false. Nenhum gold ou métrica científica.

| Query autoral | Top-1 similaridade observada | Caracteres acessados por A05/A06/A08 em B | Vazio |
|---|---|---|---|
| Germes resistem aos medicamentos (paráfrase inglesa) | 0,780977 | 167 cada | 0 |
| Vigilância integra pacientes/animais/rios | 0,622765 | 194 cada | 0 |
| Resistência não detectada em E. coli | 0,597652 | 167 cada | 0 |

Scores são produtos internos, não probabilidades. No segundo exemplo, o fragmento
One Health ficou em segundo lugar (0,441628), evidência que não deve ser omitida
ou reinterpretada como ranking cientificamente ideal. Qualificador de negação
permanece no documento e evento extraído; embedding não resolve sozinho a negação.

Hash físico `demonstration.json`:
`2948372e87f5bd94e83d557f8dbee7cd4199d159a091a0454438e39f081c8611`.
Repetição B: hash lógico idêntico para cada snapshot. Os 12 bundles foram reabertos
em outro processo com sentinelas proibindo preparação, embeddings, FAISS, grafo,
retriever e consumidores. Resultados iguais e hashes físicos inalterados.
Observação local: carga do encoder 0,256 s, construção do índice 0,019 s,
demo 9,226 s, pico RSS do processo principal 269.848 KiB (Linux; não inclui soma
simultânea dos subprocessos). Não são benchmark ou garantia para outra máquina.

Tentativas privadas preliminares foram preservadas. A primeira revelou comparação
direta de tuple/list após JSON, corrigida por projeção canônica; a segunda detectou
retorno ausente introduzido durante essa correção. Ambas falharam localmente, sem
sobrescrever arquivos. Demonstrações seguintes passaram. A versão final adicionou
apenas a anotação de fronteira para onnxruntime sem stubs, e a demo acima foi
executada novamente com seu fingerprint efetivo. Não regenerou históricos S41–S47.
O ORT emitiu aviso de impossibilidade de persistir identificador de telemetria no
sandbox; eventos são desativados antes da criação da sessão, sem habilitar acesso
à rede ou alterar diretórios externos.

### Validações locais

Comandos:

```sh
ARIES_S48_MODEL=data/s48-model-minilm-1110a243 PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
MYPYPATH=src:extensions:experimental .venv/bin/mypy --follow-imports=silent extensions/s48 extensions/s44_m extensions/s47 extensions/s43_m extensions/s42_m
.venv/bin/python -m compileall -q src tests scripts extensions experimental
.venv/bin/python -m pip check
.venv/bin/python scripts/check_links.py
git diff --check
```

Testes direcionados finais S48/S42/S43/S44/S47: **146 passaram em 18,76 s**,
incluindo injection no documento e hash/symlink. Teste real do encoder é opt-in; vetores sintéticos de testes de falhas
não foram usados como evidência de recuperação semântica.

A primeira suíte no sandbox teve 2.067 passes, 82 subtestes e 54 falhas de
PermissionError em sockets locais dos históricos S36/S38. Mesma suíte repetida
fora dessa restrição, sem remover testes ou alterar históricos: **2.121 testes e
82 subtestes passaram em 228,78 s**, incluindo o teste com pesos reais. A única
alteração posterior de código foi a anotação de importação sem stubs, coberta
novamente pelos 146 testes direcionados e pela demonstração final.

Ruff check/format aprovados (396 arquivos); mypy núcleo 142 arquivos e extensão
explícita 28 arquivos aprovados. onnxruntime não distribui py.typed/stubs; somente
sua importação possui ignore[import-untyped], sem desativar tipagem da extensão.
Compileall, pip check, 1.441 links/âncoras sem problemas e git diff --check
aprovados. Markdown novo parseado e formatado com Prettier. Auditoria do diff e
dos arquivos novos não encontrou credenciais, pesos, bancos ou recibos. Frontend inalterado, mas verificado: 93 testes,
typecheck, lint, format:check e build aprovados; nenhum deploy ou CI remoto.

### Preservação e continuidade

Implementações src/, experimental/, extensões anteriores, config, frontend e
workflows permanecem sem alterações. Modelos, índices, snapshots, respostas e
recibos novos ficam em data/ ignorado; nenhum corpus privado anterior foi indexado.
Índice Git vazio, nenhum commit/push/tag/CI remoto. Sem operação administrativa GCP,
SSH ou inferência generativa. Mantidos guia NOT FROZEN, calibração humana pendente,
Protocolo A autorizado metodologicamente/não executado, B condicional e estados
SCI-Q01–Q09/P4/P5. S49 convergência generativa, S50 portal, S51 avaliação, além de
demonstração futura com fontes reais sob direitos verificados.


## Integração funcional end-to-end offline — S47

Baseline auditada `main`, HEAD e referência local origin/main
`ecac8108abc3246b33ddb78280b47baa5292beca`, divergência local 0/0, índice e árvore
inicialmente limpos. Não houve fetch, commit, push ou CI remoto. S46 foi consultado
como auditoria na conversa, com inspeção adicional dos componentes reais.
[Contrato e matriz de integração](s47-offline-integration-v1.md).

Entregas: admissão por RawDocument/RightsRecord/validade/finalidade; baseline real
no StateGraph S42/S44; A07 opcional após extração, sem alterar S32; A09 conserva S34
e encaminha experimental válido sem score; envelopes privados exclusivos e CLI.
Defaults históricos mantidos. Teste da entrega mínima desativa A07. A persistência
S44/S45 não foi liberada para entradas não sintéticas. Nenhuma dependência nova.

Demonstração final executada:

```sh
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s47.demo data/s47-demo-20261023-final-v3
```

Foram três textos artificiais criados para esta tarefa, com direitos autorais de
engenharia registrados prospectivamente, validade explícita e sem redistribuição.
Não são os oito documentos funcionais, os 60 científicos ou os probes LIVE S37.
Não houve aquisição ou processamento de conteúdo real. Resultados:

| Entrada autoral | Estado | Rota | Prioridade |
|---|---|---|---|
| 1 | COMPLETE | FORWARD_RELEVANT | S34_COMPATIBLE, 1 |
| 2 | COMPLETE | STOP_IRRELEVANT | NOT_RELEVANT, null |
| 3 | COMPLETE | FORWARD_RELEVANT | S34_COMPATIBLE, 1 |

Todos `alert_authorized=false`, `retrieval_consumed=false`. Distribuição de labels
não é avaliação científica. A07 é lexical limitado; não há política ordinal nova
para extração experimental. Resultados e recibos permanecem privados e ignorados.
Diretórios 0700 e arquivos 0600 foram observados. O demo reabriu os três bundles em
processos independentes com spies que impedem preparação, execução do grafo,
classificação, extração, sumarização, normalização, priorização e recuperação.
Hashes de plan/result/receipt antes e depois foram idênticos; também foi feita
reabertura independente pelo validador final.

SHA-256 do arquivo privado de demonstração final:
`eb68da9f6a9d87a4369d8eb8fcdc1ed665eec7b16cf844538e9530ccf4fe05dd`.
Hashes lógicos dos três resultados:

- `9513ea3bae8c076221b3595b06f2abd287fa0b6e8e4afc56e7e7081c76955d62`
- `81fd17bf94d99ce78ccc47e98256fadf2aac5cef02eca23d351d02c5c8f52ef9`
- `6afd848b54146afe3a9a617c04336a92cd4669c41ede398a0bf6f66a2aa2e80f`

As demonstrações intermediárias v1/v2 também permanecem privadas e intactas. Os
ajustes posteriores de validação opt-in e auditoria sanitizada alteraram software;
portanto seus fingerprints diferem dos finais. Não se substituiu histórico.

A07 foi exercitado dentro do grafo final: 2 menções NORMALIZED, 2 UNKNOWN,
2 INCOMPATIBLE e 0 AMBIGUOUS. O estado AMBIGUOUS possui regressão própria; entradas
históricas não foram alteradas para fabricar cobertura. Falha controlada de A07
produz PARTIAL e preserva A06/A08/S34.

Auditoria final do roteamento confirmou que S42 default prossegue após classificação
válida, inclusive irrelevant/abstained. S44 já havia introduzido STOP_IRRELEVANT e
STOP_ABSTAINED; S47 reutiliza essas rotas sem mudar S42. Abstenção é incerteza e
permanece revisão semântica PENDING, não evidência negativa. Executar downstream
após abstenção em S44/S47 continua decisão metodológica pendente.

Consulta operacional exige direitos vigentes e bloqueia expiração/revogação
declarada. A nova projeção `audit` preserva hashes/status/proveniência sem retornar
conteúdo; software divergente exige verificador original e não recebe falsa
revalidação atual. Testes cobrem expiração, revogação e software histórico.

Verificação direcionada ampliada, cobrindo admissão, direitos/hash, expiração,
falhas de preparação/classificação/extração/resumo/prioridade, estados de A07,
Unicode/qualificadores, identidades, rejeição LIVE, plano divergente, proveniência
adulterada, incompletos, concorrência e segunda execução sem agentes. S47 + S44:
S42/S44/S47: 80 passed. Suíte completa final:
**2085 passed, 82 subtests passed em 223,57 s** com autoload de plugins desabilitado.

Ruff check/format, mypy core (142 arquivos) e mypy explícito S42/S44/S47
(14 arquivos, follow-imports=silent), compileall, pip check e links executados.
Pip informou apenas cache indisponível no sandbox, sem dependências quebradas.
Pytest completo requer permissão para servidores loopback históricos e foi
executado fora dessa restrição; testes continuam bloqueando rede externa.
Frontend e CI não alterados. Não se reabre S41 com novos fingerprints nem se
alega revalidação operacional/cloud dos históricos nesta tarefa.

Consulta real `python -m s47 query` também passou, com comparação de hashes antes
e depois. Auditoria dos 22 arquivos modificados/novos não encontrou caminhos
privados nem padrões de credenciais; recibos da demonstração estão ignorados.
Core, experimental/modelos, configuração, S41-P/S42-P/S43-P/S43-M/S45, frontend e
infraestrutura não possuem diff. Não foi feita nova auditoria integral dos bancos
privados históricos, tampouco qualquer escrita neles. Índice vazio; 14 arquivos
modificados e 8 novos antes do commit, HEAD preservado. Quatro entregas PASS no alcance autoral
offline descrito, sem reivindicar dados reais ou avaliação científica.

Frontend final: 93 testes em 6 arquivos, typecheck, ESLint, Prettier e build Vite
aprovados. O workflow Quality foi auditado localmente e não contém deploy ou
operação GCP. O contrato S47 novo passou no Prettier. Os demais documentos
históricos modificados já retornavam não conformidade no conteúdo do HEAD; não
foram reformatados integralmente para evitar diff cosmético. Links e Markdown
estrutural foram validados pelo checker local; contagem final no fechamento Git.

Guia NOT FROZEN; AWAITING_HUMAN_CHECKPOINT; SCIENTIFIC EVALUATION NOT PERFORMED.
Protocolo A autorizado metodologicamente conforme instrução, sem execução aqui;
B condicional. Dados reais PENDING — RIGHTS/INPUTS NOT VERIFIED. S48/S49/S50/S51
continuam etapas distintas, sem início automático.

## Auditoria final integrada — S45-F

Baseline main/HEAD `297c30d2c63bed447d5ceabc737bbac18ef36f8e`, origin/main
`82c43d645bd8c413741b96c08a2357d68858ee19`, fetch realizado e divergência 0/8.
[Relatório completo](s45-final-audit.md) lista os oito commits, arquivos, matriz,
limites científicos e custódia privada. Working tree inicialmente limpa.

A regressão reproduziu aceitação indevida de proveniência HISTORICAL_REPLAY em
resultado re-selado de plano SIMULATED; comparação explícita corrige o vínculo.
Mypy adicional encontrou reutilização de variável com tipos incompatíveis em
technical_validation, corrigida sem alteração de comportamento. Retornos ausentes
nas três etapas downstream, concorrência e transporte não sintético têm testes
adicionais. Históricos e contratos anteriores não foram reescritos.

Reabertura S21–S25 confirmou 60/60, margens 36/24 e 21/18/15/6 e manifesto S45
idêntico (preparation SHA-256
`5e29699ddd5b7babe22de89982120ba1f685317f921a9f815c867b38b5031413`).
S41 inspect passou com os arquivos originais conferidos pelo mapa do plano,
reconstruídos do Git. O mapa atual só acrescenta scientific.py e seu schema;
nenhum arquivo histórico desse mapa mudou. Os 24 envelopes S43 foram reabertos
com hashes íntegros, readiness verificada, zero geração e shutdown TERMINATED.
Nenhuma evidência administrativa atual foi consultada nem inferida.

Verificação final: 2048 testes + 82 subtestes passaram em 251,07 s; 29 testes
S44/S45 direcionados passaram. Ruff check/format, mypy padrão (142 arquivos),
`MYPYPATH=src:extensions:experimental .venv/bin/mypy extensions/s44_m extensions/s45`
(5 arquivos), compileall de src/tests/scripts/extensions/experimental, 1407 links
e git diff --check passaram. Frontend: 93 testes em 6 arquivos, typecheck, lint,
format e build aprovados. A primeira solicitação de permissão para pytest expirou
na revisão automática antes de executar; a repetição autorizada permitiu os testes
HTTP loopback. Não foi falha de código nem consulta externa. O workflow remoto
Quality foi apenas inspecionado e permanece sem deploy/mutações GCP.

**GO_FOR_PUBLICATION_APPROVAL para o conjunto corrigido**, incluindo o diff S45-F.
Os oito commits isolados não incluem estas duas correções. HEAD não mudou;
nenhum novo commit, push ou CI remoto foi realizado. Índice vazio e correções
locais disponíveis para revisão. Guia NOT FROZEN, AWAITING_HUMAN_CHECKPOINT;
publicação não autoriza calibração, anotação, acordo humano ou promoção científica.


## Consolidação e calibração inicial — S45

### Auditoria e publicação

Baseline local `81b7051880ade40a2e27d0393e2c40b31537e5b4`, branch main limpa,
três commits à frente após `git fetch origin`; remoto
`82c43d645bd8c413741b96c08a2357d68858ee19`. Ordem confirmada:
`6eeac93` (fechamento S41), `d16e15e` (S44), `81b7051` (protocolo científico).
Revisão de caminhos/blobs dos três commits não encontrou arquivos privados,
credenciais reconhecíveis, bancos ou modelos. Quality mantém jobs Python/frontend,
sem deploy ou comando de mutação GCP. O teste padrão bloqueia rede externa.

**S45-A PUBLICATION BLOCKED:** um teste exploratório offline injetou falha no
extrator S44 e reproduziu `ContractError: extraction: contrato inválido` no nó
technical_validation, que tentava abrir o resultado nulo. Em conformidade com o
gate da tarefa, nenhum dos três commits foi publicado. A correção abaixo integra
S45-D local; a autorização original não é estendida automaticamente aos commits
novos. Não houve push, CI remoto, rebase, squash ou alteração de commits antigos.

### Históricos e preparação humana

TCC I local consultado: arquitetura em camadas, RAG e agentes nas pp.7–9. As
implementações S42/S43 são reutilizadas sem criar outro StateGraph.
`load_source` S25 percorreu verificadores S24/S23/S22/S21, direitos internos,
proveniência, hashes e grupos; reabriu 60 candidatos acessíveis/60 componentes,
36 PubMed/24 ECDC e margens 21/18/15/6. Nenhum texto/ID selecionado entrou no Git.

A preparação privada S45 contém novo CandidateManifest contratual e plano ligado
aos artefatos históricos. Hash da preparação:
`5e29699ddd5b7babe22de89982120ba1f685317f921a9f815c867b38b5031413`.
Status AWAITING_HUMAN_CHECKPOINT. Não é aprovação, pacote entregue, resposta ou
corpus adjudicado. Direitos locais não substituem reconferência de revogações
antes da entrega. Disponibilidade atual A/B e liberação institucional não foram
presumidas. A ponte v2 explícita preserva o checkpoint S24 PENDING, usa
HumanAnnotation/PreparedReference/EvidenceSpan e valida respostas fornecidas;
fechamento/agreement/consenso/evaluator continuam os existentes.

[Guia e decisões](s45-relevance-guide-checkpoint.md),
[contrato de preparação](s45-calibration-readiness.md). Guia v1 inalterado,
NOT FROZEN; nenhum agreement real, adjudicação, gold, split ou avaliação científica.
O gate legado de calibração não aprova automaticamente o novo manifesto v1;
compatibilidade da liberação para o principal exige checkpoint próprio.

Reabertura S41 com software atual falhou `PLAN_SOFTWARE_OR_POLICY_MISMATCH`:
apenas `src/aries/classification/scientific.py` e
`config/scientific-evaluation-metadata-v1.schema.json` foram acrescentados pelo
commit científico; nenhum arquivo do mapa original foi alterado. Para distinguir
versão de corrupção, o verificador original foi reconstituído em diretório
temporário a partir de `82c43d6`, cada arquivo conferido contra o hash do plano,
e executado com rede bloqueada sobre os mesmos recibos privados. Reabertura
independente passou: COMPLETE, três chamadas históricas, TERMINATED. Não houve
regeneração de resultados nem alteração do plano para contornar o fingerprint.
Esse procedimento histórico não autoriza nova execução com software antigo.

### Implementação e limites

S45-D corrige validação de falhas de preparação/extração/resumo/prioridade,
verifica identidade do Classifier antes de aceitar resposta e preserva estados
sem fabricar labels. Persistência exclusiva S39/S37, plano vinculado e reabertura
sem reinvocação; abstenção e falhas geram pendências técnicas/semânticas, nunca
aprovação humana. Cenário, snapshot, referência e software compõem identidade da
tentativa. Diretório incompleto exige revisão; sem retry automático.
A API persistida aceita somente transporte sintético concreto. O grafo injetável
continua confiando no Classifier fornecido pelo chamador e não é sandbox.

S45-E [especifica consumo e comparação RAG](s45-rag-consumption-plan.md) por
interfaces S42/S43 existentes, com controle negativo e separação entre documento
e contexto. Testes percorrem FAISS/montagem reais, transporte simulado. S44
continua retrieval_consumed=false; nenhum benefício científico foi inferido.
Índice real sem vazamento e autorização LIVE seguem pendentes.

### Validação e continuidade

A primeira suíte completa encontrou 54 falhas de PermissionError em sockets
loopback S36/S38, com 1972 testes e 82 subtestes aprovados. Reexecução fora dessa
restrição mantém os mocks offline; nenhuma consulta GCP, SSH ou inferência real.
Frontend: 93 testes (6 arquivos), typecheck, lint, format e build aprovados.
Regressões direcionadas finais: 23 testes S44/S45 aprovados, incluindo falhas
por etapa, reabertura idempotente, corrupção rehasheada, bloqueios de autorização,
separação A/B, fechamento incompleto e contexto ausente/adulterado.

Suíte completa final: **2042 testes + 82 subtestes aprovados** em 251,97 s.
Ruff check e format: 377 arquivos conformes; mypy configurado: 142 arquivos de
src sem erros; compileall em src/tests/scripts/extensions/experimental aprovado;
1403 links/âncoras locais sem problemas; git diff --check aprovado.
O mypy configurado não cobre integralmente as extensões; seus contratos foram
exercitados pelos testes, não por uma alegação de cobertura estática total.

Commits locais separados: `757a7d4` (B/guia), `ebf7277` (C/calibração),
`921ef59` (D/falhas e persistência), `ac1cac9` (E/contexto). O fechamento documental
é registrado separadamente. Todos aguardam revisão; nenhum CI remoto foi disparado.

S45 permanece local para revisão. Próximos checkpoints: publicação do conjunto
corrigido sob autorização própria; decisão humana sobre guia e liberação A/B;
curadoria de grupos/índice e protocolo contextual antes de avaliação real.
Nenhuma operação cloud ocorreu; TERMINATED é evidência histórica S41, não uma
nova leitura administrativa. Scheduling consumido foi preservado.


## Protocolo de avaliação científica — S44

O protocolo `scientific-evaluation-protocol-v1` foi preparado sem abrir corpus ou
executar anotação. Ele mantém `HumanAnnotation`/`Adjudication` e `Corpus` como
fontes canônicas, usando o novo JSON Schema somente para metadata complementar de
fonte/direitos, vazamento, One Health, entidades, eventos e revisão.

`aries.classification.scientific.evaluate_reference` chama integralmente
`relevance-evaluation-v2` para validar cobertura, identidades e contratos, mas não
publica matriz/métricas quando a referência está ausente ou a execução contém erro.
Fixtures retornam `ENGINEERING_ONLY`; corpus humano resolvido retorna
`REFERENCE_EVALUATED` com `publication_claim_allowed=false`, pois freeze, acordo,
splits e demais gates não podem ser inferidos pelo evaluator.

Testes cobrem referência ausente, fixture sintética, referência humana estrutural,
erro operacional e ausência de label duplicado no schema suplementar. Estado:
**PROTOCOL PREPARED / VERIFIED OFFLINE; SCIENTIFIC EVALUATION NOT PERFORMED**.

## Classificação integrada ao LangGraph — S44-M

`extensions/s44_m/graph.py` reutiliza `s42_m.graph.build()` e seus overrides. Não
existe outro `StateGraph`: preparação, retrieval, extração, resumo, prioridade e
validação continuam componentes históricos. A camada irmã evita alterar os
fingerprints dos bundles S42-M/S43-M.

Os testes executam o `LlamaClassifier`, prompt e parser S37-v2 sobre os três
snapshots exatos, trocando somente a fronteira HTTP por `SyntheticTransport`.
O primeiro caso relevante percorre S32/S33/S34; o segundo irrelevante e o terceiro
abstido param antes dessas etapas. Casos inválido, timeout e falha inesperada não
viram rótulos. O validador reabre linhagem, retrieval, identidades, hash, rota e
resultados downstream sem chamar executores.

O retrieval FAISS continua em sua posição, porém o envelope registra
`retrieval_consumed=false`. Proveniência LIVE é rejeitada: este incremento não abre
GCP, túnel ou endpoint e não substitui `s41_p.workflow.run()`. Estado:
**LANGGRAPH CLASSIFICATION INTEGRATED OFFLINE / LIVE NOT EXECUTED IN GRAPH /
SCIENTIFIC VALIDATION PENDING**.

## Piloto LIVE concluído — S41-P / A09

Em 22/10/2026, o verificador independente reabriu sem mutação a sessão privada
`s41-live-pilot-20261022T201500Z`. O plano S41, grant prospectivo, Config S42,
Shutdown Plan e driver corresponderam aos hashes aprovados. O recibo lógico
`1029e7b2edb1313d478cdbe163565404059aa3cb8bf0715cc1f60f2ea109fb0f`, o
fingerprint semântico do recibo
`acd6a47df3d2efd6a8f0be194aadd3adbbdb15ef81f5f218c2bd67c5e9361093` e o
postflight `59c69e75551bef4cad14c84c6b9f10dcf557a3717a01279ef97281fb49dfffe7`
foram revalidados. Respostas e recibos completos continuam privados.

O workflow usou `gpt-oss-20b`, runtime llama.cpp
`d81235049384534c167caea52b85a694f6103d14`, `temperature=0`, `seed=37` e
máximo de 1.024 tokens por saída. Executou somente `s37-synthetic-1/2/3`, uma vez
cada, pelo adapter/parser S37-v2. Os estados foram `SUCCEEDED`; os rótulos foram
`relevant`, `irrelevant`, `relevant`, com uma evidência literal válida por resultado.
As latências individuais foram 65,367 s, 17,895 s e 32,485 s. O consumo foi
1.436/155, 1.440/170 e 1.450/185 tokens de prompt/saída: 4.326/510 no total.
Não houve retry, fallback, abstenção, resposta inválida ou erro operacional.

O workflow durou 401,312 s, enquanto as inferências somaram 115,747 s. A diferença
calculada de 285,565 s representa conjuntamente boot, prontidão, transporte,
verificações, baseline, persistência e encerramento; não é atribuída integralmente
a carregamento. A primeira observação do envelope estrito HTTP 503 até o readiness
HTTP 200 observado durou 65,601 s, medida mais estreita que também não separa todas
as fases internas do runtime.

O postflight confirmou três chamadas, STOP, `TERMINATED`, zero operação pendente e
scheduling consumido `2026-10-22T20:53:30Z`/STOP. Não há watchdog ou túnel ativo.
O scheduling permanece configurado e não foi limpo neste checkpoint offline.

Estado: **S41-P LIVE PILOT COMPLETE / VERIFIED** e **A09 REAL INFERENCE EVIDENCE
VERIFIED / SCIENTIFIC VALIDATION PENDING**. A09 é o gate histórico de evidência
real; não significa que o agente funcional A09 de priorização foi cientificamente
validado. As três fixtures não são corpus, gold standard ou avaliação; não existem
accuracy, precision, recall, F1, aprovação humana ou conclusão epidemiológica.

## Ensaio operacional encerrado e piloto LIVE preparado — S43-P / S41-P

Em 22/10/2026, a sessão privada
`s43-p-no-generation-rehearsal-20261022T153000Z` foi executada sob os planos e
autorizações hash-bound aprovados. A recuperação removeu o scheduling anterior e
confirmou a baseline administrativa limpa. O novo prazo
`2026-10-22T15:48:30Z`/STOP foi aplicado e reaberto antes de uma única
inicialização.

O `START_INTENT` foi registrado às `15:30:33.469681Z`. O campo
`resourceStatus.scheduling.terminationTimestamp` foi validado na primeira
observação `RUNNING`. As duas primeiras tentativas SSH/IAP retornaram
`SSH_BANNER_TIMEOUT` transitório; a terceira ficou pronta dentro do orçamento de
boot aprovado. O endpoint retornou o envelope estrito HTTP 503 de carregamento e,
depois, HTTP 200 em `/health` e `/v1/models`, com Bearer aceito e identidade única
`gpt-oss-20b`.

A sonda guest confirmou GGUF
`27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901`,
runtime `d81235049384534c167caea52b85a694f6103d14`, binário
`8b78022d1ac134110e707d87dc9b5087425e32585607ee60474b717759c43cb4` e
timer `s43-guest-timer-v1` com `OnBootSec=3300` e hashes versionados. STOP foi
confirmado às `15:35:20.903884Z`: duração conservadora de 287,434203 s desde o
claim, túnel fechado ou ausente, zero operação zonal pendente e VM exata
`TERMINATED`. Foram reabertos 24 JSON selados; `generation_calls=0`. O scheduling
da sessão permaneceu configurado para transição posterior autorizada.

O fechamento operacional não é inferência, acurácia nem avaliação científica. Com
esse gate concluído, foi preparado localmente o dossiê privado
`s41-live-pilot-20261023T140000Z`, sem mutação cloud ou geração. Ele reabre a
admissão/grant S41 anterior, exige exatamente `s37-synthetic-1/2/3`, gera novo plano
com software atual e combina o workflow S41, adapter/parser S37-v2 e controles
S42/S43. Configuração prospectiva: `gpt-oss-20b`, `temperature=0`, `seed=37`,
1024 tokens máximos por saída, 185 s por tentativa, três chamadas, zero retries,
zero fallback, 27648 tokens reservados, 40 minutos máximos e US$ 1,00 de teto.

A janela proposta é 23/10/2026: início mínimo `14:00Z` (11h BRT), STOP lógico
`14:33:30Z`, `terminationTime` `14:38:30Z`, teto `14:40Z` e acompanhamento de
incidente até `14:45Z`. O preflight somente leitura confirmou VM/instance ID exatos
em `TERMINATED`, scheduling consumido, baseline, firewall canônico, zero operação
concorrente, billing ativo e arquivos de chave `0600`. O driver privado é dry-run
por padrão e reutiliza as fronteiras existentes; não há autorização fabricada.

O checkpoint final reabriu o plano e seus fingerprints de software, executou os três
`PreparedDocument` persistidos pelo adapter/parser v2 com somente o transporte
externo substituído e validou porta 8080, contrato, limites e projeção temporal.
O readback administrativo renovado confirmou a mesma VM `TERMINATED`, scheduling
consumido `15:48:30Z`/STOP, baseline e firewall esperados e zero operação pendente.
As mudanças versionáveis são exclusivamente documentais e não alteram os hashes do
dossiê. Nenhum arquivo de autorização ou output experimental foi criado.

Estado naquele checkpoint: **S43-P VERIFIED — S41 LIVE READY FOR AUTHORIZATION —
A09 PENDING REAL INFERENCE**. Antes da execução, o responsável deveria autorizar separadamente a
recuperação administrativa e o piloto, adotando os hashes efetivos do Shutdown
Plan, plano/grant S41 e Config S42. LangGraph LIVE e avaliação científica permanecem
fora deste incremento.

## Contrato temporal do watchdog no preflight — S43-P

2026-10-22. A sessão privada das 10h45 BRT recuperou o scheduling consumido e
aplicou `terminationTime=14:03:30Z`/STOP, mas o processo watchdog recusou o lease
antes de `START_INTENT`. O lease combinava `stop_at=13:58:30Z` com
`finish_at=14:05Z`: 390 s contra o máximo S42 de 300 s. O readback final confirmou
a VM exata `TERMINATED`, zero operações pendentes, zero start/SSH/HTTP/geração e
somente o lease append-only no output privado. As autorizações foram consumidas e
o scheduling permaneceu configurado.

A causa estava na reutilização direta de `GcpSessionControl.stop_at`, que representa
o STOP normal antecipado, como deadline do watchdog independente. O adaptador de
manutenção já usava corretamente `terminationTime`. A correção centraliza construção
e validação em `s42_p.watchdog`: o controlador principal mantém `planned_stop`, o
watchdog S43 usa `terminationTime` e seu `finish_at` continua no teto rígido. O
intervalo efetivo corrigido é 90 s; o limite de 300 s permanece inalterado.

O preflight concreto constrói esse mesmo lease antes de `set-scheduling`, grava seu
hash em memória e o reconstrói para confirmação imediatamente antes da mutação. O
armamento valida novamente conteúdo e hash. Uma janela histórica de 390 s, lease
divergente, teto posterior a 300 s ou menos de 300 s até o STOP principal falham
sem scheduling, start ou geração. Depois do scheduling, ausência de `ready` ou morte
do watchdog continuam bloqueando `START_INTENT`; falha simulada pós-start ainda
executa STOP e confirma `TERMINATED`.

Regressões específicas e o fluxo concreto ponta a ponta passaram em **195 testes
S42/S43**. A suíte canônica aprovou **2.014 testes + 82 subtestes** com sockets
loopback locais permitidos; a execução confinada anterior havia falhado somente em
54 casos HTTP S36/S38 por `PermissionError` ambiental. Ruff check/format aprovou
362 arquivos, mypy aprovou 141 fontes canônicas e 13 fontes das extensões,
compileall passou, 1.355 links/âncoras locais ficaram sem problemas e os gates
frontend aprovaram 93 testes, typecheck, lint, format e build de 2.139 módulos.
`git diff --check` e a auditoria de segredos/artefatos privados também passaram.
Nenhuma operação GCP, SSH/IAP ou inferência ocorreu nesta correção.

Estado: **S43-P WATCHDOG TEMPORAL CONTRACT CORRECTED — CONCRETE PREFLIGHT VERIFIED
OFFLINE — CLOUD OPERATION PENDING**. Nova sessão exige publicação/Quality, Recovery
Plan para o scheduling consumido, novo dossiê v2, janela e autorizações independentes.

## Integração definitiva do preflight do ensaio — S43-P

2026-10-22. A sessão privada anterior aplicou
`terminationTime=2026-10-22T01:33:30Z`/STOP, mas terminou
`NO_GO_BEFORE_START`. O readback confirmou a VM exata `TERMINATED`, zero operações
pendentes e ausência de `START_INTENT`, start, SSH, HTTP e geração. O scheduling e
a autorização ficaram consumidos; recibos privados permanecem imutáveis e fora do
Git. Nenhuma operação GCP foi executada nesta correção.

A causa A estava na composição de `execute_rehearsal()`: o controle recebia
`inputs.directory / "audit"`, enquanto `GcpSessionControl.preflight()` protege o
diretório pai da aprovação contra outputs derivados. A causa B estava na ordem e
na duplicação temporal: o scheduling era aplicado antes de construir/preflightar o
controle, e somente depois o S42 calculava `stop_at=01:30`/`finish_at=01:35`, contra
STOP `01:28:30` e `terminationTime=01:33:30`. Os testes anteriores injetavam um
`FakeRehearsalControl` que não criava o output nem calculava os deadlines reais.

O dossiê `s43-no-generation-rehearsal-dossier-v2` agora vincula um diretório de
execução privado irmão, novo e independente. Auditoria, lease, start intent,
shutdown e resultado ficam nele; o dossiê não recebe outputs da execução. A
projeção única exige deadline S41 igual a `terminationTime`, duração S41 desde
`start_not_before` até esse prazo e reserva S41 entre `planned_stop` e
`terminationTime`. O controle usa `planned_stop` como `stop_at` e o teto S43 como
`finish_at` para confirmar `TERMINATED`. A janela posterior de incidente não conta
como sucesso.

Antes de `set-scheduling`, o executor agora valida hashes, autorização, Config,
plano S41, projeção temporal, output, identidade, baseline, custo, concorrência,
credenciais e firewall. Depois do readback, os gates mutáveis são repetidos antes
do start. A CLI concreta, com somente GCP/SSH/HTTP/watchdog substituídos nas
fronteiras, percorre scheduling, start único, timestamp administrativo, túnel,
`GET /health`, `GET /v1/models`, sonda/timer, fechamento, STOP e `TERMINATED` com
zero geração. Regressões cobrem output interno/existente, stop/deadline S41
incompatíveis, Config/firewall, autorização ausente, resposta de scheduling
incerta, falha após start e shutdown não confirmado.

Verificação final: **136 testes direcionados** passaram; a suíte canônica passou
com **2.006 testes + 82 subtestes** em repetição com sockets loopback locais
permitidos. A tentativa inicial sob sandbox restrito falhou somente nos sockets
das demos S36/S38. Ruff check/format, mypy canônico e das extensões, compileall,
links, diff check e todos os gates frontend também passaram. A auditoria do diff
não encontrou credenciais, chaves, recibos ou artefatos privados.

Estado: **S43-P REHEARSAL PREFLIGHT INTEGRATION VERIFIED OFFLINE — CLOUD
REVALIDATION PENDING**. Continuidade exige publicação e Quality no SHA efetivo,
novo Recovery Plan para o scheduling consumido, dossiê v2/Config/Shutdown Plan
ancorados no código publicado e novas aprovações independentes. O piloto LIVE e
qualquer inferência continuam fora do escopo.

## Correção da baseline de firewall do ensaio — S43-P

2026-10-21. A sessão privada `s43-p-no-generation-rehearsal-20261022T001500Z`
recuperou o scheduling consumido e aplicou o novo prazo, mas falhou fechada com
`FIREWALL_CHANGED` antes de `START_INTENT`. A VM permaneceu `TERMINATED`; houve
zero start, SSH, HTTP e geração. A autorização foi consumida e os recibos privados
permanecem imutáveis. O scheduling dessa sessão permaneceu configurado.

A causa foi a preparação manual: `gcloud compute firewall-rules list` com filtro
`network:aries-vpc` retornou `[]`, cujo fingerprint foi colocado na Config. O
executor consultava corretamente a listagem completa do projeto, com seis regras.
Não houve evidência de mudança real de firewall. `s42_p.cloud.firewall_fingerprint`
agora é a única projeção canônica: aceita array ou `{"items": [...]}`, ordena as
regras pelo conteúdo, rejeita conjunto vazio e produz o mesmo hash no planejador e
nos controles S42/S43.

O executor do ensaio agora comprova identidade, baseline limpa, autorização,
concorrência e firewall completo antes de `set-scheduling`. O preflight S42 mantém
a mesma verificação imediatamente antes do start e `observe()` a repete enquanto
`RUNNING`. Uma baseline vazia resulta em `FIREWALL_BASELINE_EMPTY`; divergência de
uma política não vazia resulta em `FIREWALL_CHANGED`. Testes dirigidos confirmam
normalização, ordem, seis regras, adição/remoção/mudança e ausência de mutação em
falha. Os testes direcionados passaram em **146 casos**. A suíte completa passou
em repetição fora da restrição ambiental de sockets locais: **1993 testes + 82
subtestes**; a primeira execução restrita teve 54 `PermissionError` somente nas
demos S36/S38. Ruff, format, mypy canônico e das extensões, compileall, links,
diff check e todos os gates frontend passaram. Nenhuma operação GCP ocorreu nesta
correção offline.

Estado: **FIREWALL FINGERPRINT PLAN DEFECT CORRECTED OFFLINE — NEW REHEARSAL
PLANNING PENDING**. Publicação e CI, se necessários antes da próxima operação,
permanecem em checkpoint próprio.

## Executor concreto do ensaio sem geração — S43-P

2026-10-21. Baseline publicada
`ccc679347b161b18eb006b98c2578fb0c68facff`, branch `main`, working tree
inicialmente limpa e Quality 39685533604 `completed/success` no mesmo SHA. O
preflight administrativo somente leitura confirmou projeto/zona/VM e instance ID
históricos, estado `TERMINATED`, billing ativo, zero operações zonais pendentes,
OS Login habilitado e o scheduling consumido
`terminationTime=2026-10-21T20:19:30Z`/STOP ainda preservado. Na VPC ARIES, a
regra ingress permite somente TCP/22 da faixa IAP; não existe regra para expor
8080/18080. Saldo exato de créditos e custo faturado continuam não observáveis.

A inspeção encontrou a composição `GovernedRehearsalControl` e
`run_no_generation_rehearsal()`, mas não um carregador/entrypoint operacional
versionado. O novo `s43_p.rehearsal_operational` fecha somente essa ligação. O
modo padrão reabre dossiê, plano de recuperação, plano de shutdown, `Config` e
fingerprints sem executar processo externo. `--recover-expired-scheduling` limita-se
à limpeza autorizada e readback da baseline; `--execute-live` aplica/readback do
novo scheduling e executa o fluxo preflight/open/observe/close existente. As duas
ações permanecem separadas, desabilitadas por padrão e exigem autorizações privadas.

O novo ensaio fixa `local_port=18080`, encaminhada somente para
`127.0.0.1:8080` no guest. A prontidão registra de forma sanitizada somente
`GET /health` e `GET /v1/models`, Bearer aceito, identidade `gpt-oss-20b` e se o
envelope 503 integral foi observado. Um primeiro HTTP 200 válido resulta em
`NOT_OBSERVED`, sem reinício para fabricar transição. Nenhum POST, prompt,
Classifier, `run_session()` ou geração é chamado; o resultado exige
`generation_calls=0` e shutdown `TERMINATED`.

Os testes offline dirigidos aprovaram 198 casos S37/S42/S43; a nova suíte específica
aprovou cinco cenários de preparação, recuperação, resposta administrativa incerta,
aplicação do novo scheduling e bloqueio live padrão. Nenhuma mutação GCP, start,
SSH/IAP, HTTP ao guest ou inferência ocorreu. Estado: **REHEARSAL RUNNER
IMPLEMENTED / VERIFIED OFFLINE — OPERATIONAL AUTHORIZATION PENDING**. Próximo passo:
publicar/validar o código pelo Quality, criar dossiê privado sobre o SHA publicado
e parar no checkpoint das autorizações de recuperação e ensaio.

## Manutenção operacional protegida — S43-P

2026-10-21. O adaptador do commit local
`ded1abc70d7a477c2ae3cda9b8979d794e47bfcd` foi executado uma única vez sob o
dossiê privado `19ba32958c29f0ecb7895f74f20cb7c40327abe8d9b0d2e2eef06bb5bbb3dcba`,
plano `73b3b4039b92d3423ed72d1a982505b27af690ed8cdfd43615569276b3eab906`
e autorização `36e9ae759373d6a0f1c870f8b2b5b9bba2b67867a3d1059ca092005921355aa7`.
O preflight confirmou faturamento ativo, VM/instance ID exatos em `TERMINATED`,
scheduling limpo, OS Login, chave `0600`, firewall IAP e zero operações pendentes.
Limites: 1200 s, US$ 1, uma inicialização, zero geração/retry/fallback; inibidor
local e watchdog S42 permaneceram ativos.

O fluxo registrou `START_INTENT` às 20:01:40 UTC e observou `RUNNING` às 20:02:08.
`resourceStatus.scheduling.terminationTimestamp` ficou presente e correto na
primeira observação. O SSH/IAP retornou `SSH_IAP_BACKEND_UNAVAILABLE` e
`SSH_BANNER_TIMEOUT`, ambos transitórios, antes de `READY` na terceira tentativa
limitada. O instalador e a sonda integral confirmaram modelo/runtime/binário,
segurança, estado active/enabled, próximo disparo monotônico e os hashes
`fed005df...5c84` do timer e `e0f79d3d...adfe` do service.

STOP resultou em `TERMINATED` às 20:05:56 UTC. O readback independente confirmou a
mesma VM, `TERMINATED`, zero operações pendentes e o scheduling
`terminationTime=2026-10-21T20:19:30Z`/STOP ainda preservado. A duração entre
timestamps administrativos de start/stop foi 227,377 s; pela tarifa histórica de
compute registrada de US$ 0,26804568/h, a estimativa de compute é cerca de
US$ 0,0169. Custo incremental total e faturado permanecem **NOT OBSERVED**.

Os 28 eventos append-only têm hash lógico
`def357aaf9ba20267f82ad9163221de1112e7577fd56ebe130cd4740b90eb774`:
um start intent, um start aceito, uma atestação, um shutdown, zero falhas e zero
geração. Recibos, caminhos locais e autorização permanecem privados/ignorados;
nenhum processo da sessão restou ativo. Resultado: **OPERATIONAL PROTECTIONS
DEPLOYED / MAINTENANCE VERIFIED — NO-GENERATION REHEARSAL AND LIVE PILOT
PENDING**. Não houve Classifier, inferência, ensaio independente, avaliação
científica, push ou CI remoto.

## Adaptador operacional concreto — S43-P

2026-10-21. Baseline `128ac9e4a32f4593f09286585b3aa04b4ee33d35`, branch
`main`, inicialmente limpa. O checkpoint privado anterior terminou
`NO_GO_PRE_START`: a VM permaneceu `TERMINATED`, scheduling limpo, zero mutações,
zero SSH e zero geração, porque `MaintenancePort` era apenas protocolo. Seus
recibos e autorização fechada permaneceram imutáveis e fora do Git.

`extensions/s43_p/operational.py` acrescenta `GcpMaintenancePort`,
`LocalWatchdog`, carregamento/fingerprint dos artefatos e o entrypoint usado por
`python -m s43_p`. O modo padrão somente prepara e não acessa cloud. Execução real
exige `--execute-live`, autorização hash-bound, janela com pelo menos 300 s antes
do stop planejado, orçamento idêntico, software/firewall íntegros, VM exata
`TERMINATED`, scheduling limpo antes da aplicação e ausência de operação concorrente.

O adaptador aplica/readback do prazo GCE sem retry cego, arma o watchdog S42,
registra `START_INTENT` no diário antes do start e no lease independente, valida
`resourceStatus.scheduling.terminationTimestamp` antes de SSH, prova `sudo -n`,
transfere por SCP/IAP somente o instalador e as duas unidades e executa a sonda
completa. A atestação exige identidade do modelo/runtime/binário, segurança do
serviço, timer active/enabled, prazo monotônico e hashes. STOP usa a fronteira
administrativa e continua disponível sem SSH ou autorização ainda válida.

Os testes novos percorrem o entrypoint, o adaptador concreto e o orquestrador com
GCP e guest simulados. Cobrem sucesso, resposta incerta sem retry, start incerto,
timestamp ausente/inválido/divergente, autenticação/host key, instalador, identidade,
hash do timer, watchdog, revogação, concorrência, janela/reserva, fingerprints,
identidade da VM e comandos SCP estritos. A regressão dirigida S42/S43 aprovou
180 testes. A suíte completa aprovou **1980 testes + 82 subtestes**; Ruff
check/format, mypy canônico (141 fontes) e S42/S43 (12 fontes), compileall, pip
check, 1345 links/âncoras e `git diff --check` também passaram. Neste checkpoint,
nenhuma GCP, VM, SSH, systemd ou inferência foi executada.

Resultado: **CONCRETE MAINTENANCE ADAPTER IMPLEMENTED / OFFLINE END-TO-END
VERIFIED — OPERATIONAL EXECUTION PENDING**. O próximo preflight real deve usar novo
dossiê privado produzido sobre os hashes atuais; nenhum plano ou autorização
histórica pode ser reutilizado.

## Contrato do terminationTimestamp corrigido offline — S43-P

2026-10-21. Baseline Git
`ba025a2dacc784da4dab56ba2882c1b53045cea5`, branch `main`, com os cinco
documentos factuais da manutenção abortada ainda no working tree. Eles foram
preservados e incorporados a esta correção. A reabertura do inventário privado
confirmou 34/34 arquivos sem divergência; resultado histórico
`TERMINATION_TIMESTAMP_MISMATCH`, shutdown `TERMINATED` e zero geração permanecem
imutáveis. Nenhum `gcloud`, SSH, HTTP, systemd ou recurso cloud foi executado.

A causa de software foi comprovada em `s43_p.safety.scheduling_evidence()`. O
schema REST do Compute Engine expõe a configuração solicitada em
`scheduling.terminationTime` e a ação em
`scheduling.instanceTerminationAction`, mas o valor derivado output-only em
`resourceStatus.scheduling.terminationTimestamp`. O código e suas fixtures liam
incorretamente `terminationTimestamp` na raiz. Assim, um payload REST conforme era
interpretado como ausente. A documentação de limite de runtime informa que o valor
derivado é definido quando uma VM com limite entra em `RUNNING` e é removido quando
ela para. Ela não garante visibilidade atômica na primeira leitura. Como o payload
bruto da sessão não foi preservado, atraso de propagação, ausência real e valor
divergente naquela leitura continuam hipóteses sem evidência; o bug do caminho é a
única causa comprovada no software.

A correção usa exclusivamente o caminho oficial. Ausência produz
`TERMINATION_TIMESTAMP_NOT_OBSERVED`; estrutura ou RFC 3339 inválidos produzem
`TERMINATION_TIMESTAMP_INVALID`; instante válido diferente produz
`TERMINATION_TIMESTAMP_MISMATCH`. Offsets e precisão distintos são aceitos somente
quando normalizam para o mesmo instante UTC. Scheduling solicitado, ação STOP,
ausência de `maxRunDuration`, identidade e estado continuam validados antes desse
campo.

No controlador, `RUNNING` agora chama um gate administrativo antes de abrir
SSH/IAP. Somente `NOT_OBSERVED` permite outra consulta, usando o mesmo orçamento de
boot e o mesmo `stop_at`; cada ciclo reabre autorização, watchdog e deadline.
Formato/valor divergentes e qualquer outro erro abortam imediatamente. O
orquestrador de manutenção registra eventos `ADMIN_READINESS` imutáveis contendo
somente estado, caminho fixo, presença, resultado, número da observação e segundos
restantes. Payload administrativo, timestamps observados, stderr e segredos não
são persistidos. Falha ou esgotamento sempre percorre o shutdown; não existe novo
start, nova janela, retry de geração ou fallback.

Fontes oficiais consultadas em 2026-10-21:
[schema REST de Instance](https://docs.cloud.google.com/compute/docs/reference/rest/v1/instances),
[limite de runtime](https://docs.cloud.google.com/compute/docs/instances/limit-vm-runtime)
e [set-scheduling](https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/set-scheduling).
A correção aplica ADR-047; nenhuma nova decisão arquitetural foi criada.

Validação: **138 testes dirigidos S42/S43** passaram. A primeira suíte completa no
sandbox aprovou 1902 testes + 82 subtestes e falhou em 54 testes exclusivamente por
`EPERM` em sockets loopback S36/S38. Repetida com sockets locais permitidos, a suíte
canônica final aprovou **1957 testes + 82 subtestes**. Ruff check e format (357 arquivos),
mypy core (141 fontes) e S42/S43 (10 fontes), compileall, 1343 links/âncoras e
`git diff --check` passaram.

Resultado: **TERMINATION TIMESTAMP CONTRACT VERIFIED OFFLINE — OPERATIONAL
REVALIDATION PENDING**. O scheduling consumido está vencido; qualquer readback,
limpeza, aplicação, start ou manutenção futura exige novo dossiê, transição,
plano/hash, prazo e autorização. Timer guest, ensaio sem geração e LIVE continuam
bloqueados.

## Transição antecipada e manutenção protegida abortada — S43-P

2026-10-21. Baseline Git `ba025a2dacc784da4dab56ba2882c1b53045cea5`, branch
`main`, working tree inicialmente limpa e treze commits à frente de `origin/main`.
A sessão privada `s43-p-maintenance-advance-20261021T134434Z` foi vinculada ao
dossiê `0c9bf03281859c911d1647d69da7b1c3c3cad156971ffc896a5a84d43b0c773e`,
ao plano de transição
`bea9eed3583b72b710e0ab3ee48b0fc16ec4061b0800035461e948ea7ebede61` e ao
plano de shutdown
`4531103cf1af99a889275dfb40acb28c279def176212fddf6230876445d7853e`.
As autorizações independentes limitaram a operação à VM `aries-llm-dev`, instance
ID `6304499999093095626`, uma inicialização, US$ 1, 1200 s e zero geração,
retry ou fallback.

O preflight reabriu hashes, software e autorizações e confirmou a VM exata
`TERMINATED`. Sob a autorização de transição, removeu o scheduling anterior
`16:18:30Z`/STOP, confirmou a baseline limpa
`b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373`
e aplicou, sem sobrescrita direta, `terminationTime=14:18:30Z`/STOP. Readback
independente confirmou o novo fingerprint
`e7b43ef0b23655b986854a0fdb828217322846f333e2d927f1d256e61331f967`
antes do start. `START_INTENT` foi gravado atomicamente às 14:00:17,608048Z e
consumiu a autorização única; o provedor aceitou o start às 14:00:21,850582Z.

O watchdog permaneceu `ALIVE` durante o polling de boot. No primeiro readback
`RUNNING`, às 14:00:46,760536Z, o `AdministrativeShutdownGuard` aceitou a
identidade, baseline, ação STOP, ausência de `maxRunDuration` e prazo configurado,
mas rejeitou `terminationTimestamp` com `TERMINATION_TIMESTAMP_MISMATCH`. O contrato
exige o campo presente e igual ao prazo aprovado. O payload bruto daquele readback
não foi persistido; portanto, a evidência sustenta **campo ausente ou valor
divergente**, sem permitir escolher entre as duas causas. A falha ocorreu antes da
prontidão SSH: tentativas SSH `0`, instalação guest `false`, atestação do timer
`false` e chamadas de geração `0`.

O cleanup obrigatório solicitou STOP e confirmou administrativamente `TERMINATED`
para a identidade correta às 14:03:10,606620Z. A duração conservadora entre
`START_INTENT` e confirmação foi 172,998572 s; os timestamps do provedor indicam
143,473 s em execução. À tarifa prospectiva de US$ 0,26804568/h, as estimativas de
compute são US$ 0,01288098 e US$ 0,01068259, respectivamente; faturamento real não
foi observado. O scheduling `14:18:30Z`/STOP permaneceu configurado após o stop e
não foi limpo por falta de autorização específica para nova transição.

Os recibos privados append-only foram reabertos. O resumo lógico tem SHA-256
`2e119cd9a630ebe597d1dffc93a88683f74ff0fea123fe6530b23ea0d75d9857`;
o arquivo de inventário tem SHA-256
`5f9d33803a0be732d3efda11bae2f24a2c156fe7f4a34959ece2db1e66b08782`.
Eles permanecem sob `data/`, ignorados pelo Git, com permissões `0600`. Nenhum
segredo, payload administrativo bruto ou conteúdo de corpus foi versionado.

Resultado: **ADMINISTRATIVE TRANSITION VERIFIED / PROTECTED MAINTENANCE ABORTED
BEFORE SSH / VM TERMINATED / GUEST TIMER NOT INSTALLED**. Ensaio sem geração e
piloto LIVE continuam bloqueados. A próxima etapa deve primeiro determinar offline
se a expectativa de `terminationTimestamp` corresponde à semântica observável do
GCE ou se o readback ocorreu cedo demais; qualquer nova operação requer transição,
plano/hash, prazo e autorização novos. Não houve retry, ensaio, inferência,
commit, push ou CI remoto nesta operação.

## Validação final dos gates e readback administrativo — S43-P

2026-10-21. Baseline `cdc2af77044f65eb6dee0b09c84f4f5827104b80`, branch
`main`, working tree inicialmente limpa e doze commits à frente de `origin/main`.
A auditoria encontrou três lacunas objetivas e as fechou sem operação cloud
mutável: a proposta privada colocava `terminationTime` exatamente no teto rígido
de 1200 s; a manutenção aceitava uma projeção parcial do timer; e duas instâncias
concorrentes do orquestrador poderiam observar a ausência de `START_INTENT` antes
de gravarem eventos distintos.

`validate_maintenance_window()` passa a exigir que a janela até `terminationTime`,
os 30 s documentados para início do stop pelo provedor e 60 s de margem local de
confirmação caibam em `maximum_vm_seconds`, contado desde o início mínimo do pedido
de start. Com teto 1200 s, `session_seconds <= 1110`; início tardio nunca amplia a
janela. A proposta 15:00Z→15:20Z e seus hashes foram, portanto, supersedidos.

O fluxo de manutenção aceita o timer prospectivo inicialmente ausente, instala-o e
depois exige a atestação integral produzida pelo guest probe: versão, OnBootSec,
active/enabled, hashes de timer/serviço e próximo disparo monotônico positivo até
55 min + 1 s. O ensaio continua bloqueado se essa atestação faltar. A autorização
é reaberta antes de cada fronteira externa. `START_INTENT` agora é uma reivindicação
atômica exclusiva em `event-000001.json`; concorrência, retomada e segundo start
falham antes de chamar o provedor. Recuperação, shutdown de manutenção e S41 LIVE
mantêm schemas incompatíveis; geração permanece zero.

Após o GO offline, uma única consulta `gcloud compute instances describe` somente
leitura confirmou a VM `aries-llm-dev`, instance ID `6304499999093095626`, estado
`TERMINATED`, prazo vencido `2026-10-21T03:12:00Z`, ação `STOP` e ausência de
`maxRunDuration`. O fingerprint completo observado foi
`da71ea2a932fa07df0142347d31aa4f4ef5984204bae055016edcc76b34ef335`; o baseline
sem os campos do limite foi
`b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373`, ambos
idênticos ao plano de recuperação anterior. Nenhum `set/clear-scheduling`, start,
stop, SSH/IAP, HTTP ou inferência foi executado; nenhuma autorização foi consumida.

Verificação: 201 testes dirigidos S41/S42/S43 e a suíte completa com **1945 testes
+ 82 subtestes** passaram. Ruff, mypy, compileall, links e diff check são registrados
no fechamento deste incremento. Estado: **THREE SAFETY GATES VERIFIED — CURRENT
SCHEDULING READBACK COMPLETE — NEW MAINTENANCE APPROVAL PENDING**.

## Recuperação append-only e transição de scheduling — S43-P

2026-10-21. Baseline `b1bcdc5205332b59aeb29d4474368d26fd712cd8`, branch
`main`, working tree inicialmente limpa e onze commits à frente de `origin/main`.
Auditoria do transcript operacional privado localizou a implementação responsável:
um heredoc Python efêmero, sem arquivo persistido, cuja função de polling chamava
`storage.save(root/'latest-boot-state.json', ...)` dentro do loop. O recibo preservado
registra STAGING às 02:47:10Z; a falha preservada ocorreu às 02:47:14Z. Portanto a
colisão foi intrassessão na segunda observação. `GcpSessionControl.record()` não foi
a origem: ele cria nomes UUID. `ssh-readiness-{attempt}.json` já variava por tentativa;
os demais nomes fixos do heredoc eram eventos únicos, mas seriam inseguros em reuso
da mesma pasta. A sessão inteira já é consumida e não pode ser reaberta para start.

`extensions/s43_p/maintenance.py` materializa o caminho sanitizado. O diário usa
`event-NNNNNN.json`, envelopes hashados e escrita `O_EXCL`; a sequência é alocada por
competição no nome fixo do próximo slot e reabertura integral após colisão. Isso
ordena processos concorrentes sem overwrite. Retomada calcula o próximo número; o
último estado é derivado dos eventos. IDs duplicados, lacunas, corrupção e falha de
escrita são explícitos. A allowlist de eventos impede persistência de stderr,
comandos, segredos ou payload administrativo livre. `START_INTENT` bloqueia novo
start da sessão, e falhas após essa marca sempre solicitam shutdown; sucesso exige
TERMINATED. Não existe dependência de classificação ou geração.

`SchedulingRecoveryPlan` acrescenta a transição consumido/vencido → TERMINATED →
limpeza autorizada → readback limpo. Ela vincula ID da VM, hash do plano anterior e
fingerprints observado/baseline. Limpeza exige autorização de schema próprio e
estado exato; não substitui scheduling em um único passo. Só após readback limpo
cabe outro plano/approval de `terminationTime`/STOP. Nenhum comando foi executado.

Os recibos privados da manutenção abortada foram fingerprintados antes da alteração
e permaneceram byte a byte intactos. O novo dossiê privado é preparado somente após
o commit sanitizado, com aprovação pendente; não contém aprovação fictícia. A sessão
proposta limita-se à recuperação do scheduling, novo prazo, instalação/atestação do
timer e confirmação TERMINATED. Ensaio sem geração e piloto LIVE permanecem fora.

Validação final: 41 testes S43-P dirigidos aprovados; suíte canônica com **1933
testes e 82 subtestes** aprovada fora do sandbox. A execução confinada aprovou
1879 testes e apresentou 54 falhas exclusivamente por `EPERM` nos sockets loopback
das UIs; a repetição com sockets locais habilitados eliminou todas. Ruff check e
format (357 arquivos), mypy core (141 fontes) e S43 (4 fontes), compileall, 1334
links/âncoras e `git diff --check` passaram. Os 23 arquivos do dossiê abortado
mantiveram os hashes capturados no início; inventário lógico SHA-256
`64808a5f65b25da9c42c8cd2abd55e61d76d022e1b67ea6186d96cfdded7ec04`.

## Implantação administrativa e manutenção abortada — S43-P

2026-10-21. Branch `main`, HEAD
`41e79d5cfc8d3e5fefe1cceef1e26ebb72f36cc9`; working tree continha somente a
correção dirigida S42/S43 e documentação correspondente. O gate do ensaio passou a
reabrir aprovação S43 própria, incompatível com `run_session()` S41, e a observar
revogação em cada verificação. `start_not_before_utc` passou a ser imposto no gate
imediatamente anterior ao start. Plano, baseline S41 e snapshots continuam sendo
reabertos estruturalmente; nenhum marcador `used-*`, Classifier ou POST pertence ao
ensaio. Testes dirigidos: 100 aprovados. Fechamento: Ruff check/format, mypy,
compileall, 1330 links/âncoras e diff check aprovados; suíte canônica completa com
**1919 testes e 82 subtestes** aprovados.

O preflight somente leitura confirmou VM `aries-llm-dev`, instance ID
`6304499999093095626`, `TERMINATED`, OS Login, scheduling sem limite preexistente,
faturamento ativo, orçamento mensal de R$100 inalterado e regras da VPC da VM com
SSH de IAP/22 e deny egress. Nenhum túnel, watchdog ou sessão local concorrente.
Tarifa pública consultada em 2026-10-21: e2-standard-8 em us-central1,
US$0,26804568/h; estimativa não é faturamento nem considera todos os acessórios.

Dossiê privado `s43-p-maintenance-20261021T023752Z`: hash lógico
`796313408394dcc0bcd2a21ffdc8a8d384e1a145767848ee7201ccadfdf81a08`; plano
`ea1eb21723f68b7a2c3fdcfb65e5b07e9f02673fa0f7949b5285444574e984d9`.
Autorização explícita limitou uma inicialização, US$1, zero geração, stop planejado
03:07Z, `terminationTime` 03:12Z e confirmação final 03:17Z. Hashes do plano,
dossiê, HEAD e patch foram reabertos antes da mutação.

O scheduling foi aplicado enquanto TERMINATED e o readback confirmou ação STOP,
prazo 03:12Z, ausência de `maxRunDuration` e propriedades restantes preservadas.
Watchdog S42 foi armado. Start foi solicitado às 02:47:07Z; polling observou
STAGING. Na tentativa seguinte, o orquestrador privado tentou gravar novamente
`latest-boot-state.json`; o armazenamento append-only recusou a sobrescrita e a
sessão abortou antes de qualquer SSH. A causa é operacional no script privado:
polling futuro deve usar nomes únicos, sem enfraquecer a imutabilidade.

O bloco obrigatório de cleanup solicitou stop e confirmou `TERMINATED` às
02:49:47Z. Duração conservadora do bloco operacional: 165,454297 s; compute
estimado US$0,01231925, faturamento real UNKNOWN. Readback independente confirmou
a VM exata TERMINATED e o scheduling ainda ligado ao prazo consumido. Recibos de
resultado e shutdown têm hashes de arquivo, respectivamente,
`817ff693be6303858107f660233ee5baab23271ad00cf6fc830c9d4448e32d32` e
`79472fad14c57b405074228db0b85ed661b89a343cf93f5ae3bada191ba8e949`.
Watchdog/túneis/processos da sessão não permaneceram ativos.

Resultado: **ADMINISTRATIVE SHUTDOWN DEPLOYED / MAINTENANCE ABORTED / TERMINATED
CONFIRMED**. Timer guest **NOT INSTALLED**, SSH automatizado **NOT EXERCISED**,
ensaio **NOT EXECUTED**, geração `0`, LIVE **NOT AUTHORIZED**. A autorização de uma
inicialização está consumida; não houve retry. Próxima sessão requer, após confirmar
TERMINATED, transição autorizada do scheduling expirado, novo plano/hash e nova
autorização. O ensaio não pode preceder uma manutenção guest concluída e atestada.

## Preparação do encerramento independente e pré-ensaio — S43-P

2026-10-20. Baseline inicial `5d99a38173956f9ebf545814d5c73c57f5f7cc49`,
branch `main`, seis commits à frente de `origin/main` e working tree limpa. A
consolidação estrita do 503 foi preservada no commit local `ed88565`; a implementação
das proteções foi registrada em `9d60ce8`. Nenhum push, CI remoto, comando GCP,
SSH/IAP, systemd guest ou inferência ocorreu.

O contrato de encerramento em [S43-P v1](s43-p-independent-shutdown-and-rehearsal-v1.md)
prepara três camadas: scheduling GCE absoluto/STOP independente do host/guest; timer
guest de 55 minutos independente do host/SSH; watchdog local S42 independente do
worker. Todas continuam complementares. O único sucesso terminal é `TERMINATED`
observado para a identidade numérica fixada.

`ShutdownPlan` preserva scheduling anterior e baseline por fingerprint, horários
UTC, reserva de 60–300 s, tolerância documentada de 30 s, autorização e hashes das
unidades. Configuração preexistente, ação DELETE, prazo inválido, alteração
concorrente, readback divergente ou autorização incompatível falham antes do start.
O boundary apenas constrói os comandos. Rollback só é preparado após TERMINATED e
exige retorno exato ao hash anterior.

As unidades prospectivas usam `OnBootSec=55min` e poweroff oneshot. O probe verifica
contrato, nomes, active/enabled, prazo monotônico e hashes instalados. Hash local é
expectativa; não foi observado na VM. O instalador permanece artefato para futura
manutenção autorizada e protegida pelo prazo GCE.

O ensaio sem geração compõe preflight/open/observe/close S42 sob os novos gates. Não
usa `run_session()`, não importa Classifier e retorna `generation_calls=0`. Ele ainda
iniciaria a VM se explicitamente composto com mutações e aprovações reais, portanto
não foi executado nesta tarefa. O [template de dossiê](s43-p-no-generation-rehearsal-dossier-template-v1.md)
mantém campos REQUIRED e não inventa aprovador, valor, validade ou evidência.

| Gate | Estado | Evidência offline | Próxima ação |
| --- | --- | --- | --- |
| HTTP 503 | VERIFIED OFFLINE | envelope integral e testes S37/S42 | reobservar loading → ready no ensaio |
| Shutdown administrativo | PREPARED / NOT DEPLOYED | plano, comandos, fingerprints, autorização/readback/rollback testados | novo dossiê; aplicar e reabrir em TERMINATED |
| Timer guest | PREPARED / NOT DEPLOYED | unidades, instalador, atestação e testes | manutenção protegida; atestar; parar |
| SSH automatizado | OPERATIONAL VERIFICATION REQUIRED | comando/timeout/cleanup S42 preservados | ensaio sem geração autorizado |
| Stderr/processos | VERIFIED OFFLINE / EXERCISE PENDING | drenagem, limite e grupos próprios | exercitar sob prazo independente |
| Ensaio sem geração | NOT EXECUTED | fluxo offline sem classificador | plano/hash e autorização próprios |
| Piloto LIVE | LIVE NOT AUTHORIZED / PENDING | nenhum resultado novo | somente após ensaio aprovado; sessão separada |

Verificação dirigida final: 180 testes S37/S42/S43 passaram. A primeira suíte completa
no sandbox aprovou 1860 testes + 82 subtestes e falhou em 54 casos S36/S38 somente
por `PermissionError` de socket local. Repetida com loopback permitido, aprovou
**1916 testes + 82 subtestes** em 237,26 s. Ruff check/format (355 arquivos), mypy
core (141 fontes) e S42/S43 (9 fontes), compileall, shell parse, 1328 links/âncoras e
`git diff --check` passaram. Estado: **PREPARED / VERIFIED OFFLINE — OPERATIONAL
DEPLOYMENT AND REHEARSAL PENDING**.

## Fechamento dos gates técnicos e operacionais — S43-P

2026-10-20. Baseline Git
`824dd00c252ffe73549bef6d7c917a62d36b6f9b`; auditoria e correção exclusivamente
offline. Nenhum comando GCP, VM, SSH real, endpoint, inferência, provisionamento,
plano LIVE ou autorização foi executado ou criado. Históricos e recibos privados
permaneceram imutáveis e fora do Git.

O contrato oficial do llama.cpp no commit de runtime fixado
`d81235049384534c167caea52b85a694f6103d14` define o carregamento de `GET /health`
como HTTP 503 e JSON
`{"error":{"code":503,"message":"Loading model","type":"unavailable_error"}}`.
O binário local preservado contém `Loading model` e `unavailable_error`. A evidência
sanitizada versionada registra somente health 200 e não preserva corpo 503; recortes
mencionados em tarefas não são recibos do runtime. Assim, apenas o envelope integral
acima é transitório. `{"status":"loading model"}`, o envelope incompleto
`error.message`, chaves adicionais, tipos/valores divergentes, 503 desconhecido,
401/403 e identidade divergente falham fechado. Readiness pode repetir apenas
`MODEL_LOADING` dentro da mesma janela de boot; geração permanece sem retry.
[Fonte do runtime fixado](https://github.com/ggml-org/llama.cpp/blob/d81235049384534c167caea52b85a694f6103d14/tools/server/README.md#api-endpoints).

| Ponto | Evidência concreta | Verificação | Risco residual | Decisão |
| --- | --- | --- | --- | --- |
| HTTP 503 | Contrato do runtime e testes do envelope integral exato | CLOSED OFFLINE | loading → 200 real ainda não repetido | GO somente para ensaio |
| Watchdog | Guard local e timer guest 4 h auditados; limite administrativo oficial identificado | OPEN | host local e guest podem falhar; proteção curta não implantada | NO-GO LIVE |
| SSH equivalente | Flags, chave, OS Login, `sudo -n`, forward, Bearer e identidade mapeados | PROCEDURE READY / NOT EXECUTED | combinação automatizada não demonstrada | NO-GO LIVE |
| Stderr/processos | Drenagem contínua, limite, killpg, cleanup e reserva testados | CLOSED OFFLINE / EXERCISE PENDING | cancelamento durante `open()` é diferido e limitado | GO somente para ensaio |

### Encerramento recomendado

A proteção proporcional possui camadas: conservar supervisor/watchdog/inibidor
locais; configurar futuramente um timer guest curto e verificável, com disparo antes
da reserva administrativa; e usar `instanceTerminationAction=STOP` com
`terminationTime` absoluto no scheduling da VM. O prazo absoluto é a menor proteção
administrativa independente do notebook e do guest que inclui o tempo desde a
solicitação inicial de start. `maxRunDuration` inicia em `RUNNING` e, sozinho, não
satisfaz essa origem temporal. A plataforma documenta ainda que o stop automático
pode começar até 30 segundos depois do prazo.

O timer guest não cobre falha completa de guest/systemd. O scheduling não substitui
shutdown gracioso, confirmação de `TERMINATED` nem controle financeiro. A mudança
administrativa só pode ser feita com a VM desligada e exige autorização própria.
Nenhum timer, serviço ou recurso foi modificado agora.
[Documentação Compute Engine](https://docs.cloud.google.com/compute/docs/instances/limit-vm-runtime).

Sequência futura: definir deadline e reserva; implementar offline a atestação do
próximo disparo do timer e do scheduling; com autorização, configurar scheduling
enquanto `TERMINATED` e timer guest mais curto; reabrir ambas as evidências; emitir
plano/hash exclusivo para ensaio sem geração; demonstrar encerramento e equivalência
SSH; somente depois elaborar outro plano para LIVE.

### Equivalência SSH/IAP futura

O ensaio não deve usar `run_session()` nem classificador. Um driver específico,
sempre com `try/finally`, deverá reproduzir `GcpSessionControl`: validar arquivo da
chave sem symlink e com owner/modo restritos, host key conhecida, identidade OS Login,
IAP, `BatchMode=yes`, `StrictHostKeyChecking=yes`, `ConnectTimeout=10`, sonda fixa
via `sudo -n`, e forward
`127.0.0.1:8080:127.0.0.1:8080` com `ExitOnForwardFailure` e keepalive. Pelo túnel,
deverá chamar `/health` e `/v1/models` com Bearer, aceitar apenas o envelope integral
de loading e exigir health 200 e identidade única `gpt-oss-20b`. O
fechamento deve encerrar o grupo próprio, solicitar stop e confirmar `TERMINATED`,
produzindo somente recibos privados e diagnósticos sanitizados.

### Stderr, processos e cancelamento

`StderrCapture` drena enquanto o SSH vive, preserva apenas marcadores/códigos, flags,
contagem e cauda efêmera limitada, e falha fechado acima de 64 KiB ou se a drenagem
falhar. Túnel e watchdog usam sessões de processo próprias; `killpg` não procura ou
mata processos alheios; captura e túnel são finalizados em retry, timeout, exceção e
`close()`. Mesmo se a limpeza local falhar, o stop administrativo continua sendo
tentado. Não se identificou deficiência nova que justificasse refatoração.

O cancelamento solicitado durante `open()` segue diferido até a chamada limitada
retornar; comando/boot/probe, deadline, watchdog e reserva de shutdown delimitam o
risco. Esse comportamento deve ser exercitado no ensaio futuro. Não houve alteração
dos contratos S41/S42.

O fechamento de compatibilidade anterior aprovou 156 testes dirigidos e 1892 testes
completos. A consolidação posterior restringe o contrato ao runtime fixado; seus
checks são registrados no incremento de preparação abaixo. Estado: **HTTP 503 E
MECANISMOS LOCAIS CLOSED OFFLINE; WATCHDOG ADMINISTRATIVO E EQUIVALÊNCIA SSH OPEN;
NO-GO LIVE**.

## Auditoria offline final de prontidão e segurança — S43-P

2026-10-20. Baseline Git `107955b3b8528d399528715acfcea0eda4ba2c75`,
após os checkpoints `9e05d1d` e `bb6e517`. A auditoria foi exclusivamente local:
nenhum comando gcloud, túnel, guest, endpoint, inferência, plano ou autorização foi
executado. Recibos privados e históricos permaneceram fora do Git.

| Ponto | Implementação existente | Evidência/teste | Lacuna comprovada | Decisão |
| --- | --- | --- | --- | --- |
| A — HTTP 503 | Readiness autenticado S37 e janela compartilhada S42 | Transportes simulados e sequência `MODEL_LOADING` → sucesso | Todo 503 era repetido, inclusive resposta desconhecida | VERIFIED OFFLINE após correção |
| B — watchdog/host | Guard destacado, deadline e stop administrativo; timer guest 4 h | Testes de perda do supervisor e shutdown | Suspensão, energia ou rede do host podem inutilizar guard e supervisor; 4 h excede a janela | OPERATIONAL VERIFICATION REQUIRED; bloqueia LIVE |
| C — SSH automatizado | IAP, chave explícita, BatchMode, host key estrita, OS Login e `sudo -n` | Construção do comando e gates offline; diagnóstico manual separado | Manual não prova a combinação exata usada pelo executor | OPERATIONAL VERIFICATION REQUIRED |
| D — stderr/processos | Grupos próprios, cleanup em `finally`, watchdog e stop | Testes de falhas múltiplas, deadline, cancelamento do worker e stderr de 1 MB | Pipe só era lido após exit e podia bloquear; cancelamento durante `open()` permanece diferido e limitado | PARTIALLY VERIFIED após correção |

Correção mínima A: o transporte lê o corpo somente para HTTP 503 em
`GET /health` e aceita como transitório apenas JSON exato
`{"error":{"code":503,"message":"Loading model","type":"unavailable_error"}}`.
Esse é o contrato final. O checkpoint intermediário que aceitou duas estruturas
adicionais foi posteriormente superado porque não havia evidência versionada delas.
Conteúdo, tipo, leitura ou formato divergentes
retornam `HTTP_UNAVAILABLE` permanente; 500, 401/403, health 200 inesperado e
identidade divergente também não entram no conjunto de repetição. Nenhum POST ou
retry de geração foi adicionado.

Correção mínima D: `Commands.tunnel()` inicia drenagem contínua de stderr. Somente
códigos fixos, contagem e flags ficam em memória; uma cauda temporária limitada
permite marcador entre chunks e é apagada ao EOF. Acima de 64 KiB o diagnóstico
falha fechado, mas o restante continua drenado. `close_tunnel()` encerra apenas o
grupo criado pelo controle e finaliza a captura nos caminhos de substituição,
deadline e `close()`. O stop administrativo continua sendo solicitado mesmo se a
limpeza local falhar.

O watchdog cobre morte do supervisor/worker enquanto host, credenciais e rede
permanecem disponíveis. `start_new_session=True` não cobre suspensão ou perda física.
O timer guest de quatro horas é defesa residual, não garantia de sessão de até
60 minutos. Antes do LIVE é necessário aprovar e demonstrar uma proteção curta
independente do host, sem escolher silenciosamente entre reconfiguração do timer
guest e mecanismo cloud equivalente.

Preflight operacional mínimo futuro, sem inferência: conferir identidade e estado
da VM; chave privada regular e protegida; entrada known_hosts sob strict checking;
identidade OS Login; executar a sonda fixa somente leitura com os mesmos argumentos
e `sudo -n`; abrir o mesmo forward loopback; verificar `/health` e `/v1/models`
com o Bearer aprovado; comprovar watchdog, proteção curta independente, stop e
`TERMINATED`. O diagnóstico manual anterior não substitui esse ensaio equivalente.

O controlador pode avançar à **preparação** de novo plano/hash. LIVE permanece
BLOCKED até os gates B/C passarem em ensaio autorizado e a proteção curta
independente ser comprovada. A preparação futura deverá reabrir as três entradas,
renovar direitos LIVE, fingerprints, limites e aprovação; esta tarefa não criou
nenhum desses artefatos.

Verificação final offline: **260 testes direcionados** S37/S41/S42 passaram;
suíte completa **1886 passed + 82 subtests passed** em 238,75 s, com loopback local
permitido e rede externa bloqueada. Ruff check e format verificaram 349 arquivos;
mypy passou em 141 fontes canônicas e 13 fontes S37/S42; compileall de
src/tests/scripts/demo/experimental/extensions, 1317 links/âncoras e
`git diff --check` passaram. Nenhuma operação cloud ou inferência ocorreu.

## Correção offline de prontidão SSH/IAP — S43-P

2026-10-20. **IMPLEMENTED / VERIFIED OFFLINE; LIVE PENDING.** Baseline preservada
no commit `9e05d1da75c78a15dc34b0b2c7d9e78d18ad1039`. A evidência manual posterior
informada pelo operador confirma SSH/IAP, ssh.service, aries-llm.service, health
HTTP 200 e modelo autenticado após o boot; esta tarefa não repetiu consultas GCP.
A hipótese de corrida entre RUNNING e sshd pronto permanece a explicação mais
provável, ainda dependente de revalidação operacional.
[Síntese sanitizada e limites do diagnóstico manual](s43-p-manual-ssh-iap-recovery-v1.md)
preservam o contexto sem incorporar os arquivos operacionais privados.

`GcpSessionControl.open()` calcula uma única janela `boot_until`: polling da VM,
SSH/IAP e health consomem o mesmo `boot_seconds`, limitado pelo deadline global e
reserva de shutdown. `open_tunnel()` tenta novamente apenas falhas reconhecidamente
transitórias, com backoff 1/2/4/5 s. Erros de autenticação, host key, porta local,
forwarding, diagnóstico inválido/desconhecido e falhas permanentes do endpoint
encerram imediatamente. Watchdog e gates são revalidados durante cada espera.

`Commands.tunnel()` captura stderr em memória; `tunnel_failure()` aceita no máximo
64 KiB e retorna somente códigos fixos. Nenhum texto arbitrário é persistido.
Processos falhos são drenados/finalizados antes da substituição; processo ativo é
encerrado no caminho de deadline, cancelamento ou falha. O fluxo externo continua
responsável por stop e confirmação administrativa. Não houve mudança em S39/S41,
parser, prompt, modelo, direitos, orçamento, tokens ou política de geração.

Testes com fakes e relógio simulado cobrem duas falhas transitórias antes do
sucesso sem novo start, prontidão aos 47 s, indisponibilidade até o deadline,
falhas permanentes SSH/endpoint, perda do watchdog, orçamento insuficiente e
limpeza de processos. Nenhuma chamada cloud, socket ou inferência real.

Verificação final: 140 testes direcionados S41/S42/diagnóstico passaram; Ruff
check/format, mypy de S42, compileall, 1307 links e `git diff --check` passaram.
Suíte completa no sandbox aprovou 1820 testes + 82 subtestes e reproduziu 54
falhas `PermissionError` exclusivamente nos sockets locais S36/S38. Repetição
offline com permissão de loopback: **1874 passed, 82 subtests passed** em 239,18 s.
Nenhum teste acessou GCP ou realizou inferência.

## Diagnóstico direcionado SSH/IAP — S43-P

2026-10-20. **DIAGNOSTIC REHEARSAL EXECUTED / SSH BANNER TIMEOUT CONFIRMED;
LIVE INFERENCE PENDING.** Auditoria inicial somente leitura; após aprovação
específica, ensaio sem geração executado conforme registro abaixo.
Os dez arquivos já modificados e os dois dossiês consumidos foram preservados.
S41/S42, core, modelo, parser, registry S39 e grafos não foram editados nesta fase.

### Evidências e hipóteses

- O túnel foi efetivamente tentado. Log gcloud registra `-N -L
  127.0.0.1:8080:127.0.0.1:8080`, SSH com BatchMode, StrictHostKeyChecking,
  ConnectTimeout=10 e IAP. O exemplo do responsável com porta local 18080 é
  equivalente para um cliente que use 18080; Settings aprovado usa 8080.
  Não houve evidência de porta ocupada ou ausência de comando de túnel.
- Start GCP 18:47:43.780 UTC, comando gcloud SSH às 18:47:46.293, processo SSH
  às 18:47:49.521 e saída 255 às 18:47:59.551. O proxy IAP iniciou conexão
  WebSocket às 18:47:50.104; nenhum sucesso, 403 ou rejeição explícita aparece
  no log disponível. O intervalo de aproximadamente dez segundos é compatível
  com timeout de estabelecimento/banner; não prova sua causa.
- `RUNNING` não é prova de sshd pronto. S42 abre um único túnel ao observar
  RUNNING; boot_seconds=300 limita boot/health, mas não repete um túnel que
  terminou. A espera existente é de health sobre túnel vivo, não de prontidão
  SSH anterior à conexão. Não se aumentou timeout nem se adicionou retry.
- Consulta atual confirmou mesmo ID e TERMINATED. Metadados da instância
  preservam OS Login. Usuário POSIX coincide com o comando histórico; chave
  pública local coincide com OS Login. Isso não demonstra aceitação pelo guest
  no momento da falha; não houve leitura de chave privada ou exposição de chave.
- Política IAM consultada contém owner para a conta; papel inclui as permissões
  relevantes anteriormente conferidas. Não se interpreta isso como prova de
  sucesso end-to-end ou ausência universal de políticas de negação externas.
- Firewall efetivo: TCP/22 da faixa IAP com prioridade 1000, egress deny-all
  com prioridade 900 para a tag da VM; nenhuma outra política listada nessa
  resposta. Regras mantidas sem alteração.
- Serial console por API retornou `resource ... is not ready` com VM desligada.
  Consulta de logs exportados serial/syslog no intervalo retornou zero entradas.
  Não é evidência de ausência de boot/sshd. Receita guest configura o serviço do
  modelo após network-online, não um gate de prontidão SSH; stdout/stderr do
  modelo são null. Não há timestamp disponível de sshd pronto nesse boot.

Hipótese principal: timeout na conexão inicial SSH/IAP, possivelmente tentativa
precoce após RUNNING. Prontidão guest, latência/rede do WebSocket e rejeição SSH
não podem ser distinguidas conclusivamente sem o stderr perdido. Código 255
sozinho não identifica a causa. Não se justifica mudar portas, IAM ou timeouts.

### Correção mínima da lacuna de diagnóstico

[scripts/s43_ssh_diagnostics.py](../scripts/s43_ssh_diagnostics.py) fornece uma
fronteira Commands prospectiva injetada no GCloud existente. Acrescenta somente
verbosidade SSH `-vv`; mantém transporte, segurança, timeout, portas e tentativa
única. Drena stderr em chunks de até 4096 bytes, retém no máximo 128 bytes entre
chunks em memória e persiste apenas um conjunto finito de códigos conhecidos,
contagem de bytes, EOF/erro de leitura, retorno e tempo até o relatório.
Não persiste stderr bruto, argumentos, usuário, host, chaves, tokens ou mensagens
arbitrárias. Códigos indicam texto observado, não atestação de causa remota.
Leitura incompleta é explícita. Nenhuma operação ocorre ao importar o módulo.

Testes autorais verificam marcadores, divisão entre chunks, um megabyte de saída,
mensagens desconhecidas, falha de leitura, ausência de vazamento de texto privado,
preservação do comando exceto verbosidade e rejeição de segunda tentativa.
Não há alteração em S41/S42 nem em seus fingerprints; os novos hashes do helper
e do driver ficam vinculados ao dossiê prospectivo.

### Preparação prospectiva do ensaio (antes da aprovação)

Dossiê privado `data/s43-p-ssh-diagnostic-20261020/dossier.json`, hash
`a340f51ff18c16ad067608db3ff009a1eecb182b491a414fd2753c5b12601700`.
Plano S41 `3ef56c3f4ea3b8be5395785165b8590b77da023453b24832e95d10796be15090`.
Dez minutos totais, reserva de três minutos para shutdown; US$ 1
(projeção conservadora 0,50 + margem 0,50), **zero gerações**, uma tentativa SSH
com ConnectTimeout=10. Inibidor local sleep/idle e watchdog S42 obrigatórios.
Expiração proposta 2026-10-20 23:59 UTC; exigir nova aprovação específica.
Reserva conservadora anterior: 947 s e US$ 1; com este ensaio, 1547 s e US$ 2,
sem exceder limites globais anteriores. Valores não são gasto faturado.

Mesmo grant dos três snapshots autorais apenas para baseline/identidade S41;
driver cancela após guest/health, antes de geração. Falha interrompe e fecha pelo
controle existente; relatório sanitizado é salvo após cleanup. Aprovações ausentes
bloqueiam antes de mutação. Sucesso exige guest, health, cancelamento esperado e
TERMINATED administrativo. O dossiê não autoriza geração nem piloto automático:
após analisar esse resultado, preparar a autorização prospectiva do piloto.

Verificação desta fase: 128 testes S41/S42/diagnóstico aprovados (51,81 s);
Ruff check/format globais (348 arquivos), mypy do helper, compileall e 1303 links
passaram; git diff --check aprovado. Novo plano reaberto; ausência de aprovação
bloqueou o driver antes da marca de uso. Recibo anterior reaberto e 2818 JSON
históricos inalterados. Suíte completa anterior de 1843 + 82 subtestes não foi
repetida: nenhuma mudança nos componentes históricos, somente helper diagnóstico
e testes direcionados. VM consultada TERMINATED; nenhum start/túnel/geração nesta
fase. Índice vazio, HEAD inalterado, sem commit/push/tag/CI remoto.

### Resultado do ensaio diagnóstico autorizado

O responsável aprovou explicitamente o dossiê acima. A marca foi consumida uma
única vez; aprovação, plano, driver, resultados e diagnósticos permanecem privados.
Execução de 19:18:51.376394 a 19:21:23.175674 UTC (16:18–16:21 Brasília),
151,799 segundos incluindo encerramento, dentro dos 600 segundos autorizados.
Watchdog e inibidor local ativos durante o ensaio; inibidor liberado ao término.

- Recibo independente reaberto: ABORTED / SESSION_FAILED, calls=0,
  shutdown=TERMINATED. Três resultados baseline locais; nenhuma geração ou
  transferência de snapshot ao modelo. Guest, health e identidade efetiva do
  runtime/modelo não chegaram a ser verificados nesta sessão.
- SSH retornou 255; captura de 2038 bytes até EOF, sem erro de leitura, contendo
  BANNER_TIMEOUT e CONNECTION_TIMEOUT. Nenhum stderr bruto foi persistido pelo
  helper. Seu elapsed_to_report_seconds=131,840 inclui cleanup, **não** é latência
  de conexão. Os logs gcloud situam SSH entre 19:19:12.161 e 19:19:26.628 UTC;
  o proxy iniciou WebSocket às 19:19:17.196.
- Está confirmada a expiração antes de receber o banner SSH nesta tentativa.
  Não foi observada rejeição de autenticação/chave nem conflito de porta local.
  Ainda não é possível distinguir sshd indisponível no boot de atraso/bloqueio
  do transporte IAP. Não extrapolar essa evidência para provar a causa da
  tentativa anterior cujo stderr foi perdido.
- Consulta administrativa final: mesmo ID numérico, TERMINATED, lastStart
  19:19:09.902 UTC e lastStop 19:21:20.296 UTC (130,394 segundos entre timestamps
  GCP). STOPPING não foi usado como confirmação final.
- Limite aprovado US$ 1; gasto faturado não consultado. Não há nova tarifa
  verificada nem medição de cobrança nesta sessão; reserva financeira não é
  gasto observado. Zero tokens de geração; memória guest não observada.

Reabertura independente PASS; 2818 arquivos JSON históricos fingerprintados
permanecem idênticos. Nenhum ajuste de timeout, IAM, firewall, porta, modelo,
parser ou contrato histórico foi realizado após o diagnóstico. As observações
pré-guest no recibo representam configuração esperada e gates administrativos,
não identidade de runtime medida no guest.

Próximo passo: preparar um novo plano diagnóstico, com evidência de prontidão
sshd/boot e transporte IAP, antes de propor alteração de espera/timeout. Exige
nova aprovação por hash antes de start; esta autorização foi consumida e não
permite piloto com geração. O ensaio operacional completo continua pendente.
Índice vazio, HEAD preservado; nenhum commit, push, tag ou CI remoto.

## Preparação operacional — S43-P

2026-10-20. **IMPLEMENTED / VERIFIED OFFLINE; OPERATIONAL REHEARSAL ABORTED /
LIVE PENDING.** A retomada foi aprovada e executada, mas falhou antes de gerar.
O dossiê inicial foi aprovado
explicitamente depois dos checks abaixo; os parágrafos de preparação conservam
o estado anterior à aprovação.
Baseline main `fc947774427667b400c81f5ff228963f95fa9506`, working tree e índice
inicialmente limpos. Publicação S43-M confirmada por consulta somente leitura:
[Quality 39428731618](https://github.com/FernandoGT3/ARIES/actions/runs/39428731618),
mesmo SHA, completed/success. Nenhum CI disparado neste incremento.

### Auditoria e matriz de reutilização

| Componente | Estado observado | Necessidade |
| --- | --- | --- |
| S37 v2, S11/S12, baseline | Existentes; contratos preservados | Reutilizar sem alteração |
| S41 LIVE, direitos, worker, reabertura | Implementados e testados offline | Planos e aprovação específica |
| S42 controle/watchdog | Implementados; ensaio cloud pendente | Ampliar teto prospectivo; demonstrar start/health/cancel/stop |
| GCP existente | Consulta real: mesmo ID, TERMINATED, e2-standard-8, 8 vCPUs/32768 MiB, disco READY/80 GB pd-balanced | Verificação guest somente após boot autorizado |
| Direitos LIVE | Dossiê condicional separado do registro S39 | Adoção explícita pelo responsável, vinculada ao hash |
| LangGraph S42-M/S43-M | Offline; preservado | Integração LIVE posterior; A09 incompatível continua separado |

Projeto/conta selecionados conferidos, billingEnabled=true, papel owner observado,
OS Login ativo. Firewall efetivo da VPC: ingresso TCP/22 da faixa IAP e egress
deny-all para a tag da VM; nenhuma regra de ingresso do endpoint. Chaves locais
regulares, sem symlink, modo 0600; conteúdo não exibido. Essas consultas não
demonstram acesso ao guest, identidade atual do GGUF ou start/stop bem-sucedido.
gcloud via snap não funciona no sandbox: consultas executadas com a permissão
administrativa do ambiente; não houve mutação cloud nem contorno de bloqueio.

### Limites e dossiê para revisão

Responsável aceitou 60 minutos acumulados e depois US$ 5 para a operação.
Orçamento global aproximado de R$ 1700 é declaração, não saldo consultado.
Alteração mínima: teto S42 passa de 1200 a 3600 segundos; continua exigindo
aprovações compatíveis com plano/configuração. Nenhum executor ou parser novo.

Dossiê privado `data/s43-p-20261020-prospective/`, criação exclusiva, fora do Git:
admissão dos três snapshots exatos, concessão **condicional à aprovação final**,
dois planos S41, Configs S42, firewall observado e driver operacional de uma só
execução. Não foram criados arquivos de aprovação. O driver cancela a fase de
ensaio após open/guest/readiness e exige CANCELLED, zero chamadas e TERMINATED
antes de permitir o piloto. Falha não autoriza repetição ou nova geração.

- Ensaio: 1200 s, zero gerações, US$ 1 (estimativa conservadora 0,50 + margem 0,50).
- Piloto: 2400 s, até três gerações, US$ 4 (estimativa 1,50 + margem 2,50).
- Reserva de shutdown: 300 s em cada fase; duração inclui inicialização e stop.
- Mesmo modelo/runtime/protocolo v2; saída 1024 tokens/chamada; timeout 185 s;
  reserva de prompt 8192 tokens por item, agregado máximo 27648.
  Mensagens UTF-8 medem 4709/4699/4715 bytes; reserva não é tokenização medida.
- Ordem original, zero retries/fallback; resposta inválida isolada permite próximo
  item; falha operacional, identidade, direitos ou limite interrompe.
- Validade proposta até 2026-10-20 23:59 UTC; expiração exige novo plano/aprovação.
- Retenção proposta: auditoria privada local do TCC, sem redistribuição nem
  exclusão automática. Nenhum corpus real, oito funcionais ou 60 científicos.

Estimativa de referência para uma hora: US$ 0,28400456, somando compute histórico
0,26804568/h, IPv4 0,005/h e rateio do disco 80 × 0,000136986/h.
[Disco](https://cloud.google.com/compute/disks-image-pricing) e
[IPv4](https://cloud.google.com/vpc/network-pricing) conferidos na tabela pública;
a tarifa atual de compute não foi reconfirmada. Impostos/câmbio e Billing efetivo
não medidos. Projeção conservadora total US$ 2 + margem US$ 3 não é garantia de
corte do provedor. Não se presume crédito disponível nem gratuidade por token.
Watchdog depende de host/rede/credenciais; timer guest histórico de quatro horas
é defesa adicional, não garantia da janela curta.

### Verificação e estado

109 testes S41/S42 passaram, incluindo limites 1200/2400/3600 aceitos com
aprovações correspondentes, 3601 rejeitado e plano alterado sem aprovação rejeitado.
Suíte completa: **1843 passed, 82 subtests passed**, 237,67 s, com permissão de
loopback. A execução inicial no sandbox teve 54 falhas de socket/PermissionError
nas interfaces S36/S38 e 1789 testes aprovados; não se alterou código histórico
para contornar essa limitação ambiental. Ruff check/format passaram (346 arquivos),
mypy padrão passou (141 fontes) e S41/S42 passaram (12 fontes); compileall,
1300 links/âncoras e git diff --check passaram. Driver privado rejeitou ausência
de aprovação antes de construir controle ou marcar uso; não foi executado live.
Inventário privado inicial contém 2818 JSON históricos de até 1 MiB, rechecados
sem mudança; não inclui pesos nem bancos.
Core, prompts/parsers, registry S39, S42-M/S43-M e frontend não modificados.
Até o fechamento da preparação, zero start/stop, túnel ou geração; então a VM
estava TERMINATED. Níveis B/C/D ainda não demonstrados; sem promoção científica,
commit, push, tag, merge ou CI remoto.

### Tentativa autorizada e interrupção operacional

O responsável aprovou o dossiê inicial e os dois planos em resposta explícita.
Às 13:45 UTC, o preflight real rejeitou `INSTANCE_MUST_BE_TERMINATED`, antes de
start, túnel ou geração. A mesma VM estava RUNNING desde 13:37:23.066 UTC por
start externo. O responsável confirmou que a iniciou para o teste e autorizou
desligar. A marca de uso do dossiê foi preservada; não se repetiu a execução.

O stop autorizado foi solicitado e a consulta observou STOPPING. O host local
entrou em suspensão às 13:47:47 UTC e retomou às 18:43:14 UTC, conforme journal
systemd-suspend. O controle retornou SHUTDOWN_UNCONFIRMED; esse recibo permanece
intacto. Consulta administrativa posterior confirmou TERMINATED e
lastStopTimestamp=13:49:09.433 UTC. Intervalo entre start/stop informado pela GCP:
706,367 s; não houve geração pelo agente. Confirmação tardia não demonstra
supervisão contínua, janela garantida ou ensaio S42 bem-sucedido.

Correção operacional mínima proposta: launcher `systemd-inhibit` temporário para
sleep/idle, liberado ao terminar o processo. Aquisição/liberação local testada
com `/usr/bin/true`; nenhuma alteração persistente ou recurso cloud criado.
Perda de energia/rede e suspensão forçada permanecem riscos residuais.

Novo dossiê privado em `data/s43-p-20261020-resumption/`: reserva conservadora de
13 minutos e US$ 0,20 para a sessão externa já encerrada; ensaio de até 20 minutos
e piloto de até 27 minutos, somando no máximo os 60 minutos e US$ 5 originais.
Novos planos reabertos, mesmos snapshots, grant, modelo e software, três gerações
totais no máximo; zero retries de geração. Aprovação final dos novos hashes
pendente; nenhum arquivo anterior apagado, reescrito ou reautorizado implicitamente.
Nível B não concluído; C/D não executados. VM comprovadamente TERMINATED na
consulta posterior, zero resultados novos de modelo e nenhum gate promovido.

### Retomada aprovada e fechamento observado

Após aprovação explícita do novo dossiê, autorizações foram registradas sem
reescrever as anteriores. Launcher com inibidor sleep/idle foi usado e sua
presença em modo block foi conferida durante a operação. O watchdog destacou-se,
gravou ACK antes do start e observou saída do estado TERMINATED.

Ensaio S41: início 18:47:24.924747 UTC, fim 18:50:11.755877 UTC,
**166,831 s**, estado **ABORTED / SESSION_FAILED**, calls=0,
shutdown=TERMINATED. Três resultados reais da baseline foram persistidos; nenhuma
tentativa LLM, saída, abstenção LLM, erro de parser ou consumo de tokens foi
observado. Os três casos previstos no piloto são **NOT EXECUTED**.
Não confundir proveniência LIVE do controle/sessão com inferência observada.

Logs locais gcloud identificam SSH/IAP encerrado com **return code 255**:
SSH iniciado às 18:47:49.521 UTC, saída às 18:47:59.551 UTC. O comando continha
ConnectTimeout=10; a coincidência temporal é indício, não prova de causa raiz.
Stderr do túnel foi descartado pelo controle histórico. Não se pode distinguir
timeout de prontidão, falha de conexão ou outro erro SSH com a evidência atual.
Nenhuma sonda guest concluída ou atestação atual de GGUF/runtime foi produzida.
O código sanitizado da sessão não preserva esse detalhe e permanece inalterado.

O controle solicitou stop e confirmou TERMINATED às 18:50:11.753941 UTC.
Consulta independente posterior confirmou mesmo ID e estado, com timestamps
GCP de start 18:47:43.780 e stop 18:50:07.237 UTC (intervalo 143,457 s).
Túnel encerrado; done.json persistido; inibidor liberado. A fase piloto não foi
iniciada porque o ensaio não comprovou guest/health/cancelamento.
Não houve retry de geração, repetição automática, alteração de timeout/parser,
novo boot corretivo ou remoção da marca de uso.

Reabertura independente S41 passou; comparação dos três itens NOT_COMPARABLE.
Configurações/hashes/rights e recibos privados preservados. O hash lógico do
ensaio e hashes dos logs de diagnóstico constam de closure.json privado.
Somando os intervalos start/stop informados pela GCP nas duas sessões:
849,824 s (14 min 9,824 s). Esse cálculo não substitui Billing; o intervalo
supervisionado da retomada inclui também overhead anterior ao start observado.
Compute ilustrativo com tarifa histórica: aproximadamente US$ 0,0633; incluindo
rateio de disco/IP, aproximadamente US$ 0,0670, antes de outros encargos.
Gasto faturado e tokens não medidos; nenhuma alegação de teto garantido.

Aceite: A verificado offline; B **parcial** (start/watchdog/stop confirmados,
guest/health/cancelamento planejado não concluídos); C/D **não executados**.
Próximo passo mínimo: obter diagnóstico sanitizado de SSH/IAP/prontidão em
ensaio prospectivo próprio, com novo plano/aprovação; não aumentar timeout por
suposição nem repetir recibos consumidos. Somente após B passar, realizar as
três inferências e posteriormente integrar o executor autorizado ao nó A05 do
grafo S43-M. A06/A08/A09 LLM e incompatibilidade A09 continuam fora desta tarefa.

Checks finais após documentação: 1302 links/âncoras sem problemas, diff --check
aprovado, 2818 JSON históricos inalterados e reabertura independente aprovada.
Nenhum processo correspondente ao runner/watchdog restante; inibidor liberado.
HEAD permanece `fc947774427667b400c81f5ff228963f95fa9506`, índice vazio,
dez arquivos versionáveis modificados; os dois dossiês privados não são rastreados.
Nenhum commit, push, tag, merge ou disparo de CI remoto.

## Agentes contextuais offline — S43-M

2026-10-19–20. **IMPLEMENTED / VERIFIED LOCALLY**, no alcance SIMULATED offline.
Incremento local sobre main
`7ee328574faaaad6811d6476fea2d7497b9603f4`, inicialmente limpo. Publicação S42-M
e Quality 39349243927 success foram confirmados na tarefa anterior. Nenhum novo
commit, push, tag, merge ou CI remoto. [Contrato](contextual-multiagent-offline-v1.md),
ADR-046. No fechamento de implementação ainda não havia commit/push/tag/merge/CI.
Implementação própria em extensions/s43_m, seleção opcional de nós no
construtor S42 e testes novos; core, contratos e baselines históricos intactos.

### Auditoria e decisões de integração

Reutilizados admissão/direitos S37, preparação S11, contratos S12/S32/S33,
parse_final/locate v2, FAISS lexical S42 e mensagens langchain-core instaladas.
Nenhuma dependência adicionada. Adapter GCP aceita somente os três snapshots
originais; não foi usado para contornar allowlist com os seis documentos S37.
FunctionalAnalysisResult e S34 exigem métodos baseline: envelope experimental
separado, prioridade BLOCKED sem score na trilha simulada. Não renomear métodos.

Inventário local encontrou pesos históricos; não demonstrou executor generativo
autorizado e operacional nem embedding semântico compatível. Nenhum modelo,
download, endpoint ou GCP executado. Simulação lê mensagens reais e devolve
referências de contexto recebido, sem representar comportamento de um LLM.

### Demonstração final e reabertura

Comando: `PYTHONPATH=src:extensions:experimental .venv/bin/python -m s43_m demo data/s43-m-final-20261020`.
Snapshots preparados uma vez, idênticos em todos os cenários. Outputs/recibos
privados ignorados pelo Git; diretórios exclusivos, sem sobrescrever ensaios.

| Cenário | Execução verificada | Resultado |
| --- | --- | --- |
| A baseline | 6 documentos, componentes determinísticos reais | A05/A06/A08/A09 SUCCEEDED; 2 relevant, 1 irrelevant, 3 abstained |
| B contexto | 6 documentos, SIMULATED | Três agentes SUCCEEDED; 30 referências de contexto somadas nas tentativas; A09 BLOCKED |
| C sem contexto | Mesmos snapshots/método, SIMULATED | Três agentes SUCCEEDED; zero referências enviadas; A09 BLOCKED |
| D inválido | 6 respostas sintéticas inválidas | A05 INVALID_RESPONSE; extração/resumo/prioridade SKIPPED |
| Repeat | Nova execução B | Mesmo hash lógico e ordem; recibo/tempos próprios |

B/C preservam 2 relevant/1 irrelevant/3 abstained, sete menções e um evento
candidato com negação explícita. Resumos: quatro SUMMARIZED, um TEXT_UNAVAILABLE,
um UNSUPPORTED_LANGUAGE; baseline tem três SUMMARIZED e um NO_SUITABLE_SENTENCE.
Diferenças decorrem da fixture de transporte, não demonstram ganho científico.
Tokens/modelo/runtime observados null; zero alertas autorizados.

Hashes lógicos da execução final:

- A: `296f153b796b76048ad67acebedfc5c5ed5c5bff97c7d11bfed0d466ffdb94a3`.
- B/repeat: `c9108063c97219eb84c1c85005b637653834a0e6d595d63775f037ff73592449`.
- C: `72d3a6638d6a900ad37fa830205d889dd3b92c9a896943787be11b7c9a22f470`.
- D: `27680943502b7e68bdc1a80d54400cc1d00d41c5a60a24861ad9b7101cf68a61`.

Os cinco bundles foram reabertos independentemente. Teste bloqueia grafo,
executor, preparação e busca durante consulta. Reabertura valida hashes,
admissão/direitos e respostas; não realiza nova análise. Hash não é assinatura.

### Verificação e preservação

Testes direcionados S42/S43: **49 passed**, incluindo 30 S43; modos bloqueados,
contexto vazio/indisponível/versão/direitos, identidade, literalidade Unicode,
ambiguidade, negação/incerteza, separação de instruções adversariais, timeout,
interrupção, dependências, consumo/controle negativo e adulteração de bundles.
Durante desenvolvimento, checks expuseram timestamps na mensagem upstream e
validação indevida da projeção parcial como bundle completo: corrigidos na extensão,
sem relaxar contratos nem modificar testes históricos.

Suíte completa inicialmente sob sandbox: 1783 passed, 54 falhas por restrições
de sockets locais, 82 subtests passed. Reexecução final com permissão para sockets
locais: **1839 passed, 82 subtests passed**, em 229,99 segundos; inclui os dois
testes adicionais de qualificadores. Nenhum teste histórico alterado ou removido.

Ruff check/format, mypy core (141 fontes) e extensões S42/S43 (11 fontes), compileall
e pip check passaram. Check de links: **1295 links/âncoras, zero problemas**;
`git diff --check` passou. Comandos finais:

```bash
.venv/bin/pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
MYPYPATH=src:extensions:experimental .venv/bin/mypy extensions/s43_m extensions/s42_m --follow-imports=silent --ignore-missing-imports
.venv/bin/python -m compileall -q src tests scripts demo experimental extensions
.venv/bin/python -m pip check
.venv/bin/python scripts/check_links.py
git diff --check
```

Não se alterou workflow, manifesto de dependências ou frontend.

S42 histórico reaberto com checkout temporário extraído de HEAD publicado,
sem alterar seus verificadores/recibos. Normal/replay conservam
`6c7f566581f315860ba93e73bb7eb86ee302216307b59f13f41567e2265cb1f4`;
controle de falha conserva
`210b3985c35180d942180e280fca2d01aa15eeae58756ca2a3c0feedf24eaf7a`.
Os 19 arquivos daquele workspace mantiveram hashes durante a reabertura.
Quatro bancos SQLite dos workspaces finais S42/S43 passaram integrity_check em
leitura. Isso não constitui nova reauditoria de todo corpus histórico.

O construtor S42 mudou prospectivamente; seu fingerprint atual não é o publicado.
Não atualizar âncoras históricas para forçar compatibilidade. A árvore core,
S37/S39/S41/S42-P, parsers v1/v2, configuração científica, GCP e frontend não
recebeu alterações. Índice vazio; dados privados continuam ignorados.

### Limitações e continuidade

SIMULATED não é inferência real; recuperação lexical não é embedding semântico;
contexto recebido não prova resposta correta. A09 experimental BLOCKED é lacuna
explícita. Sem executor local/replay de modelo compatível, métricas, A07, humanos,
notificações ou promoção de S15/S17/S24/S25 e SCI-Q01–Q09. Convergência com S43-P,
prioridade compatível e autorização do executor ficam para tarefa própria.

## Grafo funcional offline — S42-M

2026-10-19. **IMPLEMENTED / VERIFIED LOCALLY**; sem LIVE, GCP ou publicação Git.
Baseline main `10db297f95d88179f1ef29c175ba6584747fc630`, working tree inicialmente
limpo. [Contrato e matriz de auditoria](functional-multiagent-graph-v1.md), ADR-045.
TCC I e contratos existentes orientaram a divisão A04/A05/A06/A08/A09; suporte
contextual e validação técnica não foram chamados de A07 ou revisão científica.

StateGraph real executa os cinco componentes históricos em nós separados, com
recuperação lexical FAISS entre preparação e classificação. Quatro fragmentos
autorais versionados, top-3, sem embeddings baixados ou consumidor na baseline.
Admissões S37 dos seis snapshots autorais são recriadas em workspace novo;
direitos e identidade são revalidados no plano, execução e consulta. Não há
execução de bundles históricos, documentos reais, oito funcionais ou 60 científicos.

### Demonstração e qualidade

Demonstração preliminar privada: seis documentos, duas classificações relevant,
uma irrelevant e três abstenções; sete menções, dois eventos candidatos, três
resumos SUMMARIZED e quatro evidências; scores 4/2/0 e dois candidatos à revisão,
zero alertas autorizados. Negação preservada no exemplo autoral; contagens não
medem qualidade científica. Replay com mesmo conteúdo lógico. Controle negativo
explícito injeta indisponibilidade do contexto, sem produzir hits fictícios;
os seis resultados da baseline permanecem independentes.

Execução final em workspace privado `data/s42-m-final-20261019`: normal/replay com
hash lógico `6c7f566581f315860ba93e73bb7eb86ee302216307b59f13f41567e2265cb1f4`;
hits FAISS por fixture: 3/3/1/0/0/3. Controle negativo tem seis falhas de recuperação,
zero falhas de domínio e os mesmos resultados baseline. Reabertura em processo
independente com execução do grafo e busca bloqueadas: três bundles aceitos,
17 arquivos com mesmos hashes antes/depois, dois bancos **novos da demonstração**
com integrity_check=ok e foreign_key_check vazio. Recibo verification.json privado.
Esse check não é reauditoria integral dos bancos históricos.
Tentativas preliminares preservadas, não reescritas após alterações do código.

Ruff check/format (338 arquivos), mypy core+extensão (146 fontes), compileall,
pip check e diff check passaram. Links: 1.277 locais, zero problemas.
Suíte inicial restrita: 1.754 PASS + 82 subtestes, 54 PermissionError nos sockets
dos testes HTTP históricos S36/S38; nenhum teste novo falhou nessa execução.
Repetição com sockets locais permitidos e bloqueio externo do conftest preservado:
**1.809 PASS + 82 subtestes**, 221,93 s. Inclui os 19 testes novos S42-M.
Falhas anteriores eram restrição ambiental, sem alteração dos testes históricos.

Comandos finais:

```bash
PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q
.venv/bin/ruff check
.venv/bin/ruff format --check
MYPYPATH=src:extensions .venv/bin/mypy src extensions/s42_m
.venv/bin/python -m compileall -q src tests scripts extensions experimental demo
.venv/bin/python scripts/check_links.py
.venv/bin/python -m pip check
git diff --check
```

Testes cobrem execução efetiva de StateGraph/FAISS, equivalência com componentes
isolados, falha em cada etapa, abstenções/ausências, recuperação vazia/falha,
identidade e versão, prova de contexto, adulteração de envelope/trace/duração,
interrupção e nova execução, direitos pela reabertura S37, consulta sem análise,
tracing desativado mesmo com variável de ambiente ativa e rede externa bloqueada.

### Preservação e continuidade

Core/contratos S11/S12/S31–S35, S37/S39/S41/S42-P, GCP e frontend permanecem
fora das alterações. Dependências somente na extensão e manifesto de desenvolvimento;
`requirements.txt` continua intacto. Resultados/recibos permanecem privados sob data/.
Nenhum commit, push, tag ou CI remoto. S43-M funcional, S43-P operacional,
convergência LLM, portal de feedback e avaliação científica exigem escopos próprios.
S19 UNRESOLVED; S24 PENDING/Ready=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S30 READY_FOR_MACHINE_PASSES=NO; A07/OQ-009 e SCI-Q01–Q09 pendentes; P4 parcial;
P5 científico NOT STARTED. Nenhuma anotação, avaliação, gold ou gate promovido.

## Controle operacional mínimo — S42-P

2026-10-19. **IMPLEMENTED / VERIFIED OFFLINE; LIVE NOT AUTHORIZED.**
[Contrato operacional](gcp-operational-control-v1.md), aplicação de ADR-044.

### Auditoria inicial e reutilização

Branch main, HEAD/local origin/main `4d37f53b3327b5ad3280ae3d8ce0c756e3dffacf`,
índice/working tree inicialmente limpos. `git ls-remote origin refs/heads/main`
confirmou o mesmo SHA. `gh run view 39315573328` confirmou workflow Quality,
evento push, main, SHA exato e success; jobs Python/frontend aprovados.
[Publicação S41](https://github.com/FernandoGT3/ARIES/actions/runs/39315573328)
é anterior: nenhuma execução de CI foi disparada nesta tarefa. Registro local
S41 abaixo preservado, inclusive suas lacunas à época da entrega.

Auditoria local cobriu AGENTS/arquitetura/ADRs 040/043/044, S40/S41, contratos
S11/S12/S15, código S37-v1/v2/S39/S41 e receita gcp.sh/guest. Confirma-se que
SessionControl era apenas interface; start/stop e health já existiam, mas não
integração de identidade/limites/encerramento ao supervisor. Matriz de doze
capacidades foi apresentada antes da implementação e está no contrato S42.
Reutilizados gcloud, readiness/HttpTransport, S41 gates/worker/Event/finally,
armazenamento/hash S39; não foi criado SDK ou novo provisionamento.

### Implementação e limites

Seis módulos em extensions/s42_p, README próprio e testes. Configuração privada
vinculada a aprovação operacional, recurso fixo com ID numérico, gates S41,
comandos sem shell local e com timeout, start-intent antes de mutação incerta,
túnel próprio, sonda guest somente leitura e confirmação administrativa de stop.
Watchdog em sessão de processo separada, ack antes do start, lease/hash e deadline;
independente do worker/supervisor, mas dependente do host, rede e credenciais.
O timer guest histórico de quatro horas não garante a janela curta do piloto.
Nenhuma flag/arquivo local equivale à autenticação institucional ou aprovação
jurídica. Orçamento continua estimativa a aprovar, sem consulta de Billing.
O limite local de 1.200 segundos é controle conservador S42, não requisito acadêmico
definitivo; eventual ampliação requer nova configuração, verificação de custos e
autorização vinculada à sessão. Disponibilidade orçamentária declarada não comprova
saldo GCP nem cria teto automático de faturamento.

Não houve inferência, start/stop, túnel, chave lida para execução ou sonda no guest.
O caminho operacional real permanece não ensaiado. S42 não declara READY FOR
LIVE nem OPERATIONALLY VERIFIED WITH GCP. S43 pode preparar aprovações/ensaio
sem inferência, mas execução depende de autorização específica e evidências
reais; S42-M pode seguir independentemente. Não há orçamento ou direito concedido.

### Evidências GCP separadas

| Nível | Comando / evidência | Conclusão |
| --- | --- | --- |
| A — offline | Fixtures autorais e subprocesso local destacado sem start-intent | Controle testado; nenhum efeito cloud ou inferência nos testes S42 |
| B — leitura real | gcloud compute instances describe com project=aries-llm, zone=us-central1-a e projeção limitada | ID 6304499999093095626, aries-llm-dev, e2-standard-8, TERMINATED; projeção não comprovou disco/guest atuais |
| B — adaptador real | `PYTHONPATH=src:extensions:experimental .venv/bin/python -m s42_p` | Identidade/selfLink exatos, GCP_ADMINISTRATIVE, TERMINATED às 2026-10-19T20:35:27.128165+00:00 |
| C — operacional | NOT PERFORMED / NOT AUTHORIZED | Start/stop, guest/health, watchdog cloud e confirmação de encerramento de uma sessão permanecem pendentes |

A resposta administrativa resumida foi registrada acima; nenhum recibo de sessão
ou inferência foi fabricado. Consultas administrativas não alteram VM/IAM/firewall.
A configuração histórica (CPU/memória/disco/modelo/runtime/segurança) é candidata,
não configuração atual verificada. Billing, saldo e permissões start/stop não
foram confirmados; não inferir autorização a partir de describe bem-sucedido.

### Checks e preservação

| Comando | Resultado |
| --- | --- |
| `.venv/bin/python -m pytest -q tests/test_s42_p.py` | 49 PASS, 26,59 s |
| Regressão dirigida S42/S41/S39/S37-v1/v2 | 289 PASS, 56,90 s |
| `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q` | 1.790 PASS + 82 subtestes, 190,45 s; sockets locais permitidos |
| `.venv/bin/ruff check` / `.venv/bin/ruff format --check` | PASS / 329 arquivos |
| `.venv/bin/mypy` | PASS, 141 fontes |
| `MYPYPATH=src:extensions:experimental .venv/bin/mypy extensions/s42_p` | PASS, seis fontes |
| `.venv/bin/python -m compileall -q src tests scripts extensions experimental demo` | PASS |
| `.venv/bin/python scripts/check_links.py` | 1.256 links/âncoras locais, zero problemas |
| Parser Markdown Prettier local, sem escrita, nos documentos novos e development | PASS |
| `git diff --check` | PASS |

Testes cobrem recurso divergente/inexistente/ocupado, falha administrativa,
direitos ausentes/revogados, plano/hash, autorização expirada, orçamento inválido,
configuração incompleta, deadlines, falhas de health/guest/guard/rede, cancelamento
e interrupção com finally, start incerto, stop aceito sem confirmação, polling
expirado, recurso substituído, repetição segura, lease adulterada, subprocesso
recolhido e erro sanitizado. Cancelamento real do worker permanece coberto na
regressão S41; os casos S42 de falha/cancelamento exercitam a fronteira de controle.
Processo watchdog real foi iniciado somente localmente, sem start-intent: nenhum
comando GCP. Nenhum resultado SIMULATED foi tratado como observação operacional.

Diff dos diretórios src, experimental, extensions/s39_p, extensions/s41_p,
aries-gcp-endpoint, frontend, config, dependências e CI vazio em relação ao HEAD.
Fingerprints S39/S41 comparados em teste, sem mudança. Sem escrita deliberada
em bancos/resultados privados; testes usam diretórios temporários e fixtures.
Não se reexecutaram corpus, verificadores históricos ou modelos; não se afirma
nova auditoria integral dos bancos históricos. Dados/segredos continuam ignorados;
inventário versionável contém apenas código novo, testes e documentação.

S19 UNRESOLVED, S24 PENDING/Ready=NO, guia NOT FROZEN, S28 NO_ELIGIBLE_WINNER,
S29 modelo decidido, S30 READY_FOR_MACHINE_PASSES=NO, A07 pendente, OQ-009 aberta,
P4 parcial/P5 científico NOT STARTED. Nenhum protocolo ou resultado reinterpretado.
Índice vazio, HEAD preservado e alterações locais para revisão. Nenhum commit,
push, merge, tag ou CI remoto. A consulta ao CI anterior foi somente leitura.

## Supervisão prospectiva offline — S41-P

2026-10-19. **IMPLEMENTED / VERIFIED OFFLINE; LIVE NOT AUTHORIZED.**
[Contrato canônico](prospective-live-supervision-v1.md),
[ADR-044](15-decisions.md#adr-044--supervisão-prospectiva-separada-do-registro-s39).

### Auditoria e baseline

Branch `main`, HEAD e referência local origin/main
`48e2d102c82d29dbd3bbcb21d867a89faadb26ed`, índice e working tree inicialmente
limpos. Esse é o commit documental S40-P, publicado na tarefa anterior com
[Quality 39257468448](https://github.com/FernandoGT3/ARIES/actions/runs/39257468448)
success (jobs Python/frontend). Registro de publicação recuperado do contexto
anterior; nesta tarefa não houve consulta remota ou novo CI. O fechamento local
S40 abaixo permanece histórico. Nenhuma mudança preexistente foi descartada.

Lidos AGENTS/arquitetura/ADRs, plano S40, comparação S39, contratos S11/S12/S15,
estratégia LLM, registros v1/v2, direitos e protocolos científicos. Código confirma:
registry S39 não aceita LIVE, direitos de suas admissões proíbem live e adapter v2
aceita somente as três referências autorais exatas. Fingerprint S39 inclui todo
`experimental/`; portanto extensão irmã evita invalidar aquele software histórico.
Não se tratou a proposta de estudo independente de anotadores externos como decisão
aprovada pelo orientador. Nenhum contrato científico foi alterado.

### Incremento e limites reais

Criados seis módulos em `extensions/s41_p/` e testes próprios. Plano/hash específico,
grant prospectivo com RightsRecord por artefato, aprovação vinculada a plano/modo,
marca de uso exclusiva, limites explícitos e interface SessionControl separada do
transporte. Reutilização efetiva da baseline original, adapter v2, parser de
evidências e persistência privada S39. Nova proveniência LIVE não é inserida no
registro antigo; default rejeita execução sem opt-in e gates completos.

Supervisor em processo spawn, com timeout, cancelamento, revalidação periódica,
orçamento/token fit e finally de encerramento, testado apenas com fixtures.
Tentativas/resultados independentes, JSON final sem raciocínio oculto, hashes,
tempos e consulta sem nova análise. COMPLETE não afirma validade de todas as
respostas; abstenção válida, resposta inválida e erro operacional são separados.
Motivos conhecidos são códigos; texto arbitrário de exceção não vai ao recibo.

**Lacuna operacional explícita:** SessionControl é interface, sem implementação
GCP. Preflight real, recursos/identidade observados, watchdog independente,
cancelamento remoto, duração limitada das chamadas de controle e confirmação
administrativa de TERMINATED exigem integração/ensaios posteriores. Estado
TERMINATED nas fixtures não é estado da VM. Nenhum orçamento/direito/aprovação
real foi criado; declarações locais não são assinaturas nem validação jurídica.
Valores S40 permanecem propostas. Não se acessou GCP/Billing ou chave privada.

### Verificação local

Testes usam somente arquivos temporários sintéticos TEST_ONLY, sem corpus ou
credenciais. Cobrem autorização ausente/divergente/expirada/revogada, modo errado,
mudança de entrada/direito/grant/config/hash, preflight divergente, orçamento e
tokens, deadline anterior/durante geração, timeout, cancelamento/revogação durante
worker, resposta inválida com políticas distintas, limite de chamadas, shutdown
incerto, interrupção, uso único, adulteração e consulta sem análise. Regressão
S39 executa baseline+simulação antes de S41 e reabre bytes/hashes intactos depois.
Teste unitário do worker LIVE usa HttpTransport substituído por fixture; não é
inferência real nem recibo de observação LIVE.

| Comando | Resultado |
| --- | --- |
| `.venv/bin/python -m pytest -q tests/test_s41_p.py` | 56 PASS, 20,25 s |
| Regressão dirigida S41/S39/S37-v1/v2, antes dos seis casos finais | 234 PASS, 27,88 s |
| `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q` com sockets locais permitidos | **1.741 PASS + 82 subtestes**, 184,91 s |
| `.venv/bin/ruff check` / `.venv/bin/ruff format --check` | PASS / 321 arquivos |
| `.venv/bin/mypy` | PASS, 141 fontes |
| `MYPYPATH=src:extensions:experimental .venv/bin/mypy extensions/s41_p` | PASS, seis fontes |
| `.venv/bin/python -m compileall -q src tests scripts demo experimental extensions` | PASS |
| `.venv/bin/python scripts/check_links.py` | PASS, 1236 links/âncoras, zero problemas |
| Parsing Markdown via Prettier local | PASS, 11 documentos |
| `git diff --check` e conferência de preservação | PASS; todas as linhas históricas dos dez documentos modificados preservadas |

Primeira rodada dirigida revelou exceção de parsing que escapava do verificador;
agora convertida em ContractError explícito, sem reparo de conteúdo. O worker
passou de fork para spawn para não herdar estado de threads de cancelamento.
Nenhum teste histórico foi alterado para obter aprovação.

Primeira suíte completa no sandbox: 54 falhas ambientais em testes HTTP históricos
S36/S38, 1.687 PASS + 82 subtestes, 184,54 s. O sandbox bloqueou sockets, inclusive
127.0.0.1; diagnóstico isolado reproduziu PermissionError/EPERM. Repetição da mesma
suíte com permissão para sockets locais: todos passaram, conforme tabela. Sem
alterar testes, acesso externo, inferência ou cloud. Frontend não foi modificado;
seus checks não foram repetidos neste incremento Python/documental.

### Preservação e continuidade

Diff histórico vazio em src/aries, experimental, extensões S37/S39, frontend,
config, infraestrutura GCP, dependências e workflow. Arquivos antigos dos documentos
foram preservados com acréscimos de estado e referência. Corpus, bancos e recibos
privados não foram abertos ou reescritos; não se alega nova auditoria integral
desses bancos. S39 sintético reaberto é evidência de regressão, não reexecução de
resultados privados históricos. Nenhum dado real entrou em testes ou no diff.

S19 UNRESOLVED; S24 PENDING/Ready=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente; OQ-009 aberta;
P4 parcial; P5 científico NOT STARTED. Sem métricas, humano, feedback, RAG,
LangGraph, extração/sumarização LLM ou frontend. Próximo passo é controle operacional
testado, seguido de direitos/limites e autorização específica de sessão.

Índice vazio e mudanças locais para revisão. Nenhum commit, push, merge, tag,
CI remoto, VM, túnel, aquisição ou transmissão de documentos nesta entrega.

## Planejamento do piloto LLM — S40-P

2026-10-17: **plano IMPLEMENTED / VERIFIED LOCALLY; PLANNED / LIVE NOT AUTHORIZED**.
[Plano canônico](experimental-llm-live-pilot-plan-v1.md), apenas documentação.
Baseline `main`, HEAD/origin/main local
`28b0948d7397132c9c7cd692f3cbf2ce2038d17e`, divergência 0/0, índice/working tree
inicialmente limpos. Remoto configurado FernandoGT3/ARIES; nenhuma nova consulta
remota ou verificação de CI. Publicações anteriores lidas no histórico local.

Inspeção de S39 methods/inputs/storage e S37 config/transport/protocol/adapter v2:
LIVE ausente do registry; LIVE_BLOCKED não é executor. Direitos S39 declaram
“No live inference”. Adapter aceita somente as três referências sintéticas exatas;
Python/runtime faz parte da identidade. Essas lacunas exigem integração prospectiva,
nova evidência de direitos e autorização, sem modificar recibos ou allowlists aqui.
Configuração guest/modelo é histórica, transcrita da seção S37-GCP.1 abaixo,
não observação atual. Tarifa e orçamento atuais não verificados; estimativa total
incompleta, teto USD/margem/aprovação pendentes. Nenhuma chamada GCP/Billing.

Criadas 21 seções de planejamento, matriz de prontidão, quatro categorias de
entradas, template documental não executável, limites propostos (três gerações,
20 minutos incluindo shutdown, zero retry/fallback), política de falhas e quatro
níveis GO/NO-GO. Próximo passo é engenharia da integração/supervisão em tarefa
própria, depois aprovação específica e preflight; não iniciar live por este plano.
Sem ADR nova: aplicação das fronteiras ADR-040/043, sem decisão material executável.
Guia/evaluator e preparação científica permanecem inalterados.

Validação documental: links/âncoras locais, estrutura Markdown, template JSON,
revisão cruzada de contratos e checklist, privacidade e `git diff --check`.
Resultado: 1215 links/âncoras, zero problemas; nove Markdown parseados com
Prettier; 21 seções e JSON do template conferidos. Check auxiliar confirmou
que todas as linhas históricas dos oito arquivos existentes permanecem em ordem.
O primeiro harness Node falhou ao chamar git por EPERM; repetido sem subprocesso,
o parsing passou. Não foi falha documental nem exigiu alteração de permissões.
Somente Markdown alterado; nenhuma alteração executável/configuração/dependência.
Suíte de runtime não executada por escopo exclusivamente documental. Históricos
versionados fora dos documentos atualizados idênticos ao HEAD; seções históricas
dos documentos mantidas. Corpus, bancos e recibos privados não foram abertos nem
reescritos; não se alega nova revalidação de seus hashes/integridade nesta tarefa.
Índice vazio; sem commit, push, tag, CI remoto, VM, túnel, inferência ou transmissão.


## Comparação experimental prospectiva — S39-P

2026-10-16. **IMPLEMENTED / VERIFIED LOCALLY.** Camada experimental isolada, por
[ADR-043](15-decisions.md#adr-043--comparação-experimental-por-snapshot-preparado-exato)
e [contrato canônico](experimental-classifier-comparison-v1.md).

**Publicação posterior verificada em 2026-10-17:** commit
`d1c7e9bc2515228b16ad0c27b31dc977fd56d446` em `main`,
[Quality 38975758478](https://github.com/FernandoGT3/ARIES/actions/runs/38975758478)
`completed/success`, evento `push`, jobs `quality` e `frontend` aprovados. Esta nota
não reescreve o fechamento local nem atribui o CI a outro incremento.

### Entrada e auditoria

Branch `main`, HEAD `11bf283aebfa1d9784063fd497ca990a9d2e8e95`, working tree e índice
inicialmente limpos, referência local origin/main no mesmo commit. Publicação
S41-UI/Quality 38955389962 success foi conferida na tarefa imediatamente anterior;
esta sessão não executou novo CI remoto nem refez consulta remota. O registro de
fechamento local S41 abaixo permanece histórico. Nenhuma modificação preexistente
precisou ser incorporada ou descartada.

Leitura de AGENTS/README/ARCHITECTURE/CHANGELOG, requisitos, agentes, pipeline,
estratégia LLM, modelo de dados, avaliação, roadmap, ADRs, rastreabilidade e questões
abertas, seguida da inspeção S11/S12/S31/S35/S37-P/S37-GCP.1 e dos verificadores
históricos. Achados que orientaram a implementação:

1. ClassificationService já injeta Classifier e valida raw/prepared/resultado.
   S31 aceita classifier opcional; S35/S37-P instanciam baseline diretamente.
2. FunctionalAnalysisResult exige as políticas baseline históricas. Integração
   comparativa requer envelope próprio; não justifica relaxar aquele contrato.
3. PreparedReference inclui hash do snapshot inteiro, com created_at/runtime.
   Igualdade de texto/título não autoriza substituir entrada nem alterar referências.
4. Adapter v2 preserva allowlist dos três snapshots, prompt/parser, field/quote
   literal único e Classifier S12. Transporte injetável permite teste offline.
5. Probes sintéticos GCP não são admissões ARIE/1 + items S31; não possuem external_id
   nem fonte PubMed/ECDC. Foi adotada admissão experimental exclusivamente autoral,
   reutilizando Raw/Prepared e RightsRecord S15, com allowlist verificável.
6. Plano, report e três attempts GCP v2 efetivamente reabertos são compatíveis com
   esses snapshots: referências, configuração, software, hashes e tempos conferidos.
   Sua reutilização é HISTORICAL_REPLAY, nunca uma nova inferência S39-P.
7. Comparação exige mesmo snapshot/tarefa/guia, versões/configurações explícitas,
   direitos por artefato, software e origem. Os consumidores/bundles históricos,
   os contratos científicos e o frontend permanecem protegidos.

ADR-043 foi registrado antes do código novo: fronteira comparativa independente,
admissão sintética explícita, registro fechado de métodos e política de falhas.
Não muda modelo inicial, stack, runtime GCP, guia, critérios ou gates científicos.

### Implementação e contratos

[Pacote](../extensions/s39_p/__init__.py): inputs.py admite fixtures e revalida
RightsRecord; storage.py reusa I/O exclusivo e checks de caminho; methods.py
registra métodos/configurações e transporte simulado; plan.py fixa referências e
software; history.py reabre recibos v2; workflow.py executa/valida/consulta; CLI
`python -m s39_p` disponibiliza admit-synthetic, plan, run e inspect.

Schema `experimental-classifier-comparison-v1`; admissão
`s39-synthetic-admission-v1`; registro `s39-method-registry-v1`.
Somente um ou dois métodos distintos: RULE_BASELINE/EXECUTE e LLM_EXPERIMENTAL
em SIMULATED, HISTORICAL_REPLAY, LIVE_BLOCKED ou NOT_EXECUTED. Últimos dois nunca
constroem transporte. SIMULATED usa adapter/parser reais com respostas artificiais
registradas como `s39-wire-fixtures-v1`; não afirma geração por gpt-oss-20b.

Plano é persistido antes de resultados e run exige seu hash esperado. Revalidação
antes de cada método e no fechamento; direitos também são conferidos na consulta.
Resultado S12 e evidência são validados com referência/política exatas. Erro
esperado de método preserva o outro resultado; revogação, corrupção, mudança de
software/plano ou erro inesperado impedem lote íntegro. Attempts já escritos são
preservados e invalid.json registra falha sanitizada, sem receipt COMPLETE.
COMPLETE não significa sucesso dos dois métodos nem validade científica.

Artefatos privados, diretórios 0700/arquivos 0600, criação exclusiva, rejeição de
traversal/symlinks e saídas dentro de entradas. Timestamps originais permanecem;
projeção lógica separada conserva snapshots, método/configuração/modo, software,
direitos, estados e hashes de resultados. Na consulta não há preparo/classificação.
Nenhum banco novo, dependência, endpoint, persistência de navegador ou mudança em
src/aries, config, demos, GCP, S37-P ou frontend. Nenhum resultado comparativo vira
bundle S35/S37 nem registro ClassificationRun S31.

### Demonstração privada e resultados observados

Artefatos sob `data/s39p-demonstration-v1/`, ignorados pelo Git. Código operacional
privado em `data/s39p-audit-v1/demonstrate.py`; comandos públicos reproduzíveis no
[contrato](experimental-classifier-comparison-v1.md#operação-reproduzível-offline).
Somente três casos autorais originais S37 e uma quarta fixture de céu azul. Datas
fixas dos snapshots são dados das fixtures; created_at das classificações baseline,
planos e recibos são os instantes reais da nova execução. Nenhuma entrada real.

| Caso sintético | Baseline executada agora | Adapter v2 SIMULATED | GCP v2 HISTORICAL_REPLAY |
| --- | --- | --- | --- |
| Estudo de resistência com negação | relevant | relevant | relevant |
| Aula genérica One Health | abstained | irrelevant | irrelevant |
| Sigla AMR e instrução citada | abstained | abstained | relevant |
| Céu azul, fixture adicional | irrelevant | BLOCKED_AUTHORIZATION | Não incluído no replay histórico |

As diferenças são descritivas: não indicam acerto, erro, robustez a injection ou
qualidade epidemiológica. Em particular, o terceiro resultado live é relevant;
a abstenção da simulação não foi atribuída retrospectivamente ao modelo real.

Cenários adicionais: disagree produz relevant/irrelevant no primeiro caso; invalid
rejeita três respostas sintéticas sem label; timeout registra três READ_TIMEOUT.
Nesses cenários a quarta fixture continua bloqueada pelo adapter antes do transporte,
e todas as classificações baseline válidas ficam preservadas. Erro inesperado no
primeiro método simulado invalida o lote inteiro, preservando a tentativa baseline
já escrita. baseline-only, LIVE_BLOCKED e NOT_EXECUTED também foram exercitados.

Quatro demonstrações adversariais independentes — direitos revogados, arquivo de
direitos ausente, texto alterado e fingerprint de software divergente — bloquearam
antes da classificação e sem criar diretório de resultados. Somente artefatos
sintéticos novos foram alterados nesses ensaios; históricos intactos.

O replay das mesmas quatro entradas e plano SIMULATED produziu hash lógico idêntico
`481e1b70ca8a11f6579c268dcfbc1f6b4d04c77c3cda79fd16c2a648e614cf81`, com recibos e
created_at novos. O bundle comparativo com GCP reaberto teve hash lógico
`189f6f12138a4e089f6a03c558f5f8a8cb881443d8aa21d828b33d77f89c71b4`.
Esses hashes identificam a execução privada concreta, incluindo seus direitos;
não são constantes esperadas para nova admissão com outros timestamps de direitos.

Oito bundles normais foram reabertos sob spies que proíbem prepare/classify e
execute; zero chamada analítica durante consulta. Transportes HTTP e socket.connect
foram bloqueados na demonstração. Na simulação tokens/modelo/runtime observados
permanecem null; duração é medição de código local, não inferência.

Replay GCP preserva consumo anterior por caso: tokens prompt/completion/total
1436/192/1628, 1440/181/1621 e 1450/187/1637; durações originais aproximadas
58,293 s / 17,300 s / 18,669 s. São observações da sessão de 2026-10-14,
não consumo desta tarefa. Identidade esperada do GGUF/runtime continua fixada no
plano; a nova consulta não observa o guest. Nenhuma VM iniciada, nova geração ou
recurso pago utilizado.

### Qualidade e preservação

Os 57 testes novos em [test_s39_p.py](../tests/test_s39_p.py) cobrem registro e
versões, plano/hash esperado, snapshots, direitos/revogação, falhas esperadas e
inesperadas, integridade, proveniência/tempos, replay, privacidade e consultas sem
análise. Fixtures de recibo GCP nos testes são simulações explicitamente rotuladas.
Nenhum teste depende dos arquivos privados da demonstração ou de credenciais.

A primeira suíte completa, dentro do sandbox sem sockets, teve 54 falhas ambientais
PermissionError nos testes históricos HTTP S36/S38, 1.631 testes e 82 subtestes PASS
(167,39 s). Não foram relaxados testes/validadores/política de rede. A execução
com permissão para sockets locais mantém o bloqueio de rede externa da suíte.
Checagens de tipos durante implementação apontaram anotações de duração/tupla;
foram corrigidas, sem ignorar erros ou alterar configuração histórica.

| Verificação final | Resultado |
| --- | --- |
| `.venv/bin/python -m pytest -q tests/test_s39_p.py` | 57 PASS, 10,94 s |
| `.venv/bin/python -m pytest -q` (sockets locais permitidos) | 1.685 PASS + 82 subtestes, 167,41 s |
| `.venv/bin/ruff check` | PASS |
| `.venv/bin/ruff format --check` | PASS, 310 arquivos |
| `.venv/bin/mypy` | PASS, 141 fontes |
| `MYPYPATH=src:extensions:experimental .venv/bin/mypy extensions/s39_p` | PASS, oito fontes |
| `.venv/bin/python -m compileall -q src tests scripts demo experimental extensions` | PASS |
| `.venv/bin/python scripts/check_links.py` | PASS, 1.144 links/âncoras; zero problemas |
| `git diff --check` e check dos arquivos novos sem staging | PASS |

Auditoria final: 14 documentos modificados e dez arquivos novos (oito módulos,
um contrato documental e um arquivo de testes). Nenhum segredo reconhecido na
inspeção do diff/arquivos novos; dados privados continuam ignorados e índice vazio.
HEAD permanece `11bf283aebfa1d9784063fd497ca990a9d2e8e95` em main. O frontend,
dependências/configuração, testes e código históricos não foram alterados.

Inventário antes/depois: **3.598 arquivos protegidos e dez symlinks** idênticos.
Inclui componentes históricos, testes/scripts/workflow, frontend e arquivos privados
já fingerprintados, sem caches/pesos. Verificador predecessor executado somente
leitura, interceptando apenas a gravação final para diretório privado novo:
26 bancos históricos + dois sintéticos íntegros (integrity_check e foreign keys),
âncoras S32/S33 de 3.130/3.084 arquivos e dez links, 204 arquivos GCP preservados,
três resultados v2 reabertos. Três bundles S35 e replay S37, com 16 spans,
continuam válidos. Hashes preservados:

- S35: `61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`.
- S37: `1546d06520255cdc8f4a871c056fbbc866d2446ac95e1d800d5703a7782f9144`.

### Limites e continuidade

Nova admissão real, piloto live, orçamento/ambiente e ampliação de allowlist exigem
outro incremento autorizado. Comparação científica depende de corpus permitido,
referência humana/protocolo e decisões pertinentes do orientador. Extração e
sumarização LLM exigem contratos prospectivos próprios. Nenhuma dessas frentes
foi iniciada. Hashes locais não equivalem a autenticação institucional ou assinatura.

S19 ECDC_CAPACITY_UNRESOLVED; S24 PENDING; Ready for Human Annotation=NO;
Label Guide NOT FROZEN; S28 NO_ELIGIBLE_WINNER; S29 modelo inicial decidido;
S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente; OQ-009 aberta; P4 parcial;
P5 científico NOT STARTED. Nenhum commit, push, merge, tag ou CI remoto nesta tarefa.


## Experiência analítica e refinamento — S41-UI

2026-10-16. **IMPLEMENTED / VERIFIED LOCALLY**, evolução de apresentação sob
ADR-042. Branch `main`, HEAD preservado
`dc835d5edb6fbcf489522f6ae5885e1889c24037`; índice/working tree inicialmente limpos.
Precondições confirmadas por consultas remotas somente leitura: S39
`3050e6e73df523dc455f2e43cecfb1eb8ec9d701`, [Quality 38903475936](https://github.com/FernandoGT3/ARIES/actions/runs/38903475936)
completed/success; S40 no HEAD acima, [Quality 38912056465](https://github.com/FernandoGT3/ARIES/actions/runs/38912056465)
completed/success. São runs predecessores, não CI do S41. Nenhum commit, push, tag,
merge, novo CI remoto, aquisição, geração ou processamento científico nesta sessão.
Os registros locais S39/S40 abaixo continuam históricos, sem reescrita retroativa.

### Diagnóstico UX/UI e prioridades

Auditoria do código, contratos S38, estilos, testes e capturas anteriores, seguida
por captura do estado corrente no Chrome antes das alterações. Stack, tokens e
organização existentes preservados.

| Prioridade | Oportunidade observada | Correção / limite |
| --- | --- | --- |
| Alta | Contagem ausente tinha trilho visual equivalente a zero; dashboard só mostrava SUCCEEDED | Distribuições com ausência explícita sem barra; tabela com SUCCEEDED/FAILED/SKIPPED por etapa |
| Alta | Etapas eram indicadores sem navegação; inspetor distante na página longa/mobile | Links para etapas com abertura/foco do details; atalhos resumo/evento → evidência; foco e retorno no inspetor |
| Alta | Contraste herdado do nav e overflow em texto ampliado encontrados durante a revisão | CSS da navegação limitado ao menu principal; cards quebram conteúdo, layout a 320 px e topbar com altura flexível |
| Média | Filtros combinados pouco visíveis; página sem intervalo de itens | Resumo textual de filtros ativos, limpeza explícita e intervalo de cada página |
| Média | Posição da fila implícita após filtragem | Posição original visível, calculada antes do filtro; sem reordenação |
| Média | Agregados de fonte/score/eventos/falhas pouco acessíveis | Gráficos CSS com alternativa textual e base explícita; contagens documentais separadas de estados de engenharia |
| Baixa | Mudança de tema, animações e catálogo visual sem consumidor | Não implementados; identidade ARIES preservada |

### Implementação, dados e fronteiras

[CountDistribution](../frontend/src/components/CountDistribution.tsx) é uma
figura com legenda/base, lista de rótulos e contagens; barras CSS decorativas
ocultas da árvore acessível. Contagem ausente = **Indisponível**, sem barra; zero
permanece zero. Distribuição vazia não vira uma coleção fictícia de zeros. Nenhuma
porcentagem é apresentada como confiança. Barras usam a base documental da mesma
origem; não há comparação S35 versus S37, tendência ou inferência científica.

Dashboard apresenta classificação, scores 0/1/2, fontes, eventos candidatos,
falhas e estados das cinco etapas. As contagens de estados e de score nulo são
projeções exatas dos itens validados, não análise semântica. Uma etapa concluída
pode conter abstenção. Chaves ausentes do summary não recebem zero por inferência.
Execuções reutiliza a figura e distingue bundle consultado de catálogo histórico;
UUID/modo/duração seguem disponíveis somente quando expostos. Duração de
consolidação continua separada da execução. Nenhum timestamp é reconstruído.

Detalhe mostra documento/versão antes dos resultados, cinco links contextuais
para seus metadados, resumo completo com atalho à primeira evidência e eventos
com qualificadores literais destacados e link ao trecho. Abertura de hash
`#stage-…` aguarda resposta validada, expande a etapa e move foco ao summary.
[Evidências](../frontend/src/features/EvidenceExplorer.tsx) mantêm três documentos
por lote e oito trechos por página, aquisição por clique e consultas seriais.
Filtros ativos e intervalo de paginação são explícitos; inspetor recebe foco com
retorno ao botão exato. O link do trecho abre o documento/versão e a etapa de
origem (menção/evento → extração). Nenhum offset, citação, contexto ou qualificador
é reconstruído. Busca continua limitada à página de trechos carregada.

Triagem mantém `alert_authorized=false`, posição anterior ao filtro e ordem
contratual; associação item/fila usa Map local em vez de buscas repetidas. Não
há mudança persistida, aprovação, rejeição ou despacho. Títulos do navegador
acompanham a rota. Conteúdo longo quebra sem truncamento irreversível.

ADR-042 continua suficiente. Nenhuma dependência, lockfile, endpoint, schema,
contrato Python, cache persistente ou infraestrutura alterado. Segurança S38,
proxy loopback/Host/Origin/Fetch Metadata, GET/HEAD, cache volátil, cancelamento,
dados revogados e bloqueio de respostas tardias continuam cobertos pelos testes
anteriores. Métodos/versões por documento e componentes de apresentação seguem
reutilizáveis para futuras comparações; não se adicionou painel comparativo vazio,
resultado LLM, métrica de avaliação ou acesso a recibos privados.

### Demonstração, acessibilidade e desempenho

Mesmo comando S39/S40, documentado em [frontend/README](../frontend/README.md):
S38 em 127.0.0.1:8766, Vite em 127.0.0.1:5173. Foram consultados somente os bundles
preexistentes S35 funcional (oito documentos) e S37 v2 (seis fixtures autorais).
Launcher privado bloqueou prepare/classify/extract/summarize/assess; nenhuma
etapa de análise foi chamada. Scripts, logs e capturas em `data/s41-ui-audit/`,
ignorados; nada privado foi incluído em testes ou assets versionáveis.

Chrome **155.0.8059.84**, headless local: dashboard, documentos, detalhe,
evidências, triagem e execuções nas larguras **1440/1024/768/390 px**: **24
combinações sem overflow global**. Capturas inspecionadas, filtros, recorte vazio,
evidência ausente, links/etapas e troca S35/S37 exercitados. Zero exceções JS e
zero recursos HTTP externos na navegação válida. Menu móvel: abertura, Escape e
restauração de foco; inspetor: foco e retorno ao acionador. Testes automatizados
exercitam Enter e reabertura da mesma etapa. Tabelas extensas rolam em região
local identificada, sem ampliar a página.

Revisão orientada pelo [guia WCAG 2.2](https://www.w3.org/WAI/WCAG22/quickref/):
landmarks, títulos, labels, foco visível, navegação por teclado, ordem, figuras com
alternativa textual, status e erros, conteúdo seguro e movimento reduzido.
Contrastes calculados para seis pares de tokens usados: ink/branco **12,32:1**,
muted/branco **5,54:1**, teal/branco **6,10:1**, warning/fundo **5,97:1**,
error/fundo **6,26:1**, barra/canvas **5,66:1**. Não é auditoria de todos os pixels.
Texto raiz ampliado de 16 para 32 px (**200%**) no dashboard em 1440/390/320 px:
sem overflow global após a correção. Isso é redimensionamento de texto em
emulação, não verificação integral de zoom nativo do browser. Media query
reduced-motion confirmada. Leitor de tela completo, zoom nativo em todos os fluxos,
contraste exaustivo e estudo com pesquisadores permanecem **não realizados**;
não se declara conformidade WCAG integral nem validação de usabilidade humana.

Desempenho observado em Node 22.17.0 / npm 10.9.2, build Vite local: baseline S40
JS **482,46 kB / 146,90 kB gzip**, CSS **21,68 / 5,30 kB**; S41 JS **487,48 /
148,27 kB gzip**, CSS **24,52 / 5,80 kB**. Uma execução de build S41 reportou
832 ms (somente Vite, não tsc; medição única, não benchmark). Sem biblioteca de
gráficos. Dashboard/Execuções não fazem novas consultas de detalhe para montar
figuras; testes confirmam que filtrar/limpar triagem não faz outra consulta.
Map evita varreduras repetidas na fila; nenhum ganho de latência é alegado.
Carregamento de rotas continua direto: não houve evidência que justificasse nova
complexidade de lazy loading nesta amostra pequena. Escala/latência de produção
e renderizações com corpus grande não foram medidas.

Teste separado com bundle prospectivo v1 já incompatível: HTTP **409**, vista
bloqueada sem fallback; S35 válido **200**. Host/Origin externos, Fetch Metadata
cross-site, POST e rota fora da allowlist: **403**. Nenhum artefato foi reparado.
Servidores locais encerrados após demonstração; portas 5173/8766 recusaram
conexão (connect_ex=111). Não se iniciou VM GCP.

### Checks e preservação

| Verificação | Resultado |
| --- | --- |
| `npm run test` | 93 testes / seis arquivos PASS |
| `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` | PASS |
| `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q` | 1.628 testes + 82 subtestes PASS, 161,30 s, sockets loopback autorizados |
| `.venv/bin/ruff check`, `.venv/bin/ruff format --check` | PASS, 301 arquivos formatados |
| `.venv/bin/mypy` | PASS, 141 fontes |
| `.venv/bin/python -m compileall -q src tests scripts demo experimental extensions` | PASS |
| `.venv/bin/python scripts/check_links.py`, `git diff --check` | PASS; 1.112 links/âncoras, zero problemas |

[Novos testes](../frontend/tests/analytics.test.tsx) cobrem ausência/zero, origem
vazia, strings não confiáveis, abstenção/falha, posição da fila após filtro,
filtros combinados sem fetch extra, foco/restauração, hash/etapas e paginação.
Unicode, versões, revogação/cache, cancelamento e falha de contrato continuam
cobertos pelas suítes anteriores. Typecheck inicialmente identificou índices
possivelmente ausentes no teste novo; corrigidos sem relaxar TypeScript strict.
Roteiro visual teve um erro de montagem e um seletor de link incompleto; corrigidos
no script privado. A inspeção visual detectou contraste herdado e overflow a
320 px/200%; as correções foram verificadas novamente, sem mascarar falhas.

Inventário inicial **3.556 arquivos e dez symlinks** (src, config, demos,
extensions, experimental, infraestrutura, testes/scripts/workflow e dados privados
preexistentes, sem caches ou pesos GGUF) preservado. Verificador predecessor
executado em leitura, interceptando somente a gravação final para novo diretório:
**26 bancos históricos + dois sintéticos** íntegros (integrity_check/FK), âncoras
S32/S33 (3.130/3.084 arquivos, dez links cada), **204 arquivos GCP** e **três
resultados v2** reabertos. Três bundles S35, replay lógico S37 e 16 spans íntegros.

- S35: `61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`.
- S37: `1546d06520255cdc8f4a871c056fbbc866d2446ac95e1d800d5703a7782f9144`.

### Pendências e continuidade

Próximo passo: revisão local e tarefa própria de publicação. Refinamento futuro
pode avaliar usabilidade com pesquisadores e zoom/leitores de tela reais. Catálogo
de execuções, paginação de evidências no servidor ou dados comparativos exigem
contrato consultivo versionado futuro: proposta `presentation-execution-catalog-v1`
(**PROPOSED**, não decidido/implementado), com identidades de origem, método/versão,
tipos de duração e ausências explícitas, paginação limitada e direitos revalidados.
Sem ler recibos pelo browser. Resultados baseline–LLM e métricas dependem de
execução/protocolo científico autorizado e dados formalmente expostos; apresentação
reutilizável não substitui aprovação do orientador/governança. Deploy e acesso
institucional continuam fora do escopo.

S19 UNRESOLVED; S24 PENDING/Ready=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente; OQ-009 aberta;
P4 parcial; P5 científico NOT STARTED. Nenhuma alteração desses gates.


## Investigação consultiva — S40-UI

2026-10-16. **IMPLEMENTED / VERIFIED LOCALLY**, evolução de apresentação sob
ADR-042. Branch `main`, HEAD inicial/final
`3050e6e73df523dc455f2e43cecfb1eb8ec9d701`, working tree/índice inicialmente limpos.
S39 publicado confirmado por consulta remota somente leitura: [Quality 38903475936](https://github.com/FernandoGT3/ARIES/actions/runs/38903475936),
SHA exato acima, completed/success; jobs frontend 116981167492 e quality
116981167839 success. Esse run pertence ao S39, não valida o S40. Nenhum novo CI
remoto foi disparado e nenhum commit/push/tag/merge foi executado nesta tarefa.

### Escopo implementado e arquitetura

Mesmo React/TypeScript/Vite → proxy loopback → API S38 → consultas S35/S37-P.
Reaproveitados shell, design tokens, Query/Router, cliente HTTP, estados de erro,
dashboard, listagem e detalhe. Nenhuma dependência, endpoint, alteração Python,
novo índice ou schema persistido. Novos componentes/serviço em `frontend/`:

- `EvidenceExplorer` / `exploration`: filtros combinados de documento/versão,
  fonte, classificação, prioridade e revisão. Até três documentos por lote,
  referências carregadas por ação explícita; etapa/categoria abrangem esse lote.
  Até oito trechos por página, nova ação explícita e consultas seriais. Busca
  literal se limita à página carregada; não é busca global no corpus.
- `EvidenceView`: literal, campo, offsets Unicode semiabertos, identidade,
  versão, qualificadores e navegação ao documento. Endpoint S38 revalida cada
  trecho. Comprimento por codepoints e contexto recebido conferidos; sem novo
  span, matching fuzzy ou slicing UTF-16. S35 pode fornecer contexto, S37 não
  o expõe; a UI declara a ausência. Referência do resultado acompanha o inspetor.
- `Triage`: ordem da fila preservada, filtros, motivo, score ordinal, estado da
  classificação/extração/resumo, revisão futura, alert_authorized=false e links.
  Resumo do overview identificado como trecho limitado a 180 caracteres; completo
  no detalhe. Não há aprovação/rejeição, anotação, despacho ou notificação.
- `StageDetails` amplia o detalhe existente com cinco estados, erros sanitizados,
  métodos, versões, referências e timestamps disponíveis. Abstenção e ausências
  válidas permanecem diferentes de FAILED/SKIPPED, prioridade null e score zero.
- `Runs`: agregados, hash lógico e contrato; S35 oferece modo/UUID/duração. S37
  não oferece esses três campos no overview. Software, início/fim, tempos por
  etapa e prova de replay permanecem indisponíveis; não acessar recibos privados.
  Duração de consolidação é identificada separadamente de duração de execução.

Schemas Zod projetam os campos novos e verificam vínculos da fila e das evidências;
não substituem validadores de origem. Query inclui kind/identidade/seletores,
sem retries ou persistência. Mudança de página/filtro/origem ou saída cancela o
lote. Falha de consulta cancela também consultas concorrentes da mesma origem,
evitando restauração tardia de dados bloqueados. Atualização oculta dados durante
revalidação. Revogação só é conhecida na próxima consulta, sem apagamento retroativo
de capturas externas. Guard Host/Origin, GET/HEAD e allowlist continuam intactos.

### Demonstração consultiva e evidências privadas

Mesmos comandos operacionais S39 abaixo e em [frontend/README](../frontend/README.md),
com bundles já existentes `data/s35p-functional-v1` e `data/s37p-run-v2`.
Launcher privado instala spies que falham se prepare/classify/extract/summarize/
assess forem invocados. Nenhuma análise ou regeneração foi executada na navegação.

Chrome headless local demonstrou dashboard, documentos/detalhe, evidências,
fila e execuções; links evidência→documento, filtros, ausência de evidência e
recorte vazio, alternância entre seis fixtures S37 e oito documentos S35.
As quatro telas de investigação foram verificadas a 1440/1024/768/390 px:
**16 combinações sem overflow global**, menu móvel e foco/teclado também testados.
Capturas inspecionadas; zero exceções JavaScript ou recursos HTTP remotos na
navegação válida. Não se declara auditoria integral WCAG nem estudo de usabilidade.

Reabertura HTTP/Zod: **2 overviews, 14 documentos, 49 evidências**, incluindo
identidade/versão/span e contexto quando exposto. Fila observada: 2 candidatos S37,
1 S35, alert_authorized=false. Dados continuam sendo resultados experimentais;
distribuições não são métricas de desempenho científico.

O bundle anterior `s37p-run-v1` foi configurado separadamente para demonstrar
bloqueio real por incompatibilidade já existente, sem reparar ou reserializar
seus artefatos: HTTP 409 na rota Evidências, sem dados apresentados. Host/Origin
externos, Fetch Metadata cross-site, POST e caminho fora da allowlist receberam
403; histórico válido continuou 200. Capturas e scripts de auditoria permanecem em
`data/s40-ui-audit/`, ignorado e restrito; nenhum conteúdo privado em fixtures,
código ou build. Uma primeira chamada CDP que agrupava todas as projeções excedeu
o timeout do script; a conferência final fez chamadas individuais e passou.
Não era falha do endpoint nem motivo para alterar os dados.

### Checks locais e preservação

| Comando/check | Resultado |
| --- | --- |
| `npm ci --ignore-scripts` em frontend | PASS, 241 pacotes pelo lockfile; zero vulnerabilidades reportadas pelo npm |
| `npm run test` | 81 testes, cinco arquivos, PASS |
| `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` | PASS |
| `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q` | 1.628 testes + 82 subtestes PASS, 155,63 s; inclui regressão S36/S38 |
| `.venv/bin/ruff check`, `.venv/bin/ruff format --check` | PASS, 301 arquivos no format |
| `.venv/bin/mypy` | PASS, 141 fontes |
| `.venv/bin/python -m compileall -q src tests scripts demo experimental extensions` | PASS |
| `.venv/bin/python scripts/check_links.py`, `git diff --check` | PASS; 1.097 links/âncoras locais, zero problemas |

Testes novos cobrem limites/serialização/cancelamento de lote, resposta tardia após
bloqueio, Unicode não BMP/combinantes/contexto, divergência de versão/span/fila,
filtros combinados, navegação, ausência/abstenção/falha, score nulo/zero, ordem e
motivos, cache/origem, XSS e teclado. Quatro asserções iniciais de UI encontraram
múltiplos elementos legitimamente iguais; seletores foram tornados específicos,
sem alterar comportamento nem relaxar os gates. Workflow Quality Python/frontend
e manifesto/lockfile permanecem intactos.

Inventário anterior: **3.439 arquivos e dez symlinks**, incluindo src, config,
demos, extensions, experimental, receita GCP e dados/recibos preexistentes; exclui
caches e pesos GGUF. Comparação final confirmou igualdade de todos esses fingerprints.
Verificador predecessor executado em leitura com escrita final interceptada:
26 bancos históricos + dois sintéticos íntegros (integrity_check/FK); âncoras
S32/S33, 204 arquivos GCP e três resultados v2 anteriores reabertos sem inferência.
Três S35 reabertos, replay S37 e seus 16 spans preservados. Hashes lógicos:

- S35: `61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`.
- S37: `1546d06520255cdc8f4a871c056fbbc866d2446ac95e1d800d5703a7782f9144`.

### Limites e continuidade

Não há busca global indexada, endpoint paginado de evidências ou catálogo de
execuções; overview S38 ainda revalida todos os documentos. Escala maior exigirá
projeção consultiva versionada em tarefa própria. Usabilidade com pesquisadores,
auditoria acessível completa e distribuição/autenticação continuam pendentes.
S41-UI recomendado: validar usabilidade e definir esse próximo escopo, sem promoção
de gates. Histórico S39 abaixo permanece registro de sua própria sessão.

S19 UNRESOLVED; S24 PENDING/Ready=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente; OQ-009 aberta;
P4 parcial; P5 científico NOT STARTED. Sem aquisição, GCP, modelos, processamento
dos 60, anotação, avaliação científica ou alertas. Alterações locais para revisão.

Fechamento após retomada da interrupção: gates frontend repetidos e aprovados,
inventário e verificador histórico reabertos com sucesso. Os servidores da sessão
foram encerrados por Ctrl+C; conexão às portas 5173/8766 recusada (connect_ex=111).
Working tree: 17 arquivos existentes modificados e oito novos, todos frontend ou
documentação; índice vazio, HEAD inalterado. Sem mudança de lockfile, dependências,
workflow Quality, infraestrutura, contratos ou dados privados versionados.

## Fundação do frontend — S39-UI

**IMPLEMENTED / VERIFIED LOCALLY.** Alteração restrita à
apresentação, autorizada pelo pedido S39-UI de 2026-10-15. Nenhum commit, push,
merge, tag ou CI remoto nesta sessão. S38 anterior publicado permanece baseline.

### Auditoria e decisão

Branch `main`, HEAD e referência local `origin/main` iguais a
`370314ea3eab5535a6cc8340b9d9743c55f16e28`; índice/working tree inicialmente limpos.
Publicação S38 registrada anteriormente com Quality 38823677231 success; não se
atribui essa execução ao S39 nem se executou CI novo. Auditoria leu instruções,
arquitetura, requisitos, roadmap, decisões, rastreabilidade, contratos S35/S37,
apresentações S36/S38, endpoints, testes e configuração de qualidade existentes.
As três consultas S38 são reutilizáveis; DOM global e adaptação de assets da demo
motivam frontend independente. [ADR-042](15-decisions.md#adr-042--fundação-frontend-independente-e-consulta-s38)
registra stack, alternativas, validação, operação e limites.

`frontend/` separa app/providers/layout, componentes, features, serviços/contratos,
tokens e proxy local. React/TypeScript strict, Vite/Tailwind, Router/Query,
Lucide, Radix Dialog e Zod; ESLint/Vitest/Prettier e versões fixadas no lockfile.
Runtime Python e requirements continuam inalterados. ESLint 9 consultado foi
substituído por 10 suportado antes do fechamento; TypeScript 5.9 e jsdom 26 foram
fixados pela compatibilidade das ferramentas com Node 22.17.0 / npm 10.9.2.

### Escopo efetivo e operação

Dashboard com agregados e etapas, documentos com busca/fonte/classificação,
detalhe com cinco estados, resumo, menções, candidatos, qualificadores, prioridade,
proveniência e evidências literais. Sete rotas de navegação; Evidências transversal,
Triagem, Execuções e Experimentos indicam função futura, sem métricas fictícias.
Configurações é informativa. Design claro teal/neutro, tokens, menu móvel acessível,
foco/teclado, reduz movimento e estados distintos de loading/erro/vazio/filtro.

Início exato usado para consulta normal, na raiz (bundles privados preexistentes):

```sh
PYTHONPATH=src:extensions:. .venv/bin/python -m demo.s38.server \
  --historical-bundle data/s35p-functional-v1 \
  --prospective-bundle data/s37p-run-v2 --host 127.0.0.1 --port 8766
```

```sh
cd frontend
npm ci --ignore-scripts
npm run dev
```

URL `http://127.0.0.1:5173/`. Na auditoria, launcher privado equivalente instalou
spies que proíbem prepare/classify/extract/summarize/assess antes de servir S38;
nenhuma análise foi chamada. Para reproduzir em outro checkout, usar caminhos
locais autorizados conforme [frontend/README](../frontend/README.md), nunca gerar
resultados só para a UI. Comandos não iniciam GCP/modelo/rede externa.

O guard Vite valida Host/Origin/Fetch Metadata antes do proxy e restringe GET/HEAD
a overview/document/evidence. Reescreve Host/Origin apenas após esse controle;
S38 mantém sua validação. Base cliente /api, destino HTTP loopback explícito,
sem cookies, redirects, retries ou persistência de dados no browser. Logs de erro
do proxy sanitizados para não imprimir URLs/IDs. Cache somente memória, cancelado
e limpo ao trocar origem; transição bloqueia consulta do ID anterior na nova fonte.
Erro de consulta remove dados do cache da mesma origem; erro na revalidação de
evidência oculta o detalhe inteiro. Revogação externa é
conhecida na próxima consulta, não por monitoramento contínuo.

### Evidência integrada e visual

Chrome local: dashboard/documentos/detalhe/evidência, troca explícita de origem e
menu móvel. Respostas efetivas validadas contra projeções TypeScript/Zod:

| Origem | Documentos | Menções | Trechos de resumo | Candidatos à revisão |
| --- | --- | --- | --- | --- |
| S37-P prospectivo, fixtures autorais já materializadas | 6 | 7 | 4 | 2 |
| S35 histórico, bundle funcional já existente | 8 | 3 | 22 | 1 |

S37 labels 2 relevant / 1 irrelevant / 3 abstained; scores 4/2/0. S35 mantém
1 relevant / 7 irrelevant, scores 7/1/0. Nenhum alerta autorizado em ambas as
origens. Contagens descrevem artefatos; não são métricas de qualidade científica.
Nenhum documento foi incorporado ao código, fixtures de teste ou assets.

Capturas inspecionadas e recibos privados em diretório ignorado: 1440, 1024, 768
e 390 px, incluindo listagem, detalhe, evidência, menu e erro. Sem overflow global
ou exceções JavaScript na navegação válida; tabela tem rolagem própria no mobile.
Foco/Escape/restauração do menu exercitados nos testes. Não se declara conformidade
integral WCAG nem validação humana de usabilidade.

O bundle prospectivo anterior `s37p-run-v1`, preservado antes da correção histórica
de replay S37, continua bloqueado por software incompatível. Foi configurado
temporariamente como origem: HTTP 409 real, mensagem genérica de direitos/
integridade/software e nenhum dado anterior exibido. Não houve alteração de
hash/recibo ou fallback para a versão v2. Host estranho, Origin externo,
Fetch Metadata cross-site, POST e caminho API não permitido receberam 403.
A checagem inicial de Host usando fetch descartou esse header; o teste foi
corrigido para cliente HTTP que envia o header explicitamente, sem mudar o guard.

### Qualidade e preservação

- Frontend: testes de contratos, nulos, versões/identidades, HTTP sanitizado,
  cancelamento/timeout, resposta tardia, cache/origem, filtros, XSS, URL, menu e
  bloqueio integral do detalhe após erro de evidência. Fixtures autorais offline.
- `npm ci --ignore-scripts` PASS a partir do lockfile final; auditoria npm dessa
  instalação reportou zero vulnerabilidades conhecidas. `npm run test`: **57
  testes PASS**, quatro arquivos; `npm run typecheck`, `npm run lint`,
  `npm run format:check`, `npm run build`: PASS. Build local sem assets privados.
- Projeções reais: **dois overviews, 14 detalhes e 49 evidências** reabertos e
  aceitos pelos schemas frontend, sem conteúdo privado nos testes versionáveis.
- Typecheck, ESLint, Prettier e build Vite locais. O fechamento de publicação
  acrescenta ao Quality um job frontend independente em Ubuntu/Node 22.17.0:
  checkout sem credenciais persistidas, cache npm pelo lockfile, `npm ci
  --ignore-scripts`, test, typecheck, lint, format:check e build. O job Python e
  seus gatilhos push/pull_request permanecem intactos. A execução remota não é
  declarada antes do run correspondente ao commit publicado.
- Primeira suíte Python restrita: 1.574 passaram e 54 PermissionError ao abrir
  sockets loopback. Repetição autorizada com sockets, sem relaxar conftest/rede
  externa: **1.628 passaram em 157,45 s**. Não se alteraram testes históricos.
- Ruff check PASS; Ruff format --check PASS (301 arquivos); mypy PASS (141 fontes);
  compileall de src/tests/scripts/demo/experimental/extensions PASS.
- `scripts/check_links.py`: **1.084 links/âncoras, zero problemas**;
  `git diff --check`: PASS. Os sete links que apontavam à seção ainda em elaboração
  passaram após a inclusão deste registro; nenhum check foi dispensado.
- Auditoria de publicação em 2026-10-16, já com o job frontend no workflow:
  `npm ci --ignore-scripts` PASS (241 pacotes, zero vulnerabilidades reportadas),
  57 testes frontend PASS, typecheck/lint/format/build PASS; suíte Python completa
  **1.628 passed em 161,49 s**; Ruff, mypy, compileall, links e diff check PASS.
  O YAML foi parseado e sua estrutura conferida localmente; `actionlint` não estava
  disponível e não é alegado. O run remoto permanece pendente até o push.
- Inventário prévio: **3.411 arquivos e dez symlinks**, nenhum alterado; inclui
  src, extensions, demos, experimentos, receita GCP, config e dados privados
  preexistentes, excluindo caches e pesos GGUF pesados. Pesos não acessados.
- Verificador predecessor executado com gravação final interceptada, sem alterar
  recibo: 26 bancos históricos + dois sintéticos integrity_check=ok e FK vazias;
  três S35 reabertos; replay S37 idêntico, 16 spans reabertos; âncoras S32/S33,
  204 arquivos GCP e três resultados v2 anteriores preservados. Nenhuma inferência.
- S35 hash lógico preservado:
  `61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`.
  S37 hash lógico preservado:
  `1546d06520255cdc8f4a871c056fbbc866d2446ac95e1d800d5703a7782f9144`.

Recibos/capturas/JSON de validação permanecem em `data/`, ignorados. node_modules,
dist, caches, .env, corpus, bancos e modelos não entram no diff. Sem modificação
de src/aries, extensions/s37_p, demo/s36, demo/s38, experimental/s37_gcp/v2,
aries-gcp-endpoint, config, requirements ou contratos científicos.

### Continuidade e fronteira científica

S40-UI: ampliar investigação documental, evidência transversal, fila consultiva,
execuções e acessibilidade. S41-UI: usabilidade autorizada e decisão de distribuição
integrada/acesso; sem compromisso de deploy nesta entrega. Build estático pronto,
servidor de produção/autenticação não implementados. Vite é ferramenta local.
Não há débito bloqueador conhecido da consulta atual; auditoria acessível completa,
distribuição e autenticação são pendências explícitas. A integração do CI frontend
está implementada; sua verificação remota depende do commit de publicação.

Working tree final: dez documentos existentes modificados e 29 arquivos novos em
`frontend/`; índice vazio, branch/HEAD inalterados. Diretórios privados e build
ignorados. Entrega pronta para revisão local, antes de qualquer versionamento.
Servidores de validação encerrados; conexão posterior às portas 5173 e 8766
recusada (connect_ex=111). A última navegação após os ajustes de cache/origem
confirmou os mesmos agregados, sem exceções JavaScript ou erros HTTP de consulta.

S19 UNRESOLVED; S24 PENDING/Ready for Human Annotation=NO; guia NOT FROZEN;
S28 NO_ELIGIBLE_WINNER; S29 modelo inicial decidido; S30 READY_FOR_MACHINE_PASSES=NO;
A07 pendente; OQ-009 aberta; P4 parcial; P5 científico NOT STARTED. Nenhuma
aquisição, análise de corpus, anotação, LLM, VM, avaliação, RAG ou notificação.

## Integração consultiva local — S38-P

**IMPLEMENTED / VERIFIED LOCALLY.**

### Auditoria e implementação

Main, HEAD e referência local origin/main iguais a
`87e202c1b475b4eb95c5ba657d122071d137e7f5`; working tree/índice inicialmente limpos.
Publicação S37-P confirmada por leitura remota do Quality **38808604148**,
completed/success, push/main, SHA exato acima. Nenhum workflow disparado.
Governança, arquitetura, ADR-041 e contratos/consumidores S35/S36/S37 inspecionados.
Inventário criado antes da implementação: 3393 arquivos e dez symlinks protegidos.

[Camada S38](functional-demo-integration-v1.md): adaptadores explícitos sobre
inspect/show, representação versionada, identidade/versão, filtros, cinco etapas,
evidências e fila. HTML/CSS/componentes de detalhes e HTTP S36 reutilizados sem
editar seus arquivos. Nenhuma alteração em src/aries, extensions/s37_p, demo/s36,
experimental, config ou GCP; sem dependências novas ou ADR material.

### Demonstração sintética offline

Servidor explícito em 127.0.0.1:8766; Chrome instalado/headless, perfil temporário,
resolução externa bloqueada. Bundle S35 sintético existente de teste e S37
`s37p-run-v2` já materializado. Não houve prepare/classify/extract/summarize/assess
na demonstração ou reabertura histórica; testes constroem fixtures temporárias.

| Indicador | Sintético S35 | Sintético S37-P |
| --- | --- | --- |
| Documentos | 3 | 6 |
| relevant / irrelevant / abstained | 1 / 2 / chave ausente | 2 / 1 / 3 |
| Menções / eventos candidatos | 4 / 0 | 7 / 2 |
| Resumos / evidências de resumo | 3 / 3 | 3 / 4 |
| Scores 0/1/2 | 2/1/0 | 4/2/0 |
| Candidatos à revisão | 1 | 2 |
| Erros operacionais | 0 | 0 |
| alert_authorized | false | false |

Chrome verificou alternância S35→S37→S35, filtros relevant/irrelevant/abstained,
filtros de score/revisão/estado/identidade/fonte, abertura dos seis documentos,
cinco etapas, ausência de extração,
NO_SUITABLE_SENTENCE, TEXT_UNAVAILABLE e UNSUPPORTED_LANGUAGE. Evidência literal
`Antibiotic resistance` recuperada por show, com offsets/referências. Fila sem
alerta. Desktop 1440×1050 e móvel 390×844, capturas privadas inspecionadas;
sem overflow global móvel ou exceção JavaScript. Strings img/onerror/script
renderizadas como texto sem elementos executáveis. Nenhum conteúdo real no frontend.
Servidor encerrado por Ctrl+C, processo com saída 0; conexão posterior a
127.0.0.1:8766 recusada (errno 111), sem listener remanescente.

### Preservação

**3393 arquivos e dez symlinks inalterados** no inventário S38. Verificador
histórico S37 executado por runpy com apenas a escrita do relatório final capturada
em memória; script/recibos anteriores intactos. Confirmados 3217 arquivos do
inventário predecessor, âncoras S32 (3130 arquivos)/S33 (3084), dez symlinks em
cada âncora, 141 fontes src e integridade de 26 bancos históricos + dois sintéticos.
Conjuntos se sobrepõem; não somar como total distinto.

Três bundles reais S35 reabertos somente para regressão; hash lógico preservado
`61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`.
S37 bundle/replay reabertos, 16 spans literais, mesmo hash lógico
`1546d06520255cdc8f4a871c056fbbc866d2446ac95e1d800d5703a7782f9144`.
204 arquivos predecessores GCP preservados e três resultados v2 reabertos;
nenhuma VM, inferência, aquisição ou regeneração de recibos.

### Checks locais

Primeira suíte completa: **1627 passed, 82 subtests passed**, 154,85 s, incluindo
29 testes S38. Acrescentado depois teste Unicode explícito; expectativa manual
inicial de end=28 corrigida para end=29, intervalo `[8,29)` em pontos de código,
sem mudança de produção. Suíte final aprovada:

| Check | Resultado final |
| --- | --- |
| pytest direcionado S38 | **30 passed**, 9,06 s |
| pytest completo, incluindo regressão S35/S36/S37 | **1628 passed, 82 subtests passed**, 158,23 s |
| Ruff check / format --check | PASS / 299 arquivos |
| mypy canônico / com demo S38 | PASS / 141 e 144 fontes |
| compileall src/tests/scripts/demo S38 | PASS |
| node --check | PASS |
| Links Markdown | PASS, 1058 links/âncoras |
| git diff --check | PASS |
| Chrome desktop/móvel e filtros | PASS, zero exceções JS, zero overflow global móvel |
| Inventário após demonstração final | PASS, 3393 arquivos e dez symlinks intactos |

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q tests/test_s38_p.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
MYPYPATH=src:extensions:. .venv/bin/mypy --explicit-package-bases src demo/s38
.venv/bin/python -m compileall -q src tests scripts demo/s38
node --check demo/s38/static/app.js
.venv/bin/python scripts/check_links.py
git diff --check
```

Suítes completas com basetemp dedicado, evitando limpar a fixture existente da
demonstração. Sockets locais autorizados; bloqueio externo da suíte preservado.
Mypy usa bases explícitas porque demo é namespace package, sem alterar históricos.
Recibos/logs/capturas privados em `data/s38p-audit-v1`, ignorado pelo Git.

Nenhum commit/push/tag/merge/CI remoto executado. Próximo passo: revisão e
versionamento em tarefa própria; validação de utilidade/usabilidade futura exige
escopo autorizado. Localhost não autentica usuários do SO nem substitui governança.
S19 UNRESOLVED; S24 PENDING/Ready=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente; OQ-009 aberta;
P4 parcial; P5 científico NOT STARTED.

<a id="desenvolvimento-local--foundation-e-p2-01"></a>

P1-01 COMPLETED. P2-01 **COMPLETED**: baseline de
engenharia e ingestão técnica PubMed verificados offline e com smoke real. Evidência live abaixo.
P2-02 **COMPLETED** em S10: RSS, integração offline comum e smoke ECDC/replay PASSED.
P3-01: preparação **COMPLETED** no escopo determinístico de S11; seção operacional abaixo.
Não implica validação científica AMR/One Health nem conclusão do pipeline.

## Ambiente e reprodução

Python 3.12.x, venv/pip; execução pelo checkout (`PYTHONPATH=src`). Runtime somente
biblioteca padrão, SQLite LOCAL/DEV. Ferramentas/transitivas com versões exatas em
[requirements-dev.txt](../requirements-dev.txt), configuração em [pyproject.toml](../pyproject.toml).
Não há Poetry/uv/Hatch, empacotamento instalável ou frameworks de IA.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
.venv/bin/pytest
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

Para um venv antigo criado sem pip: `.venv/bin/python -m ensurepip --upgrade`.
Ruff usa E4/E7/E9/F/I e 100 colunas. mypy verifica todo `src`, com assinaturas
obrigatórias, check_untyped_defs, warn_return_any e warn_unused_ignores; não usa
strict=true. Testes fora do mypy evitam refatoração das fixtures/unittest nesta
etapa. A fronteira de JSON aceita tipos dinâmicos e valida o contrato em runtime.
Decisão [ADR-017](15-decisions.md#adr-017--baseline-de-engenharia-de-p2-01a).

Pytest executa os 44 testes unittest originais e os novos testes. Fixture autouse
em `tests/conftest.py` bloqueia conexão de sockets e DNS: rede acidental falha.
Testes usam XML sintético, transporte e relógio falsos, bancos temporários; não
usam chave real nem sleeps demorados. Smoke live é comando separado, nunca teste
padrão. O bootstrap pip precisa de rede/cache; a suíte não precisa.

## CLI local preservada

```sh
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json --database data/aries.sqlite3
```

JSON UTF-8 até 1 MiB; v1 preservada, v2 documentada no [modelo](09-data-model.md#evolução-p2-01--contratos-v2).
Sem `--database` apenas valida. Com a opção, salva pelo repository. Pai do banco
precisa existir; não há banco padrão nem migração destrutiva. Entrada inválida não
cria banco. Schema SQLite 1 mantém compatibilidade com P1; timeout SQLite 5 s,
sem retries de persistência. `python -m aries --help` não faz requisição externa.

Sucesso: exit 0 e JSON stdout. Falha esperada: exit 1 e JSON stderr. Uso/configuração
inválida: exit 2/argparse. Código sanitizado, IDs, duração e contadores não expõem
corpo, título, contato, chave ou caminho do banco. Códigos locais: INPUT_UNREADABLE,
INPUT_TOO_LARGE, INVALID_JSON, INVALID_DOCUMENT, IDENTITY_CONFLICT, VERSION_CONFLICT,
INCOMPATIBLE_DATABASE, CORRUPT_STORAGE, STORAGE_BUSY (recuperável), PERSISTENCE_ERROR.

## Ingestão PubMed manual

Confira as [condições oficiais](04-data-sources.md#verificação-oficial-de-acesso-pubmed--s9).
A CLI consome `NCBI_EMAIL` (contato válido do desenvolvedor), `NCBI_TOOL` (padrão
aries-prototype), `NCBI_API_KEY` (opcional). Não carrega `.env` automaticamente.
`.env.example` contém apenas nomes/comentários; use o ambiente do processo.
Nenhum contato ou chave deve entrar no Git. Não use valores fictícios em chamadas reais.

Com NCBI_EMAIL já definido no ambiente:

```sh
# EXAMPLE / DEVELOPMENT QUERY — não é estratégia científica oficial do ARIES.
PYTHONPATH=src .venv/bin/python -m aries ingest pubmed \
  --query 'antimicrobial resistance[Title/Abstract]' \
  --database data/pubmed.sqlite3 --max-records 3 --batch-size 2
```

| Opção | Padrão / limites locais |
| --- | --- |
| --query | Obrigatória; 1–2000 caracteres; nenhum default científico. |
| --database | Obrigatória; pai existente. |
| --max-records | 100; 1–1000. Não colhe a base inteira. |
| --batch-size | 20; 1–100 IDs por EFetch. |
| --timeout | 20 s; >0 e ≤60; socket, não deadline global. |
| --max-attempts | 3; 1–3 por requisição. |
| --requests-per-second | 2; >0 e ≤3 sem chave / ≤10 com chave. |
| --backoff-seconds | 1; >0 e ≤10; exponencial por retry. |

Os limites são escolhas conservadoras do protótipo, exceto tetos oficiais de taxa.
Não execute clientes concorrentes sem coordenar o limite compartilhado de IP/chave.
Consulte horário recomendado pela NCBI para trabalhos grandes; não há agendador.

Uma busca ESearch captura até o limite de IDs, ordenados por pub_date; EFetch
percorre os lotes. Capturar a lista antes evita repetir a busca entre páginas.
A saída inclui total_hits, selected_ids, limited, query_translation e tipos de
warnings. É um recorte técnico; não mede cobertura/recall ou representatividade.

Eventos `http_attempt` e aviso NCBI vão a stderr, inclusive em sucesso. O resultado
final traz ExecutionRecord v2, configuração pública e recibos dos saves. Salve
stdout/stderr em arquivos locais ignorados se precisar auditar execuções; o banco
não armazena ExecutionRecord. Query pública e IDs podem aparecer nessa saída;
não forneça dados sensíveis na consulta. Email/chave nunca são registrados.

Falha para na primeira ocorrência e conserva saves anteriores. Count=0 válido gera
sucesso com zero; ESearch/EFetch incompleto ou XML inválido gera falha. Erros:
HTTP_nnn, HTTP_TIMEOUT, NETWORK_ERROR, TLS_ERROR, RESPONSE_TOO_LARGE, INVALID_XML,
UNSAFE_XML, SOURCE_ERROR, INVALID_RESPONSE, INVALID_SEARCH_RESPONSE,
PARTIAL_SEARCH_RESPONSE, INVALID_PMID, INVALID_RECORD, UNSUPPORTED_RECORD_TYPE,
PARTIAL_FETCH_RESPONSE, INVALID_DOCUMENT e códigos de persistência. Retry somente
na [política HTTP](04-data-sources.md#verificação-oficial-de-acesso-pubmed--s9).
Falha não significa ausência de eventos científicos.

## Uso do port e leitura

Não é necessário refazer rede para ler o que foi salvo:

```python
import json
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import DocumentRepository

with SQLiteDocumentRepository("data/pubmed.sqlite3") as adapter:
    repository: DocumentRepository = adapter
    document = repository.get_by_external_identity("pubmed", "PMID_RECEBIDO")
    if document is not None:
        metadata = json.loads(document.metadata_json or "{}")
        times = repository.collection_times(document.document_id, document.document_version)
        snapshot = repository.get(document.document_id, document.document_version)
        assert snapshot == document
```

Use o PMID retornado na execução. `get(id)` retorna a última versão inserida;
`get(id, version)` recupera snapshot histórico. Recibos das execuções preservam IDs
para essas leituras. Mesma evidência reutiliza versão; nova coleta acrescenta
observação; texto/metadata alterado cria snapshot com identidade preservada.
Banco pode ser inspecionado localmente com PRAGMA integrity_check/foreign_key_check.
Não há matching cross-source ou semântico. Conteúdo real não deve ser versionado.

## CI

[Workflow](../.github/workflows/ci.yml): push e pull_request, runner Ubuntu,
Python 3.12, instalação via pip, Ruff check/format, mypy, pytest, compileall, links e
diff check. Somente contents:read; sem secrets de usuário, PubMed ou etapa live.
A instalação do runner/ferramentas usa rede; nenhuma verificação de aplicação a usa.
Actions v7 fixadas por SHA, conferidas nos repositórios oficiais.
**CI_REMOTE_EXECUTION = VERIFIED** para o baseline P2-01, verificado em 2026-09-29:
workflow **Quality**, SHA `c9a0334c3293740c45650c18b2fe8ca403d4a910`,
[run 36572682082](https://github.com/FernandoGT3/ARIES/actions/runs/36572682082),
status completed / conclusion success; criado 2026-09-29T13:06:10Z e finalizado
2026-09-29T13:06:32Z. Job quality e todos os checks concluíram com sucesso.
Consulta read-only via gh; nenhum push feito para esta verificação.
Essa evidência histórica não verifica P2-02. A [verificação remota final de P2-02](#verificação-remota-final--p2-02--s11) abaixo confirma e75126a posteriormente em S11.

<a id="validação-registrada"></a>

## Validação registrada — S9

Baseline P1 antes das mudanças: 44 testes unittest passaram. P2: **127 testes pytest
passaram**, além de 82 subtestes herdados; Ruff check/format, mypy de 11 módulos e
compileall passaram. Inclui parsing/Unicode/datas/metadata ausente, dois tipos de
registro, paginação, zero resultados, timeout, retries, rate limit, Retry-After,
redirecionamentos, limites, erros de banco, execução parcial e preservação v1.

Integração offline demonstra primeira gravação, replay, mudança de texto/metadata,
identidade estável, versões antigas, reabertura, integrity_check=ok e nenhuma
violação de FK. Nenhum teste valida conclusão científica ou qualidade da query.
Reprodução em venv temporário limpo: instalação pelos manifests, pip check, Ruff,
mypy e a suíte de 124 testes então existente passaram; três casos adicionais de
falha passaram na suíte final de 127. CLI antiga e nova foram verificadas.
191 links/âncoras internos, compileall e git diff --check passaram; revisão de arquivos não
encontrou credenciais/contato real ou corpus entre os candidatos ao versionamento.

## Live Smoke Test

**PASSED**, executado separadamente da suíte padrão, com contato fornecido pelo
usuário somente no ambiente e sem API key. Consulta de demonstração, não estratégia
científica oficial: `antimicrobial resistance[Title/Abstract]`.

| Evidência | Resultado observado |
| --- | --- |
| Período UTC | 2026-09-28 23:36:12.756325 a 23:36:16.576452 |
| Limites | max-records=3; batch-size=2; duas execuções explícitas |
| Primeira execução | 3 solicitados, 3 recebidos, 3 identidades criadas; succeeded / exit 0 |
| Segunda execução | 3 recebidos; 0 criados, 3 duplicados, 0 versões novas; succeeded / exit 0 |
| PMIDs retornados | 42542126, 42569368, 42729539 |
| SQLite após replay | 3 documentos, 3 snapshots, 6 observações de coleta |
| Verificação do banco | integrity_check=ok; foreign_key_check sem violações |
| Reprodução | Reabertura pelo repository confirmou IDs, versões, hashes e duas coletas por documento |
| Conteúdo | Os três registros declarados como abstract; texto não incluído nesta evidência |

Banco real permaneceu apenas em data/ ignorado pelo Git. Nenhum abstract, XML real,
email ou chave foi adicionado ao versionamento. A mudança de conteúdo/metadata e a
preservação de snapshots anteriores foram verificadas com fixtures controladas, não
por alteração artificial dos registros reais da fonte.

P2-01 **COMPLETED** no escopo técnico de S9: checks locais, testes offline, CI
configurado e integração real demonstrada. A execução remota ainda não tinha sido verificada em S9;
a seção CI registra a confirmação posterior em S10. O resultado live não mede relevância, cobertura, recall ou validade
científica da query; OQ-011 permanece OPEN. Repita o comando manual acima para um
novo smoke: os resultados podem mudar com atualizações da fonte.

## Limites e próximo milestone

Preparação determinística local está implementada em S11. Classificação experimental está implementada em S12/S13; anotação offline em S14.
Não há detecção/tradução, LLM, embeddings, FAISS, RAG,
revisão, alertas, PostgreSQL ou deployment. XML integral, execução durável, restart
por cursor, busca exaustiva e fontes além de PubMed/RSS não estão implementados. Modelos e
frameworks-alvo mantêm seus status. Query científica permanece OQ-011 OPEN.

Próximo recomendado: **P4-01: classificação**, com guia de rótulos, corpus e
decisões de modelo próprias. P3-01: preparação foi concluído tecnicamente em S11.

## RSS manual — P2-02

[Verificação e condições ECDC](04-data-sources.md#verificação-oficial-rss-ecdc--s10--p2-02).
Após conferir a fonte e os termos, exemplo de smoke técnico (não recorte científico):

```sh
PYTHONPATH=src .venv/bin/python -m aries ingest rss \
  --source-id ecdc_news --source-name 'ECDC News/press releases' \
  --feed-url https://www.ecdc.europa.eu/en/taxonomy/term/1307/feed \
  --database data/rss-smoke.sqlite3 --max-records 3 --timeout 20
# Repetir exatamente o comando com o mesmo banco para verificar replay.
```

Sem URL default, NCBI params, credenciais RSS ou carregamento de .env. --source-id,
--feed-url e --database são obrigatórios; --source-name opcional. --max-records
padrão 100, intervalo 1–1000; --timeout padrão 20 s, >0 até 60; --max-attempts padrão
3, intervalo 1–3; --backoff-seconds padrão 1, >0 até 10. Limites locais; não são
rate limits declarados pela fonte. Somente uma resposta/feed por invocação, além
de retries limitados. O limite de registros é aplicado depois do download.

URL de aquisição: HTTPS, porta 443, hostname DNS, sem credenciais/query/fragmento,
whitespace ou IP literal; nomes localhost/local/internal são recusados. Escopo é
uma CLI operada com **fonte pública previamente verificada**, não serviço/proxy
exposto a URLs de usuários externos. Não há resolução/pinning DNS; não se promete
proteção completa contra DNS rebinding ou egress de produção. Item URLs são apenas
evidência, nunca acessadas. Redirects (inclusive mesmo host) falham; configure o
endpoint final oficial após verificar mudança, não siga redirects automaticamente.

XML: máximo 2 MiB, 64 níveis e 20000 nós; UTF-8 (BOM permitido), DTD e declarações
de entidades recusadas antes do parser. Sem resolução de recursos, XInclude ou
HTML rendering. Content-Encoding comprimido é rejeitado; Accept-Encoding identity.
ElementTree não é validador universal de RSS; versões de Python/Expat devem ser
mantidas atualizadas. Atom, RSS 1.0, outros encodings e estruturas não suportadas
falham explicitamente. Sem dependência externa adicional.

Exit 0/1/2 e ExecutionRecord/recibos mantêm a convenção PubMed. Eventos HTTP incluem
fonte/execução/tentativa/duração/status, sem corpo/headers. IDs externos RSS podem
ser URLs públicas e aparecem nos recibos. Metadata autoral pertence ao snapshot,
não aos logs. Novos códigos: UNSUPPORTED_CONTENT_ENCODING, UNSUPPORTED_FEED_FORMAT,
UNSUPPORTED_XML_ENCODING, XML_LIMIT_EXCEEDED, INVALID_FEED, INVALID_RSS_FIELD,
INVALID_GUID, INVALID_ITEM_URL, MISSING_ITEM_URL, MISSING_ITEM_IDENTITY,
DUPLICATE_ITEM_IDENTITY; demais erros HTTP/contrato/persistência seguem o padrão.
Mesmo feed pode ter execução parcial se um item posterior falhar. Nenhum dado real
vai ao Git. Raw/Object Storage = OPEN; banco local não preserva XML integral.

## Live RSS Smoke Test — S10

**PASSED**, separado do pytest/CI, em 2026-09-29. CLI do exemplo acima executada
duas vezes em banco novo sob data/ ignorado, com intervalo local de 2 s.
Sem autenticação, scraping ou fetch de páginas de itens.

| Evidência | Resultado observado |
| --- | --- |
| Fonte | ecdc_news; ECDC News/press releases; endpoint oficial da seção RSS manual |
| Período UTC | 2026-09-29T13:32:49.332183Z a 2026-09-29T13:32:52.901550Z |
| Execução inicial | cb5305b9-ceb1-4ce1-9617-d3a2e4da699c; 3 processados, 3 criados, 0 duplicados/atualizados/erros; succeeded, exit 0 |
| Replay | e31440c6-af8a-4522-ba1f-54893a74fb18; 3 processados, 0 criados, 3 duplicados, 0 atualizados/erros; succeeded, exit 0 |
| Persistência | 3 documentos, 3 versões, 6 observações; schema 1; IDs/versões/hashes estáveis |
| Integridade | integrity_check=ok; foreign_key_check sem violações; repository reaberto confirmou duas coletas por snapshot |
| Conteúdo | 3 feed_summary; nenhum corpo ou XML real incluído na evidência/Git |

Snapshot alterado foi testado somente com fixtures; não se modificou evidência real
para simular atualização. Não se repetiu o live PubMed em S10: compatibilidade e
replay foram verificados offline, e o smoke S9 permanece registrado acima. O teste
multi-fonte principal usa collectors reais com transportes sintéticos no mesmo banco,
não substitui seus parsers nem o repository. Não é experimento científico.

## Validação final — S10 / P2-02

Em 2026-09-29, os comandos da seção Ambiente e reprodução passaram:

| Verificação | Resultado |
| --- | --- |
| pytest com PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 | **234 passed, 82 subtests passed**; conftest bloqueia sockets/DNS, sem integração externa |
| Ruff check / format --check | PASSED / PASSED |
| mypy | PASSED, 15 módulos em src |
| compileall src/tests/scripts | PASSED |
| check_links | 216 links/âncoras internos, 0 problemas |
| git diff --check | PASSED |
| CLIs | Help PubMed/RSS e testes de ingestão/replay offline passaram; CLI JSON histórica preservada |
| Integração multi-fonte | Uma instância repository/SQLite, 6 identidades, 7 snapshots após alteração RSS e 15 observações; integrity_check=ok, sem violações FK |

Os seis arquivos Python de testes do baseline c9a0334 (incluindo conftest) foram
comparados byte a byte e permanecem intactos. Contratos, repository, adapter SQLite,
parser/CLI PubMed, manifests e workflow também não mudaram. O ajuste PubMed limita-se
à extração de primitivas HTTP comuns; seus testes existentes continuam passando.
Novo teste de metadata alterada verifica mesmo hash com snapshot distinto;
validação de XML/URL, falha recuperável e bloqueio DNS têm casos adicionais.

Revisão do diff e dos arquivos candidatos não encontrou credencial, contato real,
banco ou corpus real entre eles; artefatos live estão ignorados. Âncoras anteriores
dos títulos alterados foram preservadas por IDs HTML explícitos. O compilado
histórico recebeu apenas uma nota de encaminhamento às OQs atuais.

P2-02 **COMPLETED** no escopo técnico. No fechamento S10, CI remoto do baseline
estava VERIFIED e alterações locais de P2-02 PENDING remoto, sem push. S11 verifica
o commit final abaixo. P3-01: preparação era o próximo milestone, sem implementação
em S10; sua execução posterior está registrada nas seções seguintes.

## Verificação remota final — P2-02 / S11

**P2-02 CI remote = VERIFIED**, consulta read-only via gh em 2026-09-29.
Commit final de P2-02: `e75126a2035483dd78cb6b65a11eef837b9f527b`
(`docs: record final P2-02 validation`), correspondente ao HEAD e origin/main
inspecionados antes de P3-01. Workflow **Quality**,
[run 36610733386](https://github.com/FernandoGT3/ARIES/actions/runs/36610733386),
status **completed**, conclusion **success**. Criado 2026-09-29T18:15:13Z,
finalizado 2026-09-29T18:15:35Z. Job quality: 18:15:16Z–18:15:34Z.
Instalação, Ruff check/format, mypy, pytest, compileall, links e diff check
concluíram com sucesso. Esta evidência encerra o PENDING histórico de S10;
não verifica alterações locais posteriores de P3-01. Nenhum push foi executado.

## Preparação offline — P3-01

P3-01: preparação opera sobre snapshots já persistidos, sem HTTP. Política fixa
preprocessing-v1 / preparation-default-v1, sem dependência ou segredo novo.
[Regras e limites](06-data-pipeline.md#preparação-implementada--p3-01--s11) e
[contrato/persistência](09-data-model.md#prepareddocument--p3-01) são canônicos.

Exemplo reproduzível inteiramente sintético na raiz (o diretório data já existe):

```sh
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json --database data/preparation-demo-raw.sqlite3
PYTHONPATH=src .venv/bin/python -m aries prepare \
  --database data/preparation-demo-raw.sqlite3 \
  --prepared-database data/preparation-demo-derived.sqlite3 \
  --document synthetic-document-001 fixture-v1
# Repetir a preparação conserva prepared_id/created_at e retorna unchanged.
```

--database precisa ser arquivo existente; --prepared-database é outro arquivo,
com pai existente. Mesmos caminhos, symlinks ou hardlinks são recusados. ARIE/ARIP
são formatos separados; nenhuma migração ou alteração dos snapshots brutos.
Para documentos coletados, usar **IDs internos/versões retornados nos recibos**,
não PMID/GUID. Repetir --document ID VERSION para lote de até 100; não existe
seleção implícita por fonte, latest, varredura do corpus ou coleta automática.
CLIs antigas, ingest pubmed e ingest rss permanecem disponíveis.

Exit 0: lote completo em stdout. Exit 1: lote com falha em stderr, incluindo
recibos dos itens bem-sucedidos; o processamento continua após erros esperados.
Exit 2: configuração inválida/argparse. Registro por item contém ExecutionRecord,
IDs/fingerprints/outcome/warnings, sem texto, título, URL ou caminho. RAW_DOCUMENT_NOT_FOUND,
INVALID_PREPARED_DOCUMENT, PREPARATION_CONFLICT e códigos de armazenamento são
explícitos; lock é failed_retryable, sem retry automático. Salvar JSON emitido em
arquivo local ignorado para auditoria de tentativas; execuções não são duráveis no banco.

Leitura e conferência de lineage sem rede (substituir PREPARED_ID pelo recibo):

```python
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository

with SQLiteDocumentRepository("data/preparation-demo-raw.sqlite3") as raw:
    with SQLitePreparedDocumentRepository("data/preparation-demo-derived.sqlite3") as prepared:
        result = prepared.get("PREPARED_ID")
        if result is not None:
            source = raw.get(result.source_document_id, result.source_document_version)
            assert source is not None and result.matches_source(source)
            # source preserva URL, external_id, datas, texto e metadata originais.
```

Conservar os dois bancos juntos: não há FK entre arquivos. fingerprints e IDs
permitem detectar origem divergente, não recuperar um bruto perdido. Não há mapa
de offsets entre textos. Markup fora do subset é conservado com warning para revisão;
conteúdo ausente não significa resultado científico negativo. Runtimes diferentes
sob a mesma chave podem gerar PREPARATION_CONFLICT: preservar o ambiente registrado
ou versionar explicitamente o componente/configuração antes de reprocessar.

## Validação local — S11 / P3-01

Baseline anterior executado: **234 passed, 82 subtests passed**. Suíte ampliada:
**293 passed, 82 subtests passed**, com sockets/DNS bloqueados, transportes sintéticos
e SQLite temporário. Sem novos smokes PubMed/RSS, modelos, credenciais ou dados reais.
Testes em test_preprocessing.py, test_prepared_repository.py e test_preparation_service.py.

Integração: os dois collectors reais → mesmo ingest/repository bruto → **mesmo
Preprocessor** → repository preparado. Seis documentos brutos; após atualização
RSS, sete snapshots/sete observações. Oito derivados incluindo atualização e versão
de componente simulada **somente no teste**. Replay é UNCHANGED; originais e derivados
anteriores permanecem recuperáveis. Ambos os bancos: integrity_check=ok e
foreign_key_check sem violações (sem FK entre arquivos, conforme ADR-020).

Checks finais executados em 2026-09-29:

| Comando/verificação | Resultado |
| --- | --- |
| .venv/bin/ruff check | PASSED |
| .venv/bin/ruff format --check | PASSED |
| .venv/bin/mypy | PASSED, 22 módulos em src |
| PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q | 293 passed, 82 subtests passed |
| .venv/bin/python -m compileall -q src tests scripts | PASSED |
| .venv/bin/python scripts/check_links.py | 242 links/âncoras locais, 0 problemas |
| git diff --check | PASSED |
| CLI real python -m aries em diretório temporário | Fixture → raw → prepare → replay: created/unchanged; mesmo prepared_id, raw byte a byte intacto e integridade de ambos os bancos OK. |
| Comparação com HEAD e75126a | 31 arquivos de testes/fixtures/contratos/coletores/repository bruto/ingestão/manifests/CI/env-example byte a byte intactos. |

Revisão dos arquivos alterados/novos e busca de padrões de credenciais não encontrou
segredo, contato real, banco ou corpus real nos candidatos ao versionamento. Nenhuma
dependência adicionada; formatos e serviços-alvo permanecem futuros.

P3-01 COMPLETED no alcance técnico de S11; não representa avaliação científica.
CI remoto de P2-02 VERIFIED acima e CI remoto de P3-01 **VERIFIED** abaixo. Próximo: **P4-01: classificação**, condicionado a guia
de rótulos, corpus e decisões OQ-002/OQ-007/OQ-008; não implementado nesta sessão.

## Verificação remota final — P3-01 / S11

**P3-01 CI remote = VERIFIED** para o commit `3fd4f313cf38a480991c4198510d8be3739b1268`.
O workflow **Quality** foi executado por push no GitHub Actions: [run
36618576793](https://github.com/FernandoGT3/ARIES/actions/runs/36618576793),
status **completed**, conclusion **success**, criado em 2026-09-29T19:20:46Z e
finalizado em 2026-09-29T19:21:06Z. O job `quality` concluiu com sucesso a
instalacao, Ruff check/format, mypy, pytest, compileall, check_links e diff check.
Uma segunda execucao do mesmo SHA, [run 36618576851](https://github.com/FernandoGT3/ARIES/actions/runs/36618576851),
tambem concluiu com sucesso.

## Auditoria Unicode e CI — S12

**UNICODE_NORMALIZATION = NFC**, encontrado em Preprocessor antes de S12 e mantido.
Confirmado em código, operações, testes e ADR-020. Testes adicionais em
test_unicode_policy.py cobrem formas compostas/decompostas, múltiplos idiomas,
µ/μ, ≥/≤, letras gregas, expoentes/subscritos e nomes científicos.
Sem mudança de preprocessing-v1/preparation-default-v1, fingerprints, snapshots ou
migração. Raw e replay de P3 permanecem compatíveis.

**P3-01 CI remote = VERIFIED**, novamente conferido no estado final incluindo docs:
SHA `61d6349643f5a66b9ab060a4d95d789a31e0d04e`, workflow **Quality**,
[run 36648107986](https://github.com/FernandoGT3/ARIES/actions/runs/36648107986),
completed/success; criado 2026-09-30T00:00:19Z, finalizado 00:00:42Z (29/09 local).
Job quality e instalação, Ruff check/format, mypy, pytest, compileall, links e diff
check passaram. A evidência histórica de 3fd4f31 acima permanece válida.
Registro histórico S12: consulta read-only, sem push pelo agente naquela sessão; P4 local estava **CI_REMOTE = PENDING**. Publicação/verificação posterior em S13, abaixo.

## Classificação experimental offline — P4-01

**PARTIALLY IMPLEMENTED**, cenário C. Não há corpus científico anotado nem avaliação
científica. [Tarefa/guia](classification-task-v1.md) e [métricas](10-evaluation.md#harness-de-relevância--s12--p4-01)
são canônicos. Runtime stdlib; nenhum modelo, segredo ou dependência nova.

Após persistir/preparar documento, usar o prepared_id retornado pela CLI prepare:

```sh
PYTHONPATH=src .venv/bin/python -m aries classify \
  --database data/preparation-demo-raw.sqlite3 \
  --prepared-database data/preparation-demo-derived.sqlite3 \
  --prepared-id ID_RETORNADO_POR_PREPARE
```

Ambos os arquivos devem existir. Um snapshot por invocação; sem coleta, corpus scan
ou agendamento. O serviço valida PreparedDocument → raw exato → fonte antes do
baseline. Sucesso, inclusive abstenção: exit 0/stdout. Erro operacional: exit 1/stderr,
result=None. Configuração inválida: exit 2. JSON contém ExecutionRecord e resultado
com referências/offsets, não texto, URL, título, anotadores ou caminho do banco.
Nenhum resultado é salvo automaticamente em SQLite; guardar cada JSON emitido em
arquivo local próprio se necessário. As CLIs anteriores permanecem disponíveis.

Exercitar o harness com fixtures **SYNTHETIC / ENGINEERING**, sem rede ou benchmark:

```sh
PYTHONPATH=src .venv/bin/python - <<'PY'
import json
from pathlib import Path
from aries.classification import RuleBaselineClassifier
from aries.classification.corpus import load_prepared_documents

root = Path("tests/fixtures/classification")
documents = load_prepared_documents(root / "prepared_documents.json")
classifier = RuleBaselineClassifier()
results = [classifier.classify(document).to_mapping() for document in documents.values()]
Path("data").mkdir(exist_ok=True)
Path("data/p4-engineering-predictions.json").write_text(json.dumps(results), encoding="utf-8")
PY
PYTHONPATH=src .venv/bin/python -m aries evaluate \
  --corpus tests/fixtures/classification/corpus.json \
  --prepared-documents tests/fixtures/classification/prepared_documents.json \
  --predictions data/p4-engineering-predictions.json
```

A CLI evaluate **não executa classifier**; recebe predições separadas, permitindo
comparações futuras. Não use a fixture como gold real. Nenhum split foi atribuído;
--split train/validation/test é obrigatório apenas para corpus previamente
particionado. Não compara políticas misturadas nem predições incompletas. Entrada
inválida retorna exit 1/INVALID_EVALUATION_INPUT, sem caminho ou conteúdo nos erros.
O JSON de saída marca purpose=engineering_fixture_check; não interpretar suas razões
como qualidade científica, metas atingidas ou ranking entre modelos.

API: load_corpus(path, documents) valida manifesto/referências/leakage; evaluate(corpus,
predictions, documents, split=...) calcula métricas. Para corpus futuro, preparar
export dos snapshots por PreparedDocument.to_mapping e manter referências/raw juntos.
Nenhuma amostragem, anotação humana, split, treinamento ou adjudicação é automatizada.

## Validação local — S12 / P4-01

Baseline inicial executado: **293 passed, 82 subtests passed**. Suíte ampliada:
**365 passed, 82 subtests passed**; 72 novos testes de contratos, baseline, corpus,
métricas, Unicode e integração, com bloqueio de rede preservado. Nenhum smoke live
PubMed/RSS ou chamada a modelo foi realizado. Testes P1/P2/P3 permanecem presentes.

Integração com os dois collectors reais e transportes sintéticos confirma mesmo
Preprocessor/Classifier, lineage, raw/preparado intactos e replay de P3. Resultados
repetidos têm identidade/fingerprint estáveis e execução distinta; mudanças de
política ou snapshot são distinguíveis. Erro operacional não se torna irrelevant.
Casos de métricas têm resultados calculados manualmente; nenhuma avaliação científica.

P4-01 continua parcial: faltam validação humana do guia/taxonomia/idiomas, corpus
adjudicado e permitido, grupos/splits, metas prévias e experimento comparável.
Próxima tarefa permanece **P4-01: classificação**; não avançar para P5-01 por inércia.

Checks finais executados em 2026-09-29 (America/Sao_Paulo):

| Comando/verificação | Resultado |
| --- | --- |
| .venv/bin/ruff check | PASSED |
| .venv/bin/ruff format --check | PASSED, 86 arquivos |
| .venv/bin/mypy | PASSED, 29 módulos em src |
| PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q | 365 passed, 82 subtests passed |
| .venv/bin/python -m compileall -q src tests scripts | PASSED |
| .venv/bin/python scripts/check_links.py | 270 links/âncoras locais, 0 problemas |
| git diff --check | PASSED |
| CLI real python -m aries em diretório temporário | Fixture → raw → prepare → classify → replay: identidade/fingerprint estáveis; nova execução; bruto e preparado byte a byte intactos após classificação. Replay P3 unchanged. integrity_check=ok e foreign_key_check sem violações em ambos os bancos. |
| CLI evaluate independente | Recebeu 9 fixtures/predições sintéticas; purpose=engineering_fixture_check, incluindo FP/FN deliberados. Não constitui avaliação científica. |
| Comparação com HEAD 61d6349 | 45 arquivos anteriores de testes/fixtures/runtime/config/scripts/CI byte a byte intactos. No runtime anterior, apenas dispatch/help da CLI e docstring do pacote foram modificados. |
| Escopo histórico do roadmap | Título, objetivo, entregáveis, dependências e critérios de P4-01 preservados; somente status da linha atualizado. |

Revisão dos 38 arquivos alterados/novos e busca de padrões de credenciais não
identificaram segredo, contato real, banco ou corpus real nos candidatos ao
versionamento. Nenhuma dependência adicionada. Alterações locais, sem commit/push
na sessão S12; naquele fechamento, **P4-01 CI_REMOTE = PENDING**. S13 registra a publicação e a verificação posteriores abaixo.

## P3-01 commit lineage / CI evidence

Auditoria S13 em 2026-09-30: git log, git show, parents, arquivos alterados e gh run
view confirmam **dois commits válidos com papéis diferentes**, na branch main:

- **P3-01 implementation commit = 3fd4f313cf38a480991c4198510d8be3739b1268**.
  Parent e75126a2035483dd78cb6b65a11eef837b9f527b; mensagem
  feat: add deterministic document preparation. 30 arquivos: implementação de
  preparação/persistência/CLI, três arquivos de testes e documentação.
- **P3-01 final documented state = 61d6349643f5a66b9ab060a4d95d789a31e0d04e**.
  Parent direto 3fd4f313cf38a480991c4198510d8be3739b1268; mensagem
  docs: verify P3-01 remote CI. Altera somente sete documentos: AGENTS.md,
  CHANGELOG.md, README.md, docs/14-roadmap.md, docs/development.md,
  docs/technology-stack.md e docs/traceability.md. Nenhum código/teste alterado.
- **P3-01 final CI verified commit = 61d6349643f5a66b9ab060a4d95d789a31e0d04e**.
  É o último estado de P3 antes do filho f471fe1, que introduziu P4.

| SHA / papel | Workflow / run | Estado | Instantes UTC, criado → finalizado |
| --- | --- | --- | --- |
| 3fd4f31 / implementação | Quality / [36618576793](https://github.com/FernandoGT3/ARIES/actions/runs/36618576793) | completed / success | 2026-09-29T19:20:46Z → 19:21:06Z |
| 61d6349 / estado documental final | Quality / [36648107986](https://github.com/FernandoGT3/ARIES/actions/runs/36648107986) | completed / success | 2026-09-30T00:00:19Z → 00:00:42Z |

Os dois jobs quality passaram instalação, Ruff check/format, mypy, pytest,
compileall, links e diff. Não atribuir o run de um SHA ao outro. A evidência
histórica de 3fd4f31 permanece correta; referências de estado atual usam 61d6349.
Não houve rebase, amend, substituição de SHA ou force push.

## Fechamento de engenharia P4-01 — S13

Inspeção inicial: main e origin/main em **f471fe17e6268b83d78c611a86bd4952de97608e**,
árvore limpa. A engineering foundation S12 já havia sido commitada/publicada com
feat: add classification baseline and evaluation. Quality / [run 36653411718](https://github.com/FernandoGT3/ARIES/actions/runs/36653411718)
completed/success, 2026-09-30T01:05:09Z → 01:05:32Z; todos os checks do job passaram.
Essa evidência resolve o PENDING histórico de S12, sem alegar que o agente fez aquele push.
O saneamento S13 foi publicado em outro commit, preservando o histórico; evidência ao final desta seção.

Baseline local conferido: **365 passed, 82 subtests passed**. Nova convenção
relevance-evaluation-v2 e imutabilidade futura do guia constam na extensão de ADR-021.
Guia/taxonomia continuam PROVISIONAL / EXPERIMENTAL; guia NOT FROZEN; corpus NOT
AVAILABLE; avaliação científica NOT PERFORMED; P4-01 PARTIALLY IMPLEMENTED.

### Diagnóstico de erros na avaliação

O comando evaluate continua consumindo apenas predições explícitas. Quando houve
falha real, conservar ExecutionRecord e informar separadamente, se necessário,
--operational-errors CAMINHO_JSON. Formato: objeto com prepared_id exato como chave
e código operacional sanitizado como valor, por exemplo CLASSIFICATION_FAILED.
Não usar null solto como predição nem inferir falha de um ID simplesmente ausente.

API: evaluate(..., operational_errors={prepared_id: error_code}). Sem esse argumento,
o comportamento de exigir todas as predições permanece. IDs selecionados precisam
estar exatamente em uma das duas entradas. O mapa recebe os mesmos limites locais
JSON/UTF-8/1 MiB; códigos ASCII em maiúsculas, sem mensagens privadas.

Com falhas, exit 1/stderr, evaluation_status=incomplete, contadores elegíveis/globais
separados e metrics=null; nenhuma métrica de qualidade ou coverage parcial é emitida.
Entrada inválida continua INVALID_EVALUATION_INPUT. Sem falhas, exit 0/stdout,
evaluation_status=complete, error_count=overall_error_count=0, métricas v2 conforme
[política canônica](10-evaluation.md#harness-de-relevância--s12--p4-01).

### Verificações locais do fechamento S13

Executadas em 2026-09-30, antes de commit/push:

| Comando / verificação | Resultado |
| --- | --- |
| .venv/bin/ruff check | PASSED |
| .venv/bin/ruff format --check | PASSED, 86 arquivos |
| .venv/bin/mypy | PASSED, 29 módulos |
| PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q | 387 passed, 82 subtests passed |
| .venv/bin/python -m compileall -q src tests scripts | PASSED |
| .venv/bin/python scripts/check_links.py | PASSED, 278 links/âncoras, 0 problemas |
| git diff --check | PASSED |
| Comparação com f471fe1 | 60 arquivos anteriores intactos: runtime exceto evaluator/CLI de avaliação, testes não afetados, fixtures, dependências, configuração e CI. |

Os 22 novos casos são sintéticos e calculados manualmente. P1/P2/P3, NFC, lineage,
raw/preparados imutáveis e replay permanecem testados; conftest bloqueia sockets/DNS.
Nenhum acesso a modelo/coletor ou corpus externo. O guide version já era obrigatório
em contratos/testes; nenhum campo duplicado ou congelamento fictício foi introduzido.
Revisão dos arquivos candidatos não identificou segredo, banco, contato real ou
artefato temporário; nenhuma dependência nova. Corpus continua somente sintético.

### P4-01 engineering foundation remote CI — VERIFIED

Commit do saneamento: **46e1f66b8b5925e8cb68e878aa31e47471c322b2** (46e1f66),
fix: finalize P4 evaluation semantics, parent f471fe17e6268b83d78c611a86bd4952de97608e.
Push normal realizado para origin/main; remote <https://github.com/FernandoGT3/ARIES.git>.
Sem force push, amend ou rebase.

Workflow **Quality**, branch **main**, [run 36714051539](https://github.com/FernandoGT3/ARIES/actions/runs/36714051539),
status **completed**, conclusion **success**, headSha exatamente
46e1f66b8b5925e8cb68e878aa31e47471c322b2. Criado em **2026-09-30T12:20:13Z**,
finalizado em **2026-09-30T12:20:41Z**. Job quality 109882316893 aprovado.
Instalação, Ruff check/format, mypy, pytest, compileall, links e diff passaram.
Log remoto: **387 passed**; Ruff: 86 arquivos; mypy: 29 módulos; links: 278, 0 problemas.
O relatório local de 82 subtestes está separado na tabela acima.

**P4-01 engineering foundation CI remote = VERIFIED** para o SHA acima.
Este registro documental é um commit descendente, sem mudança de código ou testes;
seu próprio SHA/workflow também será conferido e identificado no relatório de entrega,
sem atribuir o run de implementação a outro commit.

Estado canônico: P4-01 **PARTIALLY IMPLEMENTED**; engineering foundation **IMPLEMENTED**;
local checks **PASSED**; remote CI **VERIFIED**. Corpus **NOT AVAILABLE**; Scientific
Evaluation **NOT PERFORMED**; Taxonomy **PROVISIONAL / EXPERIMENTAL**; guide **NOT FROZEN**.
P4-01B/P5-01 não iniciados; esta tarefa encerra no fechamento de engenharia.

Validação do registro documental: check_links passou com 279 links/âncoras locais;
git diff --check passou. Nenhum código/teste mudou após o CI de 46e1f66.

## Anotação offline — P4-01B / S14

**Infraestrutura IMPLEMENTED; anotação científica PENDING.**
[Protocolo](classification-annotation-protocol-v1.md) e ADR-022 são canônicos.
Pacotes JSON, stdlib, sem dependência/env/secreto novo. Preparação e evaluator v2
continuam iguais; split_version é apenas metadata opcional nova.

### Baseline publicado confirmado

Inspeção inicial: main/origin/main limpos em
**f338689608144c812d347631ea901230b730c2d8**, filho documental de 46e1f66.
P4-01A final CI remoto **VERIFIED**, consulta read-only em 2026-09-30:
Quality/main, [run 36714377867](https://github.com/FernandoGT3/ARIES/actions/runs/36714377867),
headSha exato acima, completed/success, criado 2026-09-30T12:23:13Z e finalizado
12:23:37Z. Não houve push para conferir isso. Evidência anterior de 46e1f66 permanece
válida para seu SHA; não é CI das alterações S14. Baseline local antes de modificar:
**387 passed, 82 subtests passed**, PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q.

### CLI mínima e reprodução sintética

`python -m aries annotations {export,validate,import} --help`.
Manifesto seleciona snapshots explicitamente, sem scan de banco/coleta/amostragem
automática. Cada entrada usa referência exata, fonte conferida no bruto, idioma,
plano de seleção e governança. Curador cria CandidateManifest/to_mapping no Python
ou JSON conforme contrato; fingerprint obrigatório valida o conteúdo recebido.
A CLI não cria candidatos científicos por conta própria.

Exemplo **SYNTHETIC / ENGINEERING ONLY**, sem autorizar anotação real:

```sh
PYTHONPATH=src .venv/bin/python -m aries annotations export \
  --manifest tests/fixtures/annotation/candidate-manifest.json \
  --prepared-documents tests/fixtures/classification/prepared_documents.json \
  --annotator-id reviewer-A --round 1 --output data/annotation-demo-package.json

PYTHONPATH=src .venv/bin/python -m aries annotations validate \
  --manifest tests/fixtures/annotation/candidate-manifest.json \
  --prepared-documents tests/fixtures/classification/prepared_documents.json \
  --annotations tests/fixtures/annotation/synthetic-annotations.json \
  --reviewer reviewer-A --round 1

PYTHONPATH=src .venv/bin/python -m aries annotations import \
  --manifest tests/fixtures/annotation/candidate-manifest.json \
  --prepared-documents tests/fixtures/classification/prepared_documents.json \
  --annotations tests/fixtures/annotation/synthetic-annotations.json \
  --reviewer reviewer-A --round 1 --output data/annotation-demo-import.json
```

Saídas não devem existir; para repetir, escolha novos caminhos. Arquivos anteriores
não são apagados nem sobrescritos. Parent deve existir; os exemplos usam data/ ignorado.
Snapshots JSON de preparação também ficam locais; não enviar todos os snapshots ao
anotador para contornar o guard do export. Distribuir apenas o pacote revisado.

Para uso humano futuro, o revisor entrega **lista JSON de HumanAnnotation**, conforme
[contrato](09-data-model.md#corpus-e-anotações-independentes--s14), com provenance=human,
seus IDs/rodada, timestamp real e própria decisão/evidência; nenhum preenchimento por
baseline/LLM. A fixture demonstra formato com provenance=synthetic e não deve ser
renomeada para human. Pacote contém referenciais de versões/manifest_hash e campos
textuais, mas nenhuma resposta sugerida. Construção do registro via
HumanAnnotation(...).to_mapping() ou edição JSON é manual; não há formulário/UI.
Validar/importar cada revisor separadamente antes de reunir as listas para adjudicação.
Para dupla anotação sobre mesma seleção, repetir --reviewer no validate/import da
lista reunida; faltas/drafts são erros. Subconjunto com design distinto usa manifesto
próprio. Import preserva todos os campos/instantes, normalizando apenas serialização.

Export: sem texto para unknown/internal/restricted/excluded; redistributable exige
registro de permissão e atribuição. Import: só leitura allowed_internal/redistributable,
ref/manifesto/versões/rodada/revisor/evidência válidos e todas as submissões esperadas.
Pseudônimos/códigos começam por letra, até 64 caracteres ASCII alfanuméricos/._-;
governance_reference é código, não caminho pessoal. Rationale até 1000 caracteres,
sem identidade pessoal. Não há comprovação automática da autorização ou competência.

Exit 0/stdout: recibo com componente, operação, estado, manifest_sha256, contagem de
exemplos e timestamp; sem texto/anotadores/labels/caminhos. Exit 1/stderr:
INVALID_ANNOTATION_ARTIFACT sanitizado, sem payload/traceback; uso inválido exit 2.
JSON UTF-8 até 1 MiB, chaves únicas e sem NaN; leitura usa loader de P4-01A.
Destino existente/escrita indisponível também retorna falha explícita; registro não
é retry automático. Nenhuma execução chama rede, banco ou modelo.

### API de adjudicação e congelamento

`validate_annotations(manifest, documents, annotations, reviewers=[...],
annotation_round=...)` retorna diagnóstico por exemplo sem percentual/kappa/label
final. require_complete=False permite examinar pendências sem importá-las.
Adjudication é fornecida pelo responsável, com hashes das anotações originais
(`fingerprint(annotation.to_mapping())`), rótulo/evidência ou needs_review e instante.
`validate_adjudications(...)` confere exatidão/completude, sem tomar decisão.

`freeze_corpus(manifest, documents, annotations, adjudications, reviewers=[...],
annotation_round=..., corpus_version=..., frozen_at=...)` gera bundle com originais,
decisões e fingerprint; exige nova versão, decisões resolvidas e datas coerentes.
`validate_frozen_corpus(payload, documents)` revalida o bundle; `write_artifact(path,
payload)` cria arquivo novo sem overwrite. São APIs de engenharia, testadas apenas
com dados sintéticos. Não atestam guia validado, participante real, licenciamento,
metas ou aptidão científica. Guia/protocolo não recebem timestamp de freeze fictício.

Não há atribuição de splits, estimador de agreement ou conversão automática para
Corpus científico. Essas políticas e o checkpoint humano estão no protocolo.
`evaluate(..., split_version=...)` e CLI evaluate --split-version identificam futura
atribuição; versão sem --split é rejeitada. Ausência permanece null para compatibilidade
de engenharia. Nenhuma fórmula de relevance-evaluation-v2 mudou.

### Validação local S14

Checks executados em 2026-09-30:

| Comando / verificação | Resultado |
| --- | --- |
| .venv/bin/ruff check | PASSED |
| .venv/bin/ruff format --check | PASSED, 93 arquivos |
| .venv/bin/mypy | PASSED, 33 módulos |
| PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q | **429 passed, 82 subtests passed**, incluindo 42 casos novos |
| .venv/bin/python -m compileall -q src tests scripts | PASSED |
| .venv/bin/python scripts/check_links.py | PASSED, 317 links/âncoras, 0 problemas |
| git diff --check | PASSED |
| CLI python -m aries em processos reais, diretório temporário | Export/validate/import exit 0; overwrite exit 1; anotações intactas e permissões 0600. Fixtures sintéticas apenas. |
| Comparação com f338689 | 58 arquivos anteriores de runtime/testes/fixtures/config/dependências/CI byte a byte intactos; alterações anteriores de runtime limitadas a dispatch e metadata de split. |

A suíte completa mantém regressões P1/P2/P3/P4-01A, bloqueio de rede e testes de
leakage/split overlap. UNICODE_NORMALIZATION=NFC e relevance-evaluation-v2
preservados; guia/protocolo NOT FROZEN; ciência NOT PERFORMED; P5 NOT STARTED.

O inventário
read-only confirmou três documentos/três versões/seis coletas em cada banco de smoke
PubMed/RSS; nenhum conteúdo foi exportado, preparado novamente ou coletado. O candidato
local novo referencia apenas duas fixtures sintéticas existentes. Artefatos reais
permanecem ignorados. Nenhuma credencial/contato pessoal ou biblioteca adicionada.

COMMIT = NOT PERFORMED; PUSH = NOT PERFORMED; REMOTE CI da alteração S14 = PENDING.
Essa pendência decorre do escopo da sessão, não de falha do CI baseline verificado.

## Calibração científica — S15

**Human Study Design DECIDED**, [ADR-023](15-decisions.md#adr-023--scientific-classification-study-design-and-human-review-governance),
[guia](classification-task-v1.md) e [protocolo](classification-annotation-protocol-v1.md).
P4-01 PARTIALLY IMPLEMENTED, P4-01B engenharia IMPLEMENTED. Nenhum runtime externo,
novo banco, mudança de baseline/evaluator v2/NFC ou modelo instalado.

### Auditoria de entrada

Repositório estava limpo em main, HEAD/origin/main
`51f7eac3c3a8b9406159a7241141d3f6da30640f`; baseline local executado:
429 passed, 82 subtests passed. Publicação S14 ocorreu após a sessão anterior:
Quality [36730801403](https://github.com/FernandoGT3/ARIES/actions/runs/36730801403),
headSha exatamente 51f7eac3c3a8b9406159a7241141d3f6da30640f, completed/success,
2026-09-30T14:39:45Z–14:40:16Z, consultado nesta sessão. O PENDING da seção S14
acima é registro histórico, sucedido por esta evidência; não implica falha de CI.
P4-01A final f338689/36714377867 permanece VERIFIED.

Leitura SQLite sem escrita confirmou 3 PubMed com publicação literal em 2027
(Jul 23, Mar, Feb) e 3 ECDC em setembro/2026 (28, 21, 16); **0 elegíveis pela janela**.
Não alterar datas para fazê-las caber. Nenhum direito individual ou preparado
científico disponível. Feed recente não supre arquivo histórico; catálogo documenta
limites e reconsulta oficial. Não houve nova coleta ou export textual real.

**Calibration Corpus NOT CREATED; Scientific Annotation NOT PERFORMED;
Agreement real NOT CALCULATED; Scientific Evaluation NOT PERFORMED.**
Guide/protocol v1 atualizados antes de qualquer anotação real, NOT FROZEN.

### Seleção offline de pool curado

Entradas, locais e permitidas, ainda **não disponíveis para o estudo real**:

- pool.json: lista de CandidateExample.to_mapping(), sem labels;
- raw.json: lista dos RawDocument exatos, formato aceito pelo contrato;
- prepared.json: lista de PreparedDocument.to_mapping();
- plano versionado [calibration-selection-v1.json](../config/calibration-selection-v1.json).

O curador usa `candidate_from_snapshot(raw, prepared, rights, sampling_stratum=...,
selection_reason=..., group_id=..., attribution=...)`, em annotation.selection.
RightsRecord exige hash PreparedReference.of(prepared).snapshot_sha256 e evidência
real das permissões declaradas. Não copiar as permissões fictícias dos testes.
Attribution deve cumprir as condições do conteúdo redistribuível. Campo
selection_metadata é JSON canônico serializado em string; contrato no modelo.
Universe/queries/rights/grupos ficam em registro privado versionado da curadoria.

Exemplo de comando para quando essas entradas existirem, **não executado sobre
corpus real em S15**; parent deve existir e output deve ser novo:

```sh
PYTHONPATH=src .venv/bin/python -m aries annotations select \
  --pool data/calibration-pool-v1.json \
  --raw-documents data/calibration-raw-v1.json \
  --prepared-documents data/calibration-prepared-v1.json \
  --plan config/calibration-selection-v1.json \
  --provenance human --output data/calibration-corpus-v1-candidate.json
```

human indica curadoria real, **não anotação já realizada**, e não é verificado por
assinatura/identidade. Nunca reidentificar fixture synthetic como human. Sem dataset
real elegível, a sessão limita execução aos testes sintéticos.

Exit 0: manifesto v2 com 60 candidatos e recibo CANDIDATE_PREPARED. Exit 1 por déficit:
NOT_CREATED, contagens/exclusões/deficits por célula e hashes do pool/plano; nenhum
manifesto parcial. Erro de contrato/IO: INVALID_ANNOTATION_ARTIFACT sanitizado.
Diagnóstico de estratos é do coordenador, não compõe pacote cego. Nenhum texto,
nota de direitos, ID de pessoa ou caminho é impresso. Limite JSON 1 MiB permanece;
para pool maior, preparar universo/artefatos compatíveis em incremento explícito,
sem remover limite silenciosamente. Timestamp da seleção muda hash, não membership.

Repetição com mesmas entradas gera mesma seleção/ordem, mas arquivo existente é
recusado (0600/O_EXCL); preservar artefato anterior. Nenhuma rede é acessada.
Export/validate/import seguem comandos S14, com reviewer-A e reviewer-B, um arquivo
por pessoa. Para dados humanos, direitos internos são obrigatórios; redistribuição
não confirmada gera pacote reference_only. Não entregar raw/prepared completos
para contornar o export. ARIES não implementa ACL, transporte ou interface de revisão.

### Fechamento, agreement e consenso via API

Após importações independentes completas, reunir listas apenas no ambiente do
coordenador. APIs em annotation.review:

```python
closure = close_round(
    manifest, documents, annotations, annotation_round=1, closed_at=actual_closed_at
)
write_artifact(closure_path, closure)
report = agreement(manifest, documents, annotations, closure=closure)
write_artifact(report_path, report)
```

São chamadas ilustrativas sobre objetos já validados; `actual_closed_at` é instante
real com timezone, paths são novos/privados. Imports: close_round/agreement de
aries.annotation.review; write_artifact de aries.annotation.workflow. Manifest via
CandidateManifest.from_mapping(read_json(path)), documents via load_prepared_documents,
annotations via HumanAnnotation.from_mapping de cada lista. A API exige ambas as
submissões A/B, manifesto exato e closure íntegro; modificar respostas exige outra
rodada/fechamento. Relatório synthetic nunca passa o gate científico.

O consenso é fornecido pelos humanos, não gerado pelo report. Construir
ConsensusAdjudication(adjudication=decisao, participant_ids=("reviewer-A", "reviewer-B"),
status=...), onde Adjudication referencia hashes dos originais, instante, label,
evidência e rationale. Status agreed é validado contra ambos os labels originais;
consensus_adjudicated registra discussão; needs_expert_adjudication exige
needs_review/label=None e bloqueia freeze. `validate_adjudications`, `freeze_corpus`
e `validate_frozen_corpus` aceitam wrapper mantendo compatibilidade sintética antiga.
Nenhuma anotação/adjudicação real foi construída/executada nesta sessão.

`protect_used_version` recebe histórico de HumanAnnotation, campo guide/protocol,
versão anterior/proposta e hashes semânticos anterior/proposto. Mesma versão com
semântica alterada após uso humano gera ContractError. Operador deve fornecer
histórico completo e preservar snapshots; não há detecção automática de semântica
nem registry global. Semantic freeze por primeiro uso difere de aprovação para
principal pelo gate. Nova versão futura exige suporte explícito dos loaders.

### Validação local S15

Checks executados em 2026-09-30:

| Comando / verificação | Resultado |
| --- | --- |
| .venv/bin/ruff check | PASSED |
| .venv/bin/ruff format --check | PASSED, 97 arquivos |
| .venv/bin/mypy | PASSED, 36 módulos |
| PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q | **458 passed, 82 subtests passed**; 29 novos casos S15 |
| .venv/bin/python -m compileall -q src tests scripts | PASSED |
| .venv/bin/python scripts/check_links.py | PASSED, 370 links/âncoras, 0 problemas |
| git diff --check | PASSED |
| Comparação com 51f7eac | Nenhum diff em classification/, preprocessing/, contratos raw, persistence/, fixtures anteriores, dependências/configuração de checks ou workflow CI |

Teste da CLI select com 60 candidatos sintéticos verificou criação, replay recusado,
permissão 0600, déficit sem arquivo parcial e logs sem conteúdo privado. Suíte
completa conserva regressões P1/P2/P3/P4, bloqueio de rede, evaluator v2 e NFC.
Não houve métrica científica; valores calculados nos testes são engenharia.

### Evidência remota S15 — VERIFIED

**P4-01B human-checkpoint / annotation-infrastructure CI remote = VERIFIED**
para o implementation commit `8863df4537d9ec7f54ae6de0f659035148ef9696`
(`feat: formalize classification study and consensus review`), publicado em origin/main.
Quality [run 36761156401](https://github.com/FernandoGT3/ARIES/actions/runs/36761156401):
headSha exato, status completed, conclusion success, criado em
2026-09-30T18:48:01Z e concluído/atualizado em 2026-09-30T18:48:26Z.
Job quality 110043737362, 18:48:05Z–18:48:25Z: Ruff check/format, mypy, pytest,
compileall, links e diff check, todos success. Consulta efetiva após conclusão;
nenhuma inferência de sucesso a partir de checks locais.

Este registro e a atualização de README/AGENTS/CHANGELOG integram um **commit
posterior exclusivamente documental** (`docs: record verified S15 checkpoint CI`),
filho direto de 8863df4. Seu SHA não é o implementation commit; não tenta registrar
seu próprio hash no conteúdo. A verificação do SHA documental publicado é reportada
separadamente ao final da sessão. Nenhuma alteração de código ou artefato científico
acompanha esse registro. As contagens de validação local acima referem-se ao incremento
S15; CI VERIFIED não altera NOT CREATED/NOT PERFORMED dos estados científicos.

## Aquisição histórica — S16

Baseline real antes das alterações: main limpo, igual a origin/main em
`3fb83e6421134e1a870bb38f936a32a2bfa99b50`; implementação S15
`8863df4537d9ec7f54ae6de0f659035148ef9696`. `git log/status/branch` conferidos;
Quality documental [36761349113](https://github.com/FernandoGT3/ARIES/actions/runs/36761349113)
consultado no SHA exato: completed/success. Baseline local: 458 testes + 82 subtestes.
S15/ADR-023, quotas, ARIE/1/ARIP/1, Raw/Prepared, NFC, baseline/evaluator v2 preservados.
[Estratégia versionada antes da rede](historical-acquisition-v1.md),
[ADR-024](15-decisions.md#adr-024--pool-histórico-governado-e-reposição-pré-anotação).

### Comandos e contratos operacionais

Com venv/PYTHONPATH e NCBI_EMAIL no ambiente (contato autorizado, não gravado em
config/logs/Git), o comando real executado foi:

```sh
PYTHONPATH=src .venv/bin/python -m aries historical acquire \
  --strategy config/historical-acquisition-v1.json \
  --sampling-plan config/calibration-selection-v1.json \
  --database data/s16-raw.sqlite3 \
  --prepared-database data/s16-prepared.sqlite3 \
  --output-directory data/s16-pool-v1 \
  --pool-version historical-pool-v1 --provenance human --allow-network

PYTHONPATH=src .venv/bin/python -m aries historical inspect \
  --directory data/s16-pool-v1

PYTHONPATH=src .venv/bin/python -m aries historical select \
  --directory data/s16-pool-v1 \
  --plan config/calibration-selection-v1.json \
  --output-directory data/s16-selection-v1
```

Acquire retornou 0 (requisições limitadas concluídas); inspect 0 (integridade);
select **1 com NOT_CREATED**, resultado esperado do déficit, sem criar manifesto
ou pacotes A/B. Sucesso de transporte não implica cobertura/elegibilidade científica.
Não sobrescrever: nova execução precisa de diretório/pool_version novos. Reutilizar
bancos conserva identidades/snapshots; repetir consultas ao índice vivo pode mudar
conteúdo/IDs. Reproduzir seleção/inspeção dos artefatos preservados é offline.

Acquire exige `--allow-network`, paths/versão/proveniência explícitos; `human` significa
universo real destinado a anotação, não anotação já realizada. `--permissions` opcional
recebe lista JSON privada de ContentPermission; todos os campos do
[contrato](09-data-model.md#pool-histórico--s16) são explícitos, checked_at ISO com
fuso ou null. Ausência da lista → todos desconhecidos. Grant futuro deve ser documentado
pelo curador para source/external_id/observed_sha256 exatos, nunca fabricado. Resposta
alterada não recebe autorização de hash antigo. Nova aquisição autorizada gera
snapshot novo, sem editar projeção anterior. Redistribuição/publicação textual exige
também permissão/atribuição S15; packages reference_only não dão acesso ao texto.

Diretório de saída 0700, JSON 0600: strategy/software antes da rede; acquisition,
raw, prepared, pool, coverage, known-groups ao final. Nenhum payload XML é persistido.
Permissões desconhecidas omitem título/corpo/metadata textual antes de RawRepository.
Software snapshot registra hashes de src/**/*.py e config/**/*.json, SHA-base e dirty;
recibo inclui versões de parser/preparação. Falhas previstas preservam recibo parcial
com códigos/tentativas. Interrupção abrupta do processo pode deixar só bancos/arquivos
iniciais; não há atomicidade distribuída ou retomada automática. CLI sanitiza erros,
sem dump de conteúdo/contato. Bancos devem ser distintos; pais precisam existir.

### Execução real e cobertura objetiva

Instantes: 2026-10-01T00:33:15.471401+00:00 a 00:34:32.340134+00:00,
correspondentes a 30/09/2026 21:33–21:34 America/Sao_Paulo.
Execution ID: `d76fcd6a-cd02-4284-91f5-c3a28876737d`.
Status técnico BOUNDED_ACQUISITION_COMPLETED; **scope_status PARTIAL**.
80 ESearch, 5 lotes EFetch, 1 feed RSS; 85 tentativas HTTP PubMed de orçamento 90,
1 RSS, zero retries/erros. Cada consulta PubMed capturou 100 IDs; totais de fonte
entre 1.714 e 381.844, zero warnings. Totais de queries se sobrepõem e não constituem
contagem de universo único. Frames/IDs/queries/traduções/payload hashes estão no recibo privado.

| Contagem | PubMed | ECDC | Total |
| --- | --- | --- | --- |
| Ocorrências de IDs observados | 8.000 | 10 | 8.010 |
| Documentos adquiridos únicos | 240 | 10 | 250 |
| Elegíveis | 0 | 0 | 0 |
| Inelegíveis | 240 | 10 | 250 |
| Storage sem autorização registrada | 240 | 10 | 250 |
| Annotation display sem autorização registrada | 240 | 10 | 250 |
| Publicação fora da janela | 134 | 4 | 138 |
| Publicação ausente/não interpretável | 3 | 0 | 3 |
| Idioma declarado fora do recorte | 5 | 0 | 5 |

Motivos se sobrepõem; não somá-los como documentos. 108 passam fonte/idioma/data,
mas continuam bloqueados pelos direitos. Idiomas: eng=235, en=10, fre=4, por=1.
Texto de corpo observado na fonte: 245; corpo/título armazenados: 0;
reference_only=250; direitos de anotação confirmados=0. Zero hits duplicados entre
IDs selecionados; inventário de grouping contém 250 componentes unitários. Isso
não comprova ausência de republicações semânticas/textuais: texto não foi retido e
não foi feita curadoria de famílias/eventos. Não houve merge cross-source.

ECDC: 3 itens julho, 3 agosto, 4 setembro/2026 (28/07 a 28/09); 6 temporalmente
no recorte. Não cobre toda a janela e só fornece random_source, sem outros estratos.
Datas PubMed foram preservadas, inclusive futuras; filtro remoto DP/idioma não é
prova de metadata canônica no recorte. Não houve substituição por collected_at.
Datas parciais multimensais são contadas separadamente, não atribuídas a mês inventado.

| Publicação canônica preservada | Quantidade |
| --- | --- |
| 2025-06 | 1 |
| 2025-07 | 1 |
| 2025-08 | 2 |
| 2025-09 | 5 |
| 2025-10 | 1 |
| 2025-11 | 3 |
| 2025-12 | 17 |
| 2026-01 | 2 |
| 2026-02 | 12 |
| 2026-03 | 3 |
| 2026-04 | 15 |
| 2026-05 | 2 |
| 2026-06 | 12 |
| 2026-07 | 10 |
| 2026-08 | 13 |
| 2026-09 | 28 |
| 2026-10 | 20 |
| 2026-11 | 12 |
| 2026-12 | 55 |
| 2027-01 | 6 |
| 2027-02 | 9 |
| 2027-03 | 1 |
| 2027-04 | 1 |
| partial-multiple-months | 16 |
| unknown | 3 |

### Fingerprints e seleção real

| Artefato / vínculo | SHA-256 |
| --- | --- |
| HistoricalCandidatePool | 0755e8ddaedc6ef00fd1c8a3f3eb33f92565bcc19ebd1f03edbf3fdc5ed16183 |
| Estratégia de aquisição | 54817e4ff3d3e781920347455fc2dc976587a77cbed2d0db238c0cac0a04d2c3 |
| Snapshot de código/configuração na execução | 514d39b9bbe467511d7981b824dd82505ae1fd64ef7e4b7e64cfe2a856b0642b |
| Pool de candidatos calculado pelo sampler S15 | 24a346c4bf0227f4bff3cac3749538f4c5cdb1c85a5e22fb04741fbef38d7890 |
| Plano de seleção S15 | 7016ec57a72f97a0bfa46a757563bf0ea4234a17845853eca71e40eef3eedb61 |

Software na aquisição: HEAD-base 3fb83e6 com **dirty=true**, novas fontes S16 locais.
Não afirmar execução do código S15 puro. Manifesto de hashes de cada .py/.json em
software.json identifica exatamente a árvore usada; conferência posterior confirmou
igualdade com código/config do incremento antes do commit. Arquivos documentais e
testes não integram esse hash de runtime. Conteúdo real/IDs individuais não entra no
Git; este registro contém apenas auditoria agregada e fingerprints.

`historical inspect` revalidou todas as referências/rights/hashes; seleção repetida
pela API, mesma seed/plano e pool invertido, produziu diagnóstico idêntico. SQLite
PRAGMA integrity_check=ok, user_version=1 em ambos. Nenhuma chamada de rede foi
necessária para essas verificações. Replay/idempotência de aquisição foi testado
offline com transporte sintético, não por nova coleta real.

Seleção `calibration-sampler-v1.1`: requested_count=60, effective_count=0,
CALIBRATION SET = NOT CREATED. Déficits PubMed 13/11/9/3 e ECDC 8/7/6/3;
sem relaxar quotas, preencher com fixtures ou atribuir labels. O diagnóstico S15
reporta primeiro motivo (108 rights, 137 publication, 5 language); coverage acima
reporta **todos** os motivos, portanto essas contagens têm denominadores diferentes.
`data/s16-selection-v1/selection.json` é o único artefato produzido pela seleção.
Nenhum candidato/pacote, resposta humana, consensus, agreement, split ou experimento.

Reposição é API prospectiva testada offline; política/argumentos no
[protocolo](classification-annotation-protocol-v1.md#reposição-prospectiva--s16).
Guia READY FOR CALIBRATION / NOT FROZEN; P4-01 PARTIALLY IMPLEMENTED; P5 NOT STARTED.

### Validação local S16

| Comando / verificação | Resultado |
| --- | --- |
| .venv/bin/ruff check | PASSED |
| .venv/bin/ruff format --check | PASSED, 103 arquivos |
| .venv/bin/mypy | PASSED, 40 módulos |
| PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q | **481 passed, 82 subtests passed**; 23 novos casos S16 |
| .venv/bin/python -m compileall -q src tests scripts | PASSED |
| .venv/bin/python scripts/check_links.py | PASSED, 408 links/âncoras, 0 problemas |
| git diff --check | PASSED |
| historical inspect / select reais | Integridade OK; déficit 0 de 60, exit 1 esperado |
| SQLite integrity_check / user_version | ok / 1 nos dois bancos |

Suíte inclui unittest herdado e continua bloqueando rede. 23 novos casos de engenharia
S16, incluindo ramo de sucesso da CLI com 60 candidatos **sintéticos**, duas saídas
cegas idênticas em itens e ausência de metadados privados. Isso não cria corpus real.
A primeira rodada completa foi 480 testes + 82 subtestes; acrescentado depois o teste
integrado desse ramo positivo, executando novamente a suíte antes do commit.

Comparação com 3fb83e6: sem diff em classification/, preprocessing/, persistence/,
contracts.py, fixtures anteriores, requirements, pyproject.toml, workflow Quality
ou config/calibration-selection-v1.json. Nenhum modelo/dependência nova, dado real
versionado ou execução de anotação/agreement/avaliação. No commit de implementação, o CI ainda estava PENDING;
a consulta remota posterior abaixo confirmou o resultado no SHA publicado.

### Evidência remota S16 — VERIFIED

Implementação: `cc3ba02f6ed6dc1b3141d7b206102a934cea77e0`,
`feat: acquire governed historical candidate pools`, publicada em origin/main.
Quality [run 36798223373](https://github.com/FernandoGT3/ARIES/actions/runs/36798223373):
headSha exato, status completed, conclusion success; criado em
2026-10-01T00:51:06Z, atualizado em 00:51:28Z. Job quality 110166454938,
00:51:09Z–00:51:27Z; Ruff check/format, mypy, pytest, compileall, links e diff check
todos success. `gh run list` e `gh run view` consultados após conclusão.

Hash de src/config no commit corresponde integralmente ao software.json capturado
na aquisição real anterior ao commit; nenhuma nova aquisição foi feita para registrar
o SHA. Pool/acquisition mantêm HEAD-base e dirty originais, sem reescrever evidência.

Este registro e a atualização de README/AGENTS/CHANGELOG integram um commit posterior
**exclusivamente documental**, `docs: record verified S16 acquisition CI`, filho de
cc3ba02. O próprio SHA documental e seu CI serão verificados/reportados separadamente
ao fechar a sessão, sem tentar embutir seu hash no próprio conteúdo. CI VERIFIED
não altera pool PARTIAL, calibração/pacotes NOT CREATED ou ciência NOT PERFORMED.

## Reauditoria de elegibilidade — S17

Estado e método canônicos em [eligibility-reaudit-v1.md](eligibility-reaudit-v1.md),
[ADR-025](15-decisions.md#adr-025--evidência-temporal-direitos-e-quatro-populações).
Este incremento audita P4-01B; P4-01 continua PARTIALLY IMPLEMENTED e P5 NOT STARTED.
Guia READY FOR CALIBRATION / NOT FROZEN. Calibração/pacotes NOT CREATED;
anotação/avaliação NOT PERFORMED; agreement NOT CALCULATED.

### Baseline e linhagem S16 verificados nesta sessão

Árvore inicial limpa, main em `df5118b3d55e1dfb7ed3af68d0b4c3609f433d64`.
Implementação S15 `8863df4537d9ec7f54ae6de0f659035148ef9696`, registro final S15
`3fb83e6421134e1a870bb38f936a32a2bfa99b50`. Implementação S16
`cc3ba02f6ed6dc1b3141d7b206102a934cea77e0`, registro final S16 `df5118b…`.
Quality [36798223373](https://github.com/FernandoGT3/ARIES/actions/runs/36798223373)
e [36856817807](https://github.com/FernandoGT3/ARIES/actions/runs/36856817807)
reconsultados: completed/success nos respectivos SHAs exatos.

S16 executou sobre base `3fb83e6` dirty; **todos os hashes src/config do recibo
coincidem com cc3ba02**, árvore
`514d39b9bbe467511d7981b824dd82505ae1fd64ef7e4b7e64cfe2a856b0642b`.
Não atribuir a execução ao commit documental posterior. Pool S16 validado:
`0755e8ddaedc6ef00fd1c8a3f3eb33f92565bcc19ebd1f03edbf3fdc5ed16183`;
250 raw/prepared, bancos integrity_check=ok, ARIE/1 e ARIP/1.
Baseline local: **481 testes + 82 subtestes** passaram antes das alterações.

### Comandos reais e reprodução

Runtime/dependências anteriores preservados. `NCBI_EMAIL` é obrigatório somente na
fase PubMed e deve estar no ambiente com contato autorizado; não escrever endereço
pessoal em código, arquivo versionado, recibo ou log. Identificação é enviada à NCBI.
Execução real requer `--allow-network`; report é estritamente offline. Saídas novas,
sem sobrescrita; trocar o nome da pasta/arquivo numa nova execução.

```bash
PYTHONPATH=src .venv/bin/python -m aries.reaudit pubmed \
  --base data/s16-pool-v1 --output data/s17-pubmed-v4 --allow-network
PYTHONPATH=src .venv/bin/python -m aries.reaudit ecdc \
  --base data/s16-pool-v1 --output data/s17-ecdc-v4 --allow-network
PYTHONPATH=src .venv/bin/python -m aries.reaudit report \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 \
  --output data/s17-funnel-v3.json
```

`pubmed`: cinco ESearch de confirmação dp + cinco EFetch PubMed + cinco EFetch PMC
para os 103 PMCID vinculados; respostas integrais transitórias, direitos conferidos
antes de persistir texto. Sem grant, salva projeção de referência. A presença de
PMCID e o retorno EFetch não são tratados como licença. `ecdc`: robots/termos,
Search, Newsroom e páginas individuais; filtros ignorados encerram Search. O resumo
editorial, quando permitido, é o artefato textual exato, sem imagens/corpo/anexos.
Execução ECDC gera diagnóstico parcial mesmo quando os itens disponíveis são
processados: limitação histórica não se transforma em zero eventos.

Artefatos finais privados: index.json, software.json, execution.json,
receipts/receipt-NNNN.json, items/SHA.json, raw.sqlite3 e prepared.sqlite3; funil
separado. JSON 0600, diretórios 0700, todos sob data/ ignorado. `ExecutionRecord`
conta itens de auditoria criados, não novas identidades científicas. Reuso de raw
inalterado mantém sua identidade/versão/instante original; execução da reauditoria
tem timestamp próprio. Texto novo autorizado gera nova versão raw e derivado exato.

Para replay, os artefatos privados S16/S17 precisam estar disponíveis no ambiente
autorizado; não fazem parte do clone público. O comando report revalida o pool de
origem, hashes/lineage/permissões/datas/recibos e escreve saída nova determinística.
Reconsulta remota futura pode divergir por atualização da fonte. Os testes offline
reproduzem contratos/falhas com amostras sintéticas sem esses dados reais.

Tentativas intermediárias `s17-pubmed-v1` (OAI: 100 falhas de parsing, três vínculos
não consultados pelo orçamento), v2/v3, `s17-ecdc-v1` (guarda de URI da licença),
v2/v3 e funis anteriores ficam preservados localmente como histórico de depuração.
**Não usar suas permissões como pool vigente.** Testes identificaram e corrigiram
a separação CC BY/CC BY-NC antes da execução final. Não houve export, seleção ou
anotação de qualquer uma dessas tentativas. OAI não foi retomado em alto volume;
EFetch PMC em lote, interface oficialmente suportada, reduziu a fase a cinco pedidos.

### Verificações S17

```bash
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
.venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

Nenhuma execução de `historical select`, `annotation export`, classifier, evaluator,
agreement ou freeze com dados reais. `config/calibration-selection-v1.json`, sampler,
baseline e evaluator v2 permanecem byte a byte. Wilson relevance-ci-v1 foi documentado
como decisão aceita; não existe métrica/IC científico novo. Resultados de checks,
fingerprints finais e publicação são registrados abaixo após verificação.

### Evidências finais locais S17

Execução vigente PubMed: 2026-10-01T17:05:45.998158Z–17:06:19.711117Z,
240 itens, 15 chamadas HTTP, SUCCEEDED. ECDC:
2026-10-01T17:05:47.101899Z–17:06:14.083452Z, 11 itens, 15 GET;
FAILED_TERMINAL / PARTIAL_SOURCE_AUDIT registra as duas limitações de cobertura
(Search não aplicou filtros; Newsroom aponta ao mesmo Search), preservando os itens
processados. Não confundir esse estado parcial com falha de todos os documentos.

As duas execuções capturaram HEAD-base `df5118b3d55e1dfb7ed3af68d0b4c3609f433d64`,
dirty=true. Todos os hashes src/config de software.json coincidem com os arquivos
finais verificados; o vínculo ao commit de implementação será conferido após criá-lo,
sem reescrever os recibos. Árvore de software:
`301870490957ac35fb5d58b7c2c3c9060fc5279bbbf92da7ff4d3aa0726fa07c`.

| Artefato final local ignorado | SHA-256 do arquivo |
| --- | --- |
| data/s17-pubmed-v4/index.json | 0f189956bf2906cf76e434d3d273500a8872793dd4d4f452577121240a5279e0 |
| data/s17-ecdc-v4/index.json | 26a33778c50a77c924ec3155814660d304ab4b6a87bb7a31587bd4151e44c4e8 |
| software.json, idêntico nas duas execuções | 2791da0765437c92ab20339931efcfeb185786c7ab383fdbdb7f7d29de61e49a |
| data/s17-pubmed-v4/execution.json | 5acdcb691bcc7a5b1b822c0ef9668e1b43810b56fa8a1a0a8af0af4fbcc12412 |
| data/s17-ecdc-v4/execution.json | e0ff60bbdbe3aeb9f4f2cf38ab0b69a3e170e3985322d1e521a805767a3f5d86 |
| data/s17-funnel-v3.json | 2401bf6a6d8fb27e6634e6ea8ec898a35e1c5f0f6956418e56f44eea20781b79 |

Hashes canônicos independentes do formato de arquivo:

- Conjunto de itens: `cb80b56363aab1e1ad7462f565ec365c7b937d310306b36117b3301ad9728376`.
- Recibos PubMed: `bb0b79b54acfbf578940eba7a51b02333eeb4a67a4c6984b4082d5e30fd94769`.
- Recibos ECDC: `7f545b6d1e9339ad72605a2b7b2ab61a0993909ea12ed133b8ca163af12c2ea4`.
- Plano preservado: `7016ec57a72f97a0bfa46a757563bf0ea4234a17845853eca71e40eef3eedb61`.

Os quatro bancos finais passaram em PRAGMA integrity_check; user_version=1,
application_id ARIE/ARIP conforme o tipo. O report revalidou todos os 251 snapshots
com lineage e evidências; resultado 27 elegíveis, 224 excluídos únicos e 452 razões
sobrepostas. Sem seleção/pacote N=60. Dados reais permanecem ignorados.

| Verificação executada | Resultado |
| --- | --- |
| Ruff check / format --check | PASSED / 114 arquivos formatados |
| mypy | PASSED, 49 arquivos fonte |
| pytest -q, suíte completa | **509 passed, 82 subtests passed** |
| compileall src tests scripts | PASSED |
| check_links.py | PASSED, 453 links/âncoras; zero problemas |
| git diff --check | PASSED |
| Comparação dos componentes preservados com HEAD-base | Nenhum diff em classification, preprocessing, persistence, contracts, configs JSON, dependências e CI |

São 28 novos casos S17, incluindo semântica dp, direitos por artefato/licença,
permissão interna CC BY-NC sem redistribuição genérica, escopo ECDC, recibos/replay,
paginação/deduplicação ECDC, rejeição de labels/predições, timeout, limites de HTTP
e interrupção de chamadas NCBI após bloqueio PMC. Testes inteiramente
offline, sem gold científico. Publicação/CI S17 permanecem PENDING neste commit;
somente o registro remoto posterior poderá declarar VERIFIED.

### Evidência remota S17 — VERIFIED

Implementação: `5a3d00aabb99b5ba63210b0c9402b5b0801ecde6`,
`feat: recover eligible historical classification pool`, publicada em origin/main.
Quality [run 36931168715](https://github.com/FernandoGT3/ARIES/actions/runs/36931168715):
headSha exato, status completed, conclusion success. Criado em
2026-10-01T21:49:11Z, atualizado em 21:49:37Z; job quality 110600467601,
21:49:14Z–21:49:36Z. Ruff check/format, mypy, pytest, compileall, links e diff check
todos success. Resultado consultado com gh run list, gh run watch --exit-status e
gh run view após a conclusão; o estado PENDING acima descreve o instante do commit.

Conferidos via git show os **51 arquivos Python/JSON de src/config** registrados
em cada software.json final: todos os SHA-256 correspondem à implementação
5a3d00a, sem divergência. Execuções continuam registrando HEAD-base df5118b e
dirty=true, preservando a evidência original; não foram reescritas ou atribuídas
ao commit documental posterior. A árvore de software e os artefatos finais acima
permanecem os mesmos. O CI não acessa esses dados privados: usa fixtures sintéticas.

Este registro, README, AGENTS e CHANGELOG compõem o commit posterior exclusivamente
documental `docs: record verified S17 reaudit CI`, filho de 5a3d00a. Seu próprio SHA
final e Quality serão verificados e informados separadamente ao fechar a sessão,
sem tentar embutir o hash de um commit em seu próprio conteúdo. CI VERIFIED confirma
engenharia; pool PARTIAL, N=60 NOT CREATED e ciência NOT PERFORMED permanecem.

## Expansão governada — S18

Continuação direta de S17, baseline `7b08fbb40dabb690596ede8451da12f2c3ec43c6`
(implementação S17 `5a3d00aabb99b5ba63210b0c9402b5b0801ecde6`). Auditoria inicial:
working tree limpo, 509 testes + 82 subtestes passando e funil S17 reproduzido
exatamente a partir dos arquivos. Leitura da documentação/contratos precedeu mudanças.
[ADR-026](15-decisions.md#adr-026--política-por-fonte-e-entrada-auditada-do-sampler)
e [método S18](governed-expansion-v1.md) definem direitos/expansão/adapter.

### Comandos e reprodução

Runtime Python 3.12, sem dependência nova. Venv e setup continuam os desta página.
Todos os diretórios/arquivos de saída devem ser novos; criação exclusiva evita
sobrescrever evidência. Os dados privados S16/S17 são pré-requisitos para este replay.
Não estão no Git; um checkout isolado pode executar os testes sintéticos offline.

```bash
# Planejamento offline; nenhum texto ou label influencia a escolha.
PYTHONPATH=src .venv/bin/python -m aries.expansion plan \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 \
  --output data/s18-expansion-plan-v1.json

# Rede opt-in; NCBI_EMAIL deve estar previamente definido apenas no ambiente.
PYTHONPATH=src .venv/bin/python -m aries.expansion pubmed \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 \
  --expansion-plan data/s18-expansion-plan-v1.json \
  --output data/s18-pubmed-v1 --allow-network

# Diagnóstico offline, sem selecionar N=60 nem criar pacotes.
PYTHONPATH=src .venv/bin/python -m aries.expansion report \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --output data/s18-report-v1
```

Defaults: `--config config/historical-expansion-v1.json` e
`--selection-plan config/calibration-selection-v1.json`. Para repetir o diagnóstico,
usar novo diretório, por exemplo `data/s18-replay-v1`; não refazer a aquisição para
replay. `validate_audited_input(payload, base, audits, selection_plan)` recompõe e
valida o índice da vista. API de seleção v3 existe para checkpoint futuro e foi
exercitada exclusivamente com fixtures. Nenhum comando de seleção na CLI S18.

### Execução real e quatro populações

PubMed executado em **2026-10-01 23:57:20–23:58:32 UTC**: 415/415 novas identidades
materializadas em 27 requests, 18 recibos (9 PubMed dp+fetch e 9 PMC), zero falhas
registradas. Prefixo 3→10 nos estratos deficitários: 138 amr_enriched, 139
hard_negative e 138 boundary; random_source não ampliado. Todas já pertenciam ao
universo descoberto S16. Nenhum override manual nem classifier executado.

Direitos novos: 40 artefatos autorizados internamente, dos quais 29 CC-BY-4.0 e
11 CC-BY-NC-4.0. Restantes: 246 sem PMCID, 69 sem licença suportada e 60 com licença
conhecida mas artefato incompatível. Esses 375 permanecem somente referência.
Corpus continua título/abstract; nenhum full text PMC persistido.

| População | S17 | S18 | PubMed S18 | ECDC S18 |
| --- | ---: | ---: | ---: | ---: |
| Discovered occurrences | 8.016 | 8.016 | 8.000 | 16 |
| Discovered unique identities | 7.269 | 7.269 | 7.258 | 11 |
| Materialized | 251 | 666 | 655 | 11 |
| Eligible | 27 | 67 | 62 | 5 |
| Calibration selected | 0 | 0 | 0 | 0 |

599 excluídos únicos; 1.204 ocorrências de motivos (596 storage, 596 display/annotation,
7 idioma, 5 período ECDC), que não devem ser confundidas com documentos. 70 artefatos
possuem direitos internos (62 PubMed/8 ECDC), mas três ECDC autorizados estão fora
do período. 666 componentes conhecidos, sem sobreposição detectada nesta vista;
não é alegação de ausência de dependência semântica desconhecida.

| Fonte / estrato | Elegíveis S18 | Quota S15 | Déficit do sampler |
| --- | ---: | ---: | ---: |
| PubMed / amr_enriched | 22 | 13 | 0 |
| PubMed / hard_negative | 20 | 11 | 0 |
| PubMed / random_source | 10 | 9 | 0 |
| PubMed / boundary | 10 | 3 | 0 |
| ECDC / amr_enriched | 0 | 8 | 8 |
| ECDC / hard_negative | 0 | 7 | 7 |
| ECDC / random_source | 5 | 6 | 1 |
| ECDC / boundary | 0 | 3 | 3 |

Capacidade sob o algoritmo preservado = 41, déficit = 19 (antes 34).
**READY TO SELECT CALIBRATION N=60 = NO**, apesar de 67 elegíveis totais.
O diagnóstico não exporta os 41 IDs: `selected_count=0`; amostra NOT CREATED.

### Investigação ECDC e limite factual

A consulta aos [termos oficiais](https://www.ecdc.europa.eu/en/ecdc-intellectual-property-notices)
pela ferramenta web recebeu **HTTP 429**. O Search oficial foi observado no mesmo
lote inicial, mas filtros/paginação/cobertura histórica não foram revalidados.
Nenhuma chamada posterior ao host nesta sessão; sem troca de transporte/IP/identidade
para contornar o bloqueio. Nenhum mecanismo novo foi aceito como cobertura histórica.

Inspeção offline dos artefatos S17: Search tinha filtros não aplicados; Newsroom não
comprovava arquivo independente, RSS não era histórico, robots não anunciava Sitemap.
Não foram inventadas rotas de archive/sitemap/API. Robots S17 foi verificado às
17:05:48.651925 UTC e tem hash
`8e8cb58d810473a52cce903be5ffb73d948eef981bbd101cffbf8dc2c02fcf4e`;
essa evidência histórica não é apresentada como consulta nova.

`data/s18-ecdc-access-observation.json` registra a observação da ferramenta e o bloqueio.
Não é recibo HTTP bruto: corpo/hash da resposta e instante exato da consulta não
estão disponíveis; `recorded_at` é o instante de registro, `observed_at=null`.
Zero novos ECDC materializados. A falta de acesso não significa inexistência de
conteúdo histórico. Próximo trabalho: retomar mecanismos oficiais quando o acesso
normal permitir, validar filtros/paginação/datas/estratos e manter as quotas S15.

### Evidência, hashes e preservação

296 arquivos S16/S17, incluindo JSONs/bancos/recibos e o funil final S17, foram
fingerprintados antes da rede e permaneceram iguais depois. Comparação privada em
`data/s18-history-before.json`. Dados reais e observações operacionais não são Git.

| Artefato / tipo de hash | SHA-256 |
| --- | --- |
| Plano de expansão / canônico | `b1b0637d238f65756bf48168471ef819f0cec834dbe3538e77a44aed94ec8373` |
| Plano de expansão / bytes do arquivo | `c337cdb063fab9264f0d53dd2795a658d174ddb5b3c937f4142412fad152cb00` |
| Índice aquisição S18 / bytes | `0203e9d4a42fd42f2b3a6a0702ccb52c8f1ab9a2b2a8cab84cc61b1d3e8e9374` |
| Funil S18 / bytes | `76a82bea349013c70026b1ec5ba88ac2e1f2c0337f1c8dcbebe2be2d4c0b6e66` |
| Vista do sampler / canônico | `cd5c5c5aad89f6bb23ad670bcb43c9dde46d574e5ef2d2cd6a6f82547842ce9f` |
| Índice da vista / bytes | `3bc9130e9d73b74e50151e0d8fef17bd814494a694ae8dc1199056070c2e2df5` |
| Conjunto dos itens auditados / canônico | `1e76b70f9043fee5f93e2d2a6e80612841abca1f89b21bb8b53652bc862ba660` |
| Plano S15 preservado / canônico | `7016ec57a72f97a0bfa46a757563bf0ea4234a17845853eca71e40eef3eedb61` |
| src/config executados na aquisição / canônico | `a77619b314fcee63f586f5d798c1cf157ca7be1b1cb7f4a2f8fa19b957d806c5` |
| src/config finais / canônico | `d0ad87e365dc296181f7691633a383b579eba8abf9cfe1ce07bdfe8cbe693113` |

Aquisição ocorreu sobre árvore local S18 dirty, baseada em `7b08fbb`, identificada
por `data/s18-pubmed-v1/software.json`. O único arquivo runtime alterado depois foi
`annotation/review.py`: aceitação de manifest v3 pelo gate existente, sem alterar
fórmulas. `data/s18-final-software.json` registra a árvore final. Não atribuir a execução
a um commit que não existia; não repetir rede por causa desse ajuste alheio à aquisição.

### Verificações locais S18

```bash
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

535 testes + 82 subtestes passaram, incluindo 26 casos novos de direitos/override,
expansão, contagens, replay, temporalidade/lineage, quotas/grupos, manifests históricos,
reposição v3, consumidor de revisão e ausência de seleção pela CLI. Ruff, formatação,
mypy e compileall passaram; links locais e diff foram verificados.
Replay S17 idêntico ao funil salvo; replay S18 idêntico também com a ordem dos
diretórios de auditoria invertida. A vista serializada foi recomposta e validada
com os artefatos privados. Permissões 0700/0600 dos diretórios/JSONs, ignore do Git
e ausência do valor do contato NCBI nos arquivos versionáveis foram conferidos. Rotina sem rede.
As simulações de discriminadores humanos são fixtures em memória, não anotação real.

RawDocument/PreparedDocument/NFC/SQLite, configuração S15, baseline, evaluator v2 e
guia científico preservados. `relevance-ci-v1` DECIDED / PRE-SPECIFIED: Wilson bilateral
95%, alpha=0.05, sem continuidade; recall_relevant primário, x=TP,
n=TP+FN_classified+FN_abstained; gate futuro recall≥0.90 e limite inferior≥0.80.
Erros operacionais implicam avaliação incompleta. Nenhuma fórmula nova aplicada.

Calibration Sample NOT CREATED; guia READY FOR CALIBRATION / NOT FROZEN;
Scientific Annotation/Evaluation NOT PERFORMED; Agreement NOT CALCULATED;
gold/split não criados; P4-01 PARTIALLY IMPLEMENTED; P4-01B infraestrutura IMPLEMENTED
/ Human Study Design DECIDED; P5-01 NOT STARTED. Seleção real exige novo checkpoint
humano após suficiência das células. S18 implementation foi publicada; sua evidência
remota está registrada abaixo sem alterar o status científico.

## Verificação remota do implementation commit — S18

**S18 implementation CI remote = VERIFIED** para o commit
`e671037cdb71e11c52f0482cb12f030597d6e808`. O workflow **Quality** foi executado
por push no GitHub Actions: [run 36946219479](https://github.com/FernandoGT3/ARIES/actions/runs/36946219479),
status **completed**, conclusion **success**, criado em 2026-10-02T00:29:08Z e
finalizado em 2026-10-02T00:29:43Z. O job `quality` executou com sucesso instalação,
Ruff check/format, mypy, pytest, compileall, check_links e diff check.

## Capacidade histórica ECDC — S19

**Veredito final: ECDC_CAPACITY_UNRESOLVED. READY TO SELECT N=60 = NO.**
Execução S19 concluída no alcance de engenharia, com frame PARTIAL e limitação
operacional preservada. [Método](ecdc-historical-capacity-v1.md) e
[ADR-027](15-decisions.md#adr-027--capacidade-histórica-ecdc-e-exaustão-controlada).
Déficit observado não é insuficiência estrutural comprovada da fonte.

### Auditoria e baseline preservado

Início em main/origin/main, árvore limpa, HEAD `66d9f17` (registro documental S18),
implementation S18 `e671037cdb71e11c52f0482cb12f030597d6e808`.
Documentação S15–S18, ADR-023/024/025/026 e consumidores inspecionados antes de editar.
Baseline: **535 testes + 82 subtestes** passaram; funis S17/S18 e vista S18
reproduzidos exatamente, 666 materializados/67 elegíveis, déficit ECDC=19.

**1.673 arquivos privados históricos S16–S18 permaneceram byte a byte iguais**,
incluindo tentativas anteriores e artefatos vigentes; inventário em
`data/s19-investigation-v1/history-before.json`. Não confundir esse inventário amplo
com os 296 arquivos de uma verificação anterior S18. Replays S17/S18 finais intactos.
Quotas, seed, baseline/classifier, evaluator v2, guia, NFC, Raw/Prepared e formatos
ARIE/1/ARIP/1 não foram alterados. Nenhuma rede PubMed nesta sessão.

### Interfaces oficiais observadas e limite de escopo

Investigação inicial: **11 GET / HTTP 200**, de 2026-10-02T11:41:13.574000+00:00 a
11:45:04.664023+00:00. Artefatos privados em `data/s19-investigation-v1`:
recibos HTTP, robots, projeções de links/controles e hashes; sem HTML editorial integral.

| Superfície | Evidência observada | Enumeração histórica independente? |
| --- | --- | --- |
| [Search](https://www.ecdc.europa.eu/en/search) | Formulário/faceta, controles s/items_per_page/date_DESC e Next; AMR e cursor inicialmente aplicados, respostas posteriores inconsistentes | Não demonstrada de modo consistente |
| [Newsroom](https://www.ecdc.europa.eu/en/news-events) | Cinco URLs de notícia no conjunto de links; arquivo aponta ao mesmo Search | Não; nenhuma paginação independente comprovada |
| [AMR](https://www.ecdc.europa.eu/en/antimicrobial-resistance) | Página temática, sem URL de notícia na projeção observada; link One Health descoberto | Não demonstrada |
| [One Health](https://www.ecdc.europa.eu/en/one-health) | Quatro links de notícia, nenhum Next observado | Não demonstra arquivo completo |
| [Sitemap HTML](https://www.ecdc.europa.eu/en/sitemap) | Descoberto no rodapé; 197 URLs únicas incluindo navegação, apenas uma URL de notícia; nenhum Next observado | Não enumera o histórico requerido na projeção recebida |
| [Diretório RSS](https://www.ecdc.europa.eu/en/rss-feeds) | Feed News/Press publicado, sem cursor histórico comprovado | Incremental; não foi rebaixado o feed nesta sessão |

Não se afirma que nenhuma outra interface exista. Não foram inventados sitemap XML,
endpoints privados ou taxonomia. News/Press → ct-news/og:type=News é **proxy operacional
S17**, sustentado para inclusão pelo conjunto de marcadores observado, não equivalência
comprovada de todo o universo editorial. Categoria 1307 também retornou landing/standard.
Esses tipos não foram materializados; sua ambiguidade impede inferir ausência material
de outras notícias. O relatório final explicita **SOURCE_SCOPE_UNVERIFIED**.

### Enumeração, materialização e acesso

Método versionado antes da enumeração: máximo de 300 tentativas, serial, intervalo
mínimo 2 s, timeout 20 s, até 30 páginas/query; filtros, página ativa e Next verificados,
sem parar por quota. Direitos artifact-rights-v2 e govern antes de persistir texto.

- `data/s19-ecdc-v1`: primeira tentativa, seis GET 200; filtros ignorados e categorias
  mistas interromperam os percursos. Zero itens novos. Preservada como diagnóstico.
- `data/s19-ecdc-v2`: configuração `ecdc-listing-v2`; espaços `%20` como nos links
  oficiais, mesmas queries decodificadas. Admite tipos observados na listagem ampla
  e materializa somente o subset operacional ct-news. Não corrigiu a inconsistência
  remota: AMR/boundary falharam na primeira página; hard_negative na página 1;
  random_source na página 2. Cada percurso terminou FILTER_NOT_APPLIED.
- Segunda execução: **45 GET 200**, incluindo dois de preflight, sete de listagens e
  36 de itens. De **2026-10-02T12:42:11.457247+00:00** a
  **12:44:23.303843+00:00** (instantes do frame). Sem retries/erro HTTP, novos 429 ou
  bypass. Total S19: **62 requests / 62 HTTP 200**. O 429 S18 continua histórico válido.

Das sete listagens da segunda execução, **três foram aceitas**, 75 resultados no
conjunto amplo: 66 ocorrências ct-news e nove de outros tipos. As quatro respostas
com filtros ignorados ficam no registro de auditoria e não geram origens admitidas.
As 66 ocorrências são **45 identidades**, com 21 repetições entre/dentro dos frames;
período observado nas listagens aceitas: 2026-05-04–2026-10-01. Não alcançou 2025.
41 URLs candidatas no recorte, cinco já materializadas; **36 novas materializações**.
Nenhuma pendência de materialização entre os candidatos admitidos. Um documento
conhecido no recorte não apareceu no frame geral parcial, outro limite de cobertura.

A verificação offline de **cada um dos 36 itens**, suas origens e respectivos hashes
confirmou vínculo exclusivamente às três listagens VERIFIED, tipo ct-news no registro
listado, recibo da página individual e permissões/temporalidade válidas. Nenhum item
veio das quatro respostas FILTER_NOT_APPLIED. Respostas AMR da investigação inicial
não foram reaproveitadas como frame: a projeção antiga não continha o contrato completo
S19 de controle/paginação. Não selecionar retrospectivamente só as respostas favoráveis.

### Direitos, populações e capacidade

Os 36 novos resumos editoriais receberam permissão por artefato através da política
ECDC S18 (CC-BY-4.0, titularidade/metadata/termos verificados, nenhum override real).
Somente título/abstract editorial; nenhum corpo integral, imagem ou anexo.
ECDC corrente: **47 materializados, 44 com permissões internas, 41 plenamente elegíveis**;
três referências sem storage permitido permanecem reference_only e três dos 44
permitidos estão fora da janela. Redistribuição pública não é gate interno.

| População cumulativa | PubMed | ECDC | Total |
| --- | ---: | ---: | ---: |
| Discovered occurrences | 8.000 | 82 | 8.082 |
| Discovered unique identities | 7.258 | 48 | 7.306 |
| Materialized | 655 | 47 | 702 |
| Eligible | 62 | 41 | 103 |
| Calibration selected | 0 | 0 | 0 |

Descoberta cumulativa = S16/S17 + frame S19 verificado; a investigação de interfaces e
reaquisição de itens não inflacionam a descoberta. Há uma nova identidade descoberta
fora da janela não materializada; descoberta não equivale a corpus. 702 componentes
conhecidos; não é prova de independência semântica desconhecida.

| ECDC / estrato | Elegíveis | Capacidade do sampler / quota | Déficit |
| --- | ---: | ---: | ---: |
| amr_enriched | 0 | 0 / 8 | 8 |
| hard_negative | 19 | 7 / 7 | 0 |
| random_source | 22 | 6 / 6 | 0 |
| boundary | 0 | 0 / 3 | 3 |

PubMed continua sem déficit. Capacidade total do sampler=49, déficit=11;
selected_count=0. A precedência **amr_enriched → hard_negative → random_source → boundary**
permanece. Sobreposição pode absorver matches boundary em células anteriores: zero
nessa célula não comprova ausência de conteúdo One Health. Nesta execução, a própria
query boundary não produziu página validada. Não se alteraram quotas/queries/ordem.

**ECDC_CAPACITY_UNRESOLVED**, porque faltam exaustão e resolução do escopo editorial
amplo. Não emitido SOURCE_CAPACITY_INSUFFICIENT. READY=NO. Calibration Sample/Pacotes
NOT CREATED; Scientific Annotation/Evaluation NOT PERFORMED; Agreement NOT CALCULATED;
guia NOT FROZEN; gold/splits ausentes; relevance-ci-v1 DECIDED/PRE-SPECIFIED, não executado.
P4-01 PARTIALLY IMPLEMENTED; P5-01 NOT STARTED.

### Comandos executados e replay

Runtime stdlib/Python 3.12. `acquire` exige opt-in; não repetir para fazer replay.
Diretórios/arquivos novos, criação exclusiva, JSON 0600 e diretórios 0700. Configuração
sem segredos em [ecdc-capacity-v1.json](../config/ecdc-capacity-v1.json).

```bash
PYTHONPATH=src .venv/bin/python -m aries.ecdc_capacity acquire \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --output data/s19-ecdc-v2 --allow-network

PYTHONPATH=src .venv/bin/python -m aries.ecdc_capacity report \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --run data/s19-ecdc-v2 --output data/s19-capacity-v2.json
```

Para repetir o segundo comando, escolher novo output. Requer artefatos privados,
que não acompanham o clone público. Testes sintéticos funcionam sem eles. Não usar
`historical select` nem `expansion report` como seleção/vista S19: o overlay de origens
é recomposto por `audited_capacity_view`. Snapshot da vista final em
`data/s19-sampler-input-v1.json`; sua serialização não contém textos nem seleção.

A aquisição ocorreu sobre HEAD-base `66d9f17`, dirty=true, identificada pelo snapshot
src/config. Depois, sem nova rede, finalizaram-se o argumento de override da API,
populações no relatório e o guard conservador de escopo editorial. Os recibos/bancos
não foram reescritos. O relatório inicial em cada diretório e
`data/s19-capacity-v1.json` permanecem; **resultado final é data/s19-capacity-v2.json**.
Contagens, vista e veredito são os mesmos; a versão final acrescenta o motivo explícito
SOURCE_SCOPE_UNVERIFIED. Hashes não são assinaturas, e replay de projeções não é
reexecução do parser sobre HTML real (não armazenado).

| Evidência | SHA-256 |
| --- | --- |
| Frame / arquivo | `3e8f95faaa2d7a582a107e550707c50ce9a001c3ead645b18b8ca1e1fd4c31c5` |
| Frame / canônico | `e9104cdb141efb0bf5977b02bee7f32510871318136f7e6a9282de67e959b30b` |
| Índice de aquisição / arquivo | `bd2d5bb6bb4f6ef44bc8602add4737684bc19d245ae6bad6b8b60398b6808ae5` |
| Relatório final / arquivo | `82b547a590d920bcb31a1b9bd3a6f415efb81e35ba83846612a174eab3562500` |
| Vista auditada / canônico | `4e4ab7e4a852d665646e48b5233e37167a9c6300294012498b5bc2acb906d7a8` |
| src/config na aquisição / canônico | `a92f12661c9bd494ca659c315520c336a69e4f9d3bfe647b9a9563b65d9a1ad9` |
| src/config finais / canônico | `306db2d8e3174226d4065feef5a5f02ebcfed1bb0fbf1c8976a9b0ff9929dd75` |

Verificações privadas: `data/s19-verification-v1.json` e v2. Replay final idêntico
inclusive invertendo a ordem dos diretórios de auditoria; S17/S18 também idênticos.
Ambos os novos bancos: integrity_check=ok, foreign_key_check vazio, user_version=1.

### Verificação local e próximo passo

**573 testes + 82 subtestes passaram**, 38 casos S19 sintéticos. Ruff check/format,
mypy (58 arquivos fonte), compileall, links e diff verificados no fechamento.
Sem API paga, modelo ou rede na suíte. Casos incluem três vereditos, paginação,
filtros, tipos ambíguos, datas, duplicatas, direitos/override, bloqueios 401/403/429,
robots, replay, lineage, plano/seed e ausência de seleção/classificação.

Próximo: obter paginação/arquivo oficial consistente e resolver a ambiguidade de
cobertura editorial antes de concluir capacidade. Qualquer revisão metodológica S15
ou seleção real depende de checkpoint humano próprio; não usar os 103 elegíveis
agregados para ignorar déficits por célula. O implementation commit e seu CI remoto
estão registrados abaixo; isso não altera o estado científico.

Auditoria final adicional: `data/s19-provenance-verification-v1.json` liga os hashes
individualizados dos 36 itens aos hashes das três listagens aceitas; quatro listagens
rejeitadas não fornecem origens. 23 arquivos de configuração/contratos/guia/baseline/
preparação/persistência foram comparados com HEAD e permanecem intactos. Snapshot
src/config final confere; 526 links/âncoras locais sem problemas. Nenhum segredo,
contato NCBI ou arquivo de dados real no conjunto candidato ao versionamento.
Working tree: 25 arquivos alterados/novos, zero staged; nenhum commit/push/CI S19.

### Arquivos alterados neste incremento

- Runtime: `src/aries/ecdc_capacity/__init__.py`, `__main__.py`, `listing.py`,
  `workflow.py`; `src/aries/reaudit/http.py` (teto de orçamento explícito).
- Configuração/testes: `config/ecdc-capacity-v1.json`, `tests/test_ecdc_capacity.py`.
- Documentação raiz e módulos: `AGENTS.md`, `ARCHITECTURE.md`, `CHANGELOG.md`,
  `README.md`, `config/README.md`, `src/README.md`.
- Documentação canônica: `docs/01-project-overview.md`, `03-requirements.md`,
  `04-data-sources.md`, `06-data-pipeline.md`, `09-data-model.md`, `10-evaluation.md`,
  `14-roadmap.md`, `15-decisions.md`, `development.md`, `open-questions.md`,
  `traceability.md`, `ecdc-historical-capacity-v1.md`.

Os arquivos privados sob data/ são evidência local ignorada, não parte dos 25 arquivos
versionáveis. O inventário acima não representa staging ou autorização de publicação.

### Verificação remota do implementation commit S19

Implementation commit: `e2c7d4e40b395d309aee8d5db517be75e170c694`.
O workflow **Quality** foi executado nesse SHA exato por push: [run 37046275678](https://github.com/FernandoGT3/ARIES/actions/runs/37046275678),
status **completed**, conclusion **success**, criado em 2026-10-02T18:16:05Z e
finalizado em 2026-10-02T18:16:47Z. O job `quality` concluiu com sucesso instalação,
Ruff check/format, mypy, pytest, compileall, check_links e diff check.

## Viabilidade marginal da calibração — S20

**Decisão prospectiva:** [ADR-028](15-decisions.md#adr-028--margens-de-calibração-e-prova-exata-de-viabilidade).
[Método, contrato e argumento de exatidão](calibration-design-v2.md).
**CALIBRATION_CAPACITY_FEASIBLE; READY_TO_SELECT_N60=YES somente capacidade.**
Calibration Sample=NOT_CREATED, selected_count=0; novo checkpoint humano obrigatório.

### Auditoria, baseline e linhagem

Início limpo em main/origin/main, HEAD `1c14e63cd2c75d062ec9253ffabbcc5781d1dfff`.
Ancestral S19 implementation `e2c7d4e40b395d309aee8d5db517be75e170c694`; depois vieram
`2eb137c` (registro do CI) e `1c14e63` (tabelas documentais). Comparação Git local
confirma src/config inalterados entre implementation e HEAD. Quality 37046275678
VERIFIED foi lido no registro acima, **sem consulta/verificação remota em S20**.
AGENTS/README ainda diziam NOT VERIFIED: corrigidos com base no registro posterior,
sem apagar o estado do fechamento local S19 nem atribuir CI a S20.

ADRs 023–027, arquitetura, protocolo/guia, auditoria temporal/direitos, expansão,
capacidade ECDC, avaliação, roadmap, OQs/rastreabilidade e consumidores inspecionados.
Antes de editar, **573 testes + 82 subtestes passaram**; relatório final S19 e vista
reproduzidos integralmente. Plano S15, seed, precedência, gates e histórico permanecem.
A contradição entre hard constraints S15 e instrução S20 foi resolvida explicitamente
por ADR-028, somente para calibração futura. Nenhuma aquisição ou chamada de rede S20.

Entradas privadas existentes: `data/s16-pool-v1`, `data/s17-pubmed-v4`,
`data/s17-ecdc-v4`, `data/s18-pubmed-v1` e `data/s19-ecdc-v2`. S19 final:
`data/s19-capacity-v2.json`, vista `data/s19-sampler-input-v1.json`. Não usar o relatório
S19 inicial ou entrada sem o overlay como se fossem o baseline final.

### Prova factual sobre o pool existente

As populações S19 permanecem: **702 materializados (655 PubMed/47 ECDC), 103 elegíveis
(62/41), 599 excluídos**. S20 não acrescentou documentos/descobertas; os 36 novos
ECDC pertencem a S19. Descoberta histórica continua 8.082 ocorrências/7.306 identidades.

| Fonte / composição elegível | amr_enriched | hard_negative | random_source | boundary | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| PubMed | 22 | 20 | 10 | 10 | 62 |
| ECDC | 0 | 19 | 22 | 0 | 41 |
| Total elegível | 22 | 39 | 32 | 10 | 103 |
| Margem global requerida | 21 | 18 | 15 | 6 | 60 |

702 componentes conhecidos no pool completo, **103 com elegíveis**, zero componentes
multicélula nesta vista. Máximo permitido: um representante por componente transitivo,
inclusive pontes via inelegíveis. Nenhum novo agrupamento semântico presumido.
Não se conclui independência desconhecida pela ausência de vínculos registrados.

`calibration-margin-feasibility-v1` / `component-cell-mask-v1` encontrou solução
exata em **um estado**: nesta instância os componentes de uma célula admitem resolução
pelos intervalos inteiros. Testes separados verificam busca em componentes multicélula.
A matriz abaixo é somente **testemunho agregado**, nunca novas quotas nem membership:

| Fonte / testemunho de existência | amr_enriched | hard_negative | random_source | boundary | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| PubMed | 21 | 9 | 0 | 6 | 36 |
| ECDC | 0 | 9 | 15 | 0 | 24 |
| Total | 21 | 18 | 15 | 6 | 60 |

As duas famílias de margens foram verificadas simultaneamente. Nenhum ID de
representante foi escolhido/persistido pelo solver; ele manipula apenas opções
categóricas/componentes e contagens. Nada chama select/export/classifier.

**S19 permanece ECDC_CAPACITY_UNRESOLVED**, capacidade greedy histórica=49,
déficit ECDC=11 (8 AMR+3 boundary), READY histórico=NO. Filtros/cursor e proxy
ct-news/og:type=News continuam limitando exaustão/escopo. A prova S20 não reclassifica
a fonte como SUFFICIENT/INSUFFICIENT. Precedência random_source antes de boundary
permanece; zero boundary não demonstra ausência de conteúdo One Health.

### Reprodução offline

Na raiz, com o ambiente instalado e os artefatos privados disponíveis:

```sh
PYTHONPATH=src .venv/bin/python -m aries.calibration_capacity \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --run data/s19-ecdc-v2 \
  --design config/calibration-design-v2.json \
  --historical-plan config/calibration-selection-v1.json \
  --output data/s20-feasibility-v1.json
```

Executado com exit 0; saída privada `data/s20-feasibility-v1.json`, criação exclusiva
0600. Para repetir, fornecer output novo, ou comparar em memória pela API report.
Sem --allow-network, select ou export. Ausência/corrupção de entrada ou erro de execução
→ exit 1/status=incomplete/feasible=null/READY=UNKNOWN, não INFEASIBLE. Arquivo parcial
por falha de disco permanece para inspeção, conforme write_artifact existente.
Clones sem os artefatos privados executam a suíte sintética, não reproduzem o pool real.

### Estado científico e próximo checkpoint

Guia/protocolo READY FOR CALIBRATION / NOT FROZEN. Calibration Sample e pacotes
NOT_CREATED, selected_count=0. Scientific Annotation/Evaluation NOT_PERFORMED;
Agreement NOT_CALCULATED; gold/splits/freeze ausentes. relevance-ci-v1 DECIDED /
PRE-SPECIFIED, apenas documental e sem IC real. P4-01 PARTIALLY IMPLEMENTED,
P5-01 NOT STARTED. Sem alteração de Raw/Prepared/NFC/SQLite, classifier/evaluator,
seed/ranking/precedência, direitos, dependências ou tecnologias futuras.

Próxima ação: checkpoint humano sobre o relatório e implementação/execução de seleção
compatível com v2, preservando ranking e gates, em tarefa separada. A API select
histórica ainda aplica quotas antigas; não usá-la como se implementasse o desenho novo.
Capacidade provada não cria amostra, não aprova anotação e não resolve representatividade,
viés de cobertura/direitos ou relações desconhecidas. Pior caso do solver é exponencial
em componentes multicélula, sem limite arbitrário convertido em inviabilidade.

S20 implementation foi publicada; sua verificação remota está registrada abaixo.

### CI remoto do implementation commit S20

Implementation commit: `b10ea438d0500bd06a477cfe9d63e51e2114d6a8`.
O workflow **Quality** foi executado nesse `headSha` exato por push: [run 37125843017](https://github.com/FernandoGT3/ARIES/actions/runs/37125843017),
status **completed**, conclusion **success**, criado em 2026-10-03T13:20:30Z e
finalizado em 2026-10-03T13:21:07Z. O job `quality` concluiu com sucesso instalação,
Ruff check/format, mypy, pytest, compileall, check_links e diff check.
Essa evidência é de engenharia; não transforma a prova de capacidade em seleção,
anotação, avaliação científica ou mudança do estado histórico S19.

### Checks locais, hashes e preservação

Comandos efetivamente executados no fechamento:

```sh
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
.venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

**600 testes + 82 subtestes passaram** (27 casos novos S20). Ruff check PASSED;
format: 132 arquivos; mypy: 61 fontes, sem problemas; compileall e diff check PASSED.
563 links/âncoras locais, zero problemas. Os testes S20 confrontam o solver com
**1.080 instâncias enumeradas exaustivamente** (pares de opções × margens) e mais
160 instâncias pequenas de seed fixa com oráculo independente; também cobrem
contraexemplo ao greedy, grupos via inelegível, permutação, gates/corrupção e
nenhuma seleção/export/classificação. Tudo SYNTHETIC / ENGINEERING ONLY, rede bloqueada.

Replays S17/S18/S19 **idênticos** aos artefatos finais; S20 repetido invertendo os
diretórios de auditoria foi **idêntico byte a byte**. Rede bloqueada explicitamente
nessa verificação. Dez bancos vigentes, abertos somente para leitura:
integrity_check=ok, foreign_key_check vazio, user_version=1. Nenhum snapshot alterado.

Inventário prévio: **1.824 arquivos preexistentes sob data/**, incluindo data/README.md,
comparados byte a byte, sem alterações. **91 arquivos históricos versionados de
runtime/configuração/testes (.py/.json)** iguais a HEAD; código S15–S19 e fixtures
não foram reescritos. Novos artefatos privados, confirmados ignorados pelo Git:
`data/s20-feasibility-v1.json`, `data/s20-history-before-v1.json`,
`data/s20-software-v1.json` e `data/s20-verification-v1.json`. Nenhum manifesto,
pacote A/B, ID de amostra ou resposta humana gerado. Zero arquivos staged.

| Evidência S20 | SHA-256 |
| --- | --- |
| Vista auditada S19 / canônico | `4e4ab7e4a852d665646e48b5233e37167a9c6300294012498b5bc2acb906d7a8` |
| Desenho v2 / canônico | `547795c524f5b6fc255bd7ebb4987137e7b43082052634f72e36e4905a030d8a` |
| Plano S15 / canônico | `7016ec57a72f97a0bfa46a757563bf0ea4234a17845853eca71e40eef3eedb61` |
| Relatório S19 final / arquivo, preservado | `82b547a590d920bcb31a1b9bd3a6f415efb81e35ba83846612a174eab3562500` |
| Relatório S20 / arquivo | `65f9753f1558628075b0f7dbf8d1a3b704196dd0e6685fb2f6a78c87915d0e1e` |
| src/config S20 / canônico | `3197deb3b4fb4889ff4c2f65ad5855fc70e21c09cba43c8f6e14b3d7d3104f6b` |

Software identificado por HEAD-base `1c14e63`, dirty=true, mapa e hash src/config;
isso não representa commit de implementação S20. Hashes detectam mudanças, não
substituem a evidência nem autenticam suas declarações. Todos os resultados de
aquisição continuam atribuídos a S17–S19; S20 é decisão/prova sobre esses artefatos.

### Arquivos alterados S20

25 arquivos versionáveis, sem staging/publicação:

- Novos: `src/aries/calibration_capacity/__init__.py`, `solver.py`, `__main__.py`,
  `config/calibration-design-v2.json`, `tests/test_calibration_capacity.py` e
  `docs/calibration-design-v2.md`.
- Documentação raiz/módulos: `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `CHANGELOG.md`,
  `src/README.md`, `config/README.md`, `tests/README.md`.
- Documentos: `docs/01-project-overview.md`, `03-requirements.md`, `06-data-pipeline.md`,
  `09-data-model.md`, `10-evaluation.md`, `14-roadmap.md`, `15-decisions.md`,
  `classification-annotation-protocol-v1.md`, `ecdc-historical-capacity-v1.md`,
  `open-questions.md`, `traceability.md`, `development.md`.

Os arquivos privados de evidência não integram esses 25. Guia de labels, evaluator,
contratos, configurações históricas e suas implementações permaneceram intactos.

## Seleção determinística da calibração — S21

**Calibration Sample = CREATED / VERIFIED LOCALLY; selected_count=60.**
[ADR-029/método](calibration-selection-v2.md) preserva desenho S20, ranking S15,
gates/direitos S17/S18 e vista S19. Este incremento separa capacidade, seleção,
preparação dos pacotes e anotação. Somente as duas primeiras estão realizadas.

### Repository audit, baseline e checkpoint

Início em main, working tree limpa, HEAD e referência local origin/main idênticos:
`f92595bfd68536fff3fcf7dfd8a4baef08950651`. Implementation S20:
`b10ea438d0500bd06a477cfe9d63e51e2114d6a8`. Entre ambos, apenas development.md mudou:
registro posterior do Quality/run 37125843017, completed/success, headSha exato
b10ea438, conforme seção S20 acima. Evidência **lida localmente**, sem nova consulta
remota, fetch, commit ou push em S21. Resumos ainda referentes ao fechamento local
S20 foram contextualizados; seu estado histórico não foi apagado.

Linhagem: S17 `5a3d00a` → S18 `e671037` → S19 `e2c7d4e` → S20 `b10ea438` → registro
`f92595b`. Antes de editar, leitura da documentação e consumidores, **600 testes +
82 subtestes** aprovados e replays S17–S20 idênticos. Hash src/config S20
`3197deb3b4fb4889ff4c2f65ad5855fc70e21c09cba43c8f6e14b3d7d3104f6b` confirmado.

A tarefa humana S21 é o checkpoint explícito requerido em S20, limitado a selecionar
N=60 e persistir/verificar o resultado privado. Não autoriza pacotes ou uso humano.
ADR-029 e método foram registrados prospectivamente antes da primeira seleção real.
Não houve nova aquisição, escolha de modelo, label ou mudança de desenho/ranking.

### Execução e reabertura independentes

Dry-run `diagnose` revalidou o relatório S20 inteiro, mantendo selected_count=0.
Após contrato, verificador e checks locais aprovados (**632 testes + 82 subtestes**),
a seleção real gerou `data/s21-calibration-selection-v2`, em
**2026-10-03T13:56:07.404102+00:00**. Reabertura separada com operação verify passou.
Replay com auditorias invertidas gerou novo diretório privado
`data/s21-calibration-selection-replay-v2`, em **13:57:05.204859+00:00**.
Ambos foram novamente reabertos pelo verificador após a escrita. Na continuação
após interrupção, o original foi reaberto mais uma vez; não se reiniciou a seleção.

O verificador recompõe a vista e a prova S20 dos arquivos, valida hashes/lineage,
PreparedReference/raw exatos, evidência temporal e permissões individuais de storage,
internal display e annotation display. Confirma ausência de reference_only entre
selecionados, 60 referências únicas/elegíveis, 60 componentes e margens simultâneas.
Verifica a preferência sequencial **sem chamar select/choose**: nenhuma alternativa
anterior omitida, ainda admissível pelo prefixo, admite conclusão exata. Não basta
uma composição factível. Grupos transitivos incluem pontes por inelegíveis.

Membership, ordem e manifesto lógico foram **idênticos byte a byte** entre pastas;
os recibos têm instantes/hashes diferentes e não participam do hash lógico. Snapshot
src/config idêntico nas duas execuções. O verificador exige checkout compatível com
esses hashes para reabrir um bundle; alterações futuras não reescrevem seu recibo.
Hashes verificam integridade, não são assinatura de autorização ou validação jurídica.

### Populações e composição efetiva

Nenhum documento novo: as três primeiras populações continuam as de S19/S20.
O novo estado de seleção pertence a S21; artefatos S19/S20 continuam selected_count=0.

| População | PubMed | ECDC | Total |
| --- | ---: | ---: | ---: |
| Discovered occurrences | 8.000 | 82 | 8.082 |
| Discovered unique identities | 7.258 | 48 | 7.306 |
| Materialized | 655 | 47 | 702 |
| Eligible | 62 | 41 | 103 |
| Calibration Sample selecionada S21 | 36 | 24 | 60 |

| Diagnóstico da seleção source × acquisition_stratum | amr_enriched | hard_negative | random_source | boundary | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| PubMed | 21 | 9 | 0 | 6 | 36 |
| ECDC | 0 | 9 | 15 | 0 | 24 |
| Margem global obtida e requerida | 21 | 18 | 15 | 6 | 60 |

As oito células são **resultado**, não quotas. Coincidir com a matriz testemunha S20
não a transforma em regra: o código não a consome para selecionar; fixtures demonstram
outros arranjos válidos. Preferência: PubMed/ECDC, ordem de estratos S15 e chave
canônica (hash de seed+referência, prepared_id); seed aries-calibration-v1.
Nenhum score/peso, texto temático ou rótulo determina escolha. O hash de corpo serve
apenas ao agrupamento histórico existente. Dos 702 componentes conhecidos, 103 têm
elegíveis; os 60 escolhidos são distintos. Não se infere independência semântica.

**S19 ECDC_CAPACITY_UNRESOLVED permanece válido.** Seleção v2 demonstra viabilidade
do desenho no pool disponível, não exaustão, representatividade ou suficiência
editorial universal. Direitos/cobertura limitam o pool; precedência random_source
antes de boundary pode absorver sobreposição, sem provar ausência material One Health.

### Comandos executados e reprodução

Python 3.12/stdlb e ambiente existente. Foram executadas as operações abaixo por
`main()` com os mesmos argumentos, usando wrapper local temporário que bloqueia DNS
e conexões de socket, conforme conftest. Não houve rede. Equivalentes na CLI do
checkout, com artefatos privados S16–S20 disponíveis:

```sh
PYTHONPATH=src .venv/bin/python -m aries.calibration_selection diagnose \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --run data/s19-ecdc-v2 --capacity-proof data/s20-feasibility-v1.json \
  --output data/s21-diagnostic-v1.json

PYTHONPATH=src .venv/bin/python -m aries.calibration_selection select \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --run data/s19-ecdc-v2 --capacity-proof data/s20-feasibility-v1.json \
  --output data/s21-calibration-selection-v2 --confirm-human-checkpoint

PYTHONPATH=src .venv/bin/python -m aries.calibration_selection verify \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --run data/s19-ecdc-v2 --capacity-proof data/s20-feasibility-v1.json \
  --output data/s21-calibration-selection-v2

PYTHONPATH=src .venv/bin/python -m aries.calibration_selection select \
  --base data/s16-pool-v1 \
  --audits data/s18-pubmed-v1 data/s17-ecdc-v4 data/s17-pubmed-v4 \
  --run data/s19-ecdc-v2 --capacity-proof data/s20-feasibility-v1.json \
  --output data/s21-calibration-selection-replay-v2 --confirm-human-checkpoint
```

Defaults explícitos: --design config/calibration-design-v2.json e --historical-plan
config/calibration-selection-v1.json. Outputs acima já existem e não devem ser
reutilizados em select/diagnose; para uma reprodução autorizada, escolher novos
nomes. verify somente lê seu --output. Sem os dados privados, usar a suíte sintética;
nunca adquirir dados automaticamente para completar entrada ausente.

select exige confirmação antes de ler os dados; ausência retorna exit 2. Diretório
novo 0700, três arquivos 0600: manifest.json, software.json, execution.json. Recibo
completo é escrito por último; falha de disco conserva tentativa para inspeção e não
produz bundle válido. Saída existente (mesmo vazia/symlink) é recusada. Corrupção ou
prova S20 divergente → incomplete, feasible=null, selected_count=0, exit 1. Se uma
entrada válida for provadamente inviável, somente diagnostic.json, NOT_CREATED/0;
nenhuma regra é relaxada. Logs de sucesso contêm contagens/hashes, nunca os 60 IDs.

### Hashes e preservação histórica

| Evidência | SHA-256 |
| --- | --- |
| Vista S19 / canônico preservado | `4e4ab7e4a852d665646e48b5233e37167a9c6300294012498b5bc2acb906d7a8` |
| Desenho S20 / canônico preservado | `547795c524f5b6fc255bd7ebb4987137e7b43082052634f72e36e4905a030d8a` |
| Plano S15 / canônico preservado | `7016ec57a72f97a0bfa46a757563bf0ea4234a17845853eca71e40eef3eedb61` |
| Relatório S20 / canônico usado no lineage | `654455e423a4f2987b1f3acdfc179a51badb5881b7674af379a1c6d8f8df9320` |
| Manifesto S21 / canônico | `2be703491386af3640a4d95bc796dc49249dcc092362b41c036f27f7a8bebef8` |
| Manifesto original e replay / bytes | `43ab97c6d4457ff0c3c1b350deeb4beca73831c9134a4e7b134e554abe04182a` |
| Lista ordenada selecionada / canônico | `9ec62eaca3f4c8030f64b77d376cd1a1141d09120d980d5d5ca8880ed35090d1` |
| src/config S21 / canônico | `b5858e1870542fc77142514e30788d3ed142b6ac8f248e55b516351d05ad65f5` |
| Recibo original / bytes | `3c7ccceef3e4d10e488a30c0021bc2d9550fa893c2e554631e41cf5cb9316aec` |
| Recibo replay / bytes | `2d012eafc6db57ee67f0b20c6f3dde12867b805814fe48a3015f52fa6e24d91d` |

Execução original sobre HEAD-base f92595b, dirty=true; não atribuir retroativamente
seus recibos ao commit S21 publicado posteriormente (5c6f5fc).
Mapa completo está em software.json; IDs e hashes individuais somente nos privados.
O hash **canônico** do relatório S20 acima difere legitimamente do hash de **arquivo**
registrado na seção S20: são serializações distintas do mesmo relatório preservado.

Inventário `data/s21-history-before-v1.json`: **1.828 arquivos privados preexistentes
byte a byte iguais**, incluindo tentativas, recibos e bancos históricos. **103 arquivos
versionados** anteriores de runtime/config/testes/manifests de engenharia preservados;
a única alteração no código preexistente extrai ranking_key compartilhada, com
semântica e replays S15–S20 conservados. Nenhuma configuração JSON histórica mudou.

Replays S17/S18/S19/S20/S21 idênticos, com rede bloqueada. Dez bancos vigentes abertos
com `mode=ro&immutable=1`: PRAGMA integrity_check=ok, foreign_key_check vazio,
user_version=1. Referências/hashes dos snapshots revalidados pelos loaders, sem
reprocessamento/escrita. Evidência privada em `data/s21-verification-v1.json`.
Dados S21 e IDs selecionados permanecem ignorados pelo Git; nenhum arquivo privado
foi staged. Hashes agregados/contagens nesta documentação seguem a política existente.

### Checks locais e estado científico final

Comandos canônicos executados antes da seleção e repetidos no fechamento local:

```sh
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
.venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

632 testes + 82 subtestes passaram; 32 casos novos S21. Oráculo independente:
**4.608 instâncias exaustivas**, mais 250 instâncias pequenas de seed fixa. Cobre
optimalidade, componentes multicélula, rejeição que preserva alternativa do grupo,
ponte inelegível, desempate, permutação, gates, corrupção e erro de escrita. Verificador
recusa amostra factível rehasheada que perde pela ordem histórica. CI usa fixtures
sintéticas; nenhum dado real é necessário à suíte. Ruff check/format (138 arquivos),
mypy (65 fontes), compileall, 596 links/âncoras e diff sem problemas no fechamento.

| Dimensão | Estado S21 |
| --- | --- |
| Calibration Capacity | FEASIBLE, prova S20 preservada |
| Calibration Sample / Selection | CREATED / VERIFIED LOCALLY; selected_count=60 |
| Calibration Corpus humano/anotado | NOT CREATED |
| Annotation Packages | NOT CREATED |
| Ready for Human Annotation | NO — pacotes e revisão pré-anotação pendentes |
| Label Guide | READY FOR CALIBRATION / NOT FROZEN |
| Scientific Annotation | NOT PERFORMED |
| Agreement | NOT CALCULATED |
| Scientific Evaluation | NOT PERFORMED |
| Gold / splits / freeze | NOT CREATED |
| relevance-ci-v1 | DECIDED / PRE-SPECIFIED / NOT APPLIED |
| P4-01 / P5-01 | PARTIALLY IMPLEMENTED / NOT STARTED |
| S19 ECDC capacity | ECDC_CAPACITY_UNRESOLVED |
| Commit / push / CI remoto S21 | implementation publicado; CI VERIFIED no run 37152244191 |

Próxima ação: checkpoint sobre a seleção
para adaptar/preparar/conferir pacotes compatíveis com resultado v2. Novo checkpoint
antes de qualquer uso humano real. Não converter automaticamente manifestos antigos,
recriar a seleção, congelar guia ou iniciar P5.

### CI remoto do implementation commit S21

Implementation commit: `5c6f5fca8fccae8cfce3f670cee94ed07cc338aa`.
O workflow **Quality** foi executado nesse `headSha` exato por push: [run 37152244191](https://github.com/FernandoGT3/ARIES/actions/runs/37152244191),
status **completed**, conclusion **success**, criado em 2026-10-03T20:38:08Z e
finalizado em 2026-10-03T20:38:49Z. O job `quality` concluiu com sucesso instalação,
Ruff check/format, mypy, pytest, compileall, check_links e diff check.
Essa evidência é de engenharia; não altera a seleção já verificada localmente nem
autoriza pacotes, anotação humana, agreement, avaliação científica ou P5.

### Arquivos alterados S21

- Runtime novo: `src/aries/calibration_selection/{__init__,selector,workflow,__main__}.py`;
  helper compartilhado em `src/aries/annotation/selection.py`.
- Testes: `tests/test_calibration_selection.py`; nenhum teste histórico removido.
- Documentação: `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `CHANGELOG.md`,
  `src/README.md`, `config/README.md`, `tests/README.md`, `docs/01-project-overview.md`,
  `03-requirements.md`, `06-data-pipeline.md`, `09-data-model.md`, `10-evaluation.md`,
  `14-roadmap.md`, `15-decisions.md`, `calibration-design-v2.md`,
  `calibration-selection-v2.md`, `classification-annotation-protocol-v1.md`,
  `open-questions.md`, `traceability.md` e este `development.md`.

Sem nova dependência, configuração de quotas, migração, modelo, pacote A/B ou dado
real entre os arquivos versionáveis. No fechamento local, alterações aguardavam
commit/push/CI; a publicação posterior está registrada acima. Sucesso de CI não
é inferido dos checks locais.

## Pacotes internos e gate pré-anotação — S22

**Annotation Packages = CREATED / VERIFIED LOCALLY. Pre-Annotation Engineering
Readiness = YES. Ready for Human Annotation = NO — HUMAN CHECKPOINT REQUIRED.**
[ADR-030/método](annotation-packages-v1.md); P4-01B/AO-02/AO-05. Nenhuma entrega,
anotação, nova seleção, aquisição ou avaliação foi executada.

### Repository audit e baseline

Início: main limpa, HEAD e referência local origin/main
`a8b80f1e5bcd4c9c344e1701e00334df24e077a1`, divergência 0/0. Implementation S21
`5c6f5fca8fccae8cfce3f670cee94ed07cc338aa` presente; somente development.md difere
entre esses commits. Registro local acima confirma Quality 37152244191 completed/success
para implementation. O run 37153317756 da documentação final foi informado pelo
usuário, mas não consta na documentação versionada encontrada: **não verificado
independentemente nesta sessão**. Nenhuma consulta de rede/CI, fetch ou publicação.
Resumos S21 ainda dizendo ausência de commit foram contextualizados sem apagar
o fechamento local ou modificar seus recibos históricos.

Antes da implementação, baseline **632 testes + 82 subtestes** passou e o bundle
S21 original foi reaberto pelo verificador S21 original: 60 referências únicas/elegíveis,
60 componentes, margens 36/24 e 21/18/15/6 e propriedade de ranking verificadas.
Todos os selecionados tinham atribuição registrada. ADR-029, desenho v2, ranking,
seleção e arquivos runtime/config históricos permaneceram inalterados.

### Execução real e verificação independente

Após testes sintéticos, geração interna exclusiva em
`data/s22-annotation-packages-v2`, recibo em **2026-10-04T00:15:53.419942+00:00**.
Reabertura separada por verify aprovada. Replay em
`data/s22-annotation-packages-replay-v2`, **2026-10-04T00:17:31.473518+00:00**, com
auditorias em ordem inversa; verificador executado novamente após escrita.

Os diretórios finais terminam em v2 para distinguir a segunda execução; os schemas
dos pacotes continuam v1. A primeira geração v1 e seu replay (2026-10-03,
21:26:03.686944 e 21:28:36.737189 UTC) passaram e foram preservados. Na revisão final,
um snapshot de software sintético com caminho vazio revelou IndexError; foi corrigido
para rejeição tipada ContractError, com teste de regressão. Nenhum método/projeção
ou seleção mudou. A fonte anterior de workflow.py foi preservada privadamente em
`data/s22-first-generation-source`, com hash conferido contra software.json inicial.
Os bundles finais usam o runtime corrigido; mapping, pacotes e readiness são idênticos
byte a byte inclusive à primeira geração. Não houve sobrescrita ou nova seleção S21.

Cada verificação reabre prova S20/vista S19 e S21, executando seu verificador
original sob cópia temporária src/config de hashes exatos, rede e seletor bloqueados.
Reconstrói a projeção a partir de fontes auditadas, confere storage/internal_display/
annotation_display, hash observado, PreparedReference/raw, evidência temporal,
atribuição, mapping, recibos, hashes e permissões de disco. Nenhum pacote é validado
apenas por hashes autodeclarados. S22 não chama select/choose nem modifica S21.

| Verificação | Resultado |
| --- | --- |
| Materializados / elegíveis, pool S19 preservado | 702 / 103 (62 PubMed + 41 ECDC elegíveis) |
| Reviewer A / Reviewer B | 60 / 60, mesmos documentos S21 |
| Membership e ordem | A = B = seleção S21; 60 referências e example_ids únicos |
| Fontes | PubMed=36, ECDC=24 |
| Acquisition margins privadas | amr_enriched=21, hard_negative=18, random_source=15, boundary=6 |
| Componentes transitivos | 60, no máximo um representante por componente |
| Projeção permitida | Título/texto preparado exatos, sem aquisição/ampliação de conteúdo |
| Metadata de seleção/ciência na superfície | Ausente; schemas/valores conferidos contra allowlist |
| Permissões de armazenamento | Dois diretórios 0700, doze arquivos 0600, criação exclusiva |
| Dados reais no Git | Nenhum pacote, mapping, texto ou ID selecionado; arquivos ignorados |
| Histórico privado | 1.837 arquivos preexistentes byte a byte preservados |
| Bancos locais | 24 SQLite: integrity_check=ok, foreign_key_check vazio |
| Staged / commit / push / CI S22 | 0 / NO / NO / NOT RUN |

Os bancos incluem execuções históricas preservadas, além dos dez vigentes conferidos
em S21. Leitura `mode=ro&immutable=1`; nenhum banco regravado. Inventário inicial em
`data/s22-history-before-v1.json`; auditoria agregada em `data/s22-final-audit-v2.json`.
O inventário exclui data/README.md, que permanece versionado e inalterado. Scans de
arquivos versionados e novos versionáveis não encontraram IDs/textos da seleção ou
o contato NCBI real. Nenhum segredo novo foi acrescentado.
As duas execuções iniciais também permanecem privadas e intactas: 24 arquivos de
pacotes/recibos ao todo em quatro diretórios, além dos inventários e fonte histórica.

### Replay, hashes e limites

Mapping, ambos os pacotes, readiness e software são **byte-identical** entre execuções.
Recibos têm timestamps/hashes diferentes, sem alterar membership, ordem ou hashes
lógicos. A/B diferem apenas em annotator_id e package_sha256; items idênticos.

| Artefato / serialização | SHA-256 |
| --- | --- |
| Seleção S21 canônica preservada | `2be703491386af3640a4d95bc796dc49249dcc092362b41c036f27f7a8bebef8` |
| Mapping S22 lógico | `e79a7ad57d742b303fb336484c5560cd38904efec8fa31229a8e6928422fb713` |
| Reviewer A lógico | `13604f44d07ddde13800890b9976c29ebf084ea0d396ebcf67424a75396ba571` |
| Reviewer B lógico | `ef0763eff4427ce96d3afe3a12872d7681e39daf7f77339c96a0686678aa660f` |
| src/config S22 canônico | `6e6a60b3a1595b2a35b29db165ae81fd835e67a7c790b7d2010b7c99557e9dd6` |

Software registra HEAD-base a8b80f1 e dirty=true, não um implementation commit S22.
IDs individuais, atribuições e evidências completas ficam somente no mapping privado.
Reabertura exige os mesmos snapshots de software e guia/protocolo. Hashes não são
anonimização forte, autorização assinada ou validação jurídica.

Limitações: ordem herdada, referências, atribuição e conteúdo podem permitir inferências
editoriais; não se promete cegamento absoluto. Revisão humana de pistas continua
pendente. Não há UI/ACL ou entrega implementada. O mapping novo não é aceito
implicitamente pelas APIs CandidateManifest legadas; futura integração de respostas
deve preservar HumanAnnotation e as regras existentes. Nenhum formulário novo foi
inventado. S19 permanece ECDC_CAPACITY_UNRESOLVED; sobreposição/precedência pode
absorver boundary, sem comprovar ausência material de conteúdo One Health.

### Comandos e reprodução

Operações executadas por `main()` com barreira de socket/DNS no processo chamador;
o verificador histórico também bloqueia rede/select/choose. Equivalentes CLI no
checkout S22 e com dados privados existentes:

```sh
PYTHONPATH=src .venv/bin/python -m aries.annotation_packages prepare \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --run data/s19-ecdc-v2 --capacity-proof data/s20-feasibility-v1.json \
  --selection data/s21-calibration-selection-v2 \
  --output data/s22-annotation-packages-v2 --confirm-preparation

PYTHONPATH=src .venv/bin/python -m aries.annotation_packages verify \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --run data/s19-ecdc-v2 --capacity-proof data/s20-feasibility-v1.json \
  --selection data/s21-calibration-selection-v2 \
  --output data/s22-annotation-packages-v2

PYTHONPATH=src .venv/bin/python -m aries.annotation_packages prepare \
  --base data/s16-pool-v1 \
  --audits data/s18-pubmed-v1 data/s17-ecdc-v4 data/s17-pubmed-v4 \
  --run data/s19-ecdc-v2 --capacity-proof data/s20-feasibility-v1.json \
  --selection data/s21-calibration-selection-v2 \
  --output data/s22-annotation-packages-replay-v2 --confirm-preparation
```

Destinos acima já existem: nunca reutilizá-los em prepare. Para replay autorizado,
escolher novo diretório; verify só lê. Sem os artefatos reais, executar a suíte
sintética; não adquirir dados para suprir ausências. Nenhuma variável NCBI é necessária.

### Checks locais e estado científico

```sh
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

**675 testes + 82 subtestes** passaram, 43 casos S22; 143 arquivos formatados e
68 fontes sem erros mypy. Ruff, compileall, links e diff verificados no fechamento.
623 links/âncoras locais, zero problemas. Recibo dos checks finais em
`data/s22-checks-v1.json`, criado exclusivamente após todos os comandos passarem.
Os testes de disco usam loader sintético controlado; a reabertura integrada dos
arquivos reais acima é evidência separada. Nenhum teste é anotação ou resultado científico.

| Dimensão | Estado S22 |
| --- | --- |
| Calibration Sample | CREATED / VERIFIED LOCALLY; selected_count=60 |
| Annotation Packages | CREATED / VERIFIED LOCALLY |
| Pre-Annotation Engineering Readiness | YES — PACKAGES_READY_FOR_HUMAN_CHECKPOINT |
| Ready for Human Annotation | NO — HUMAN CHECKPOINT REQUIRED |
| Label Guide | READY FOR CALIBRATION / NOT FROZEN |
| Human Annotation / Scientific Evaluation | NOT PERFORMED / NOT PERFORMED |
| Agreement | NOT CALCULATED |
| Calibration Corpus humano / gold / splits / freeze | NOT CREATED |
| relevance-ci-v1 | DECIDED / PRE-SPECIFIED / NOT APPLIED |
| P4-01 / P5-01 | PARTIALLY IMPLEMENTED / NOT STARTED |
| S19 | ECDC_CAPACITY_UNRESOLVED |

Nenhuma decisão metodológica bloqueadora para gerar os pacotes foi identificada.
Próximo: checkpoint humano, revisão contextual, autorização de entrega e integração
das respostas ao novo mapping; anotação real somente em tarefa própria. Primeiro
uso humano válido futuro conserva seu gatilho de imutabilidade; geração de arquivos
não o aciona. Diagnóstico cobre esta execução/bundle, não respostas externas desconhecidas.

### Arquivos alterados S22

- Runtime novo: `src/aries/annotation_packages/{__init__,workflow,__main__}.py`.
- Teste novo: `tests/test_annotation_packages.py`; runtime/config/testes anteriores intactos.
- Documentação: `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `CHANGELOG.md`,
  `src/README.md`, `tests/README.md`, `docs/01-project-overview.md`,
  `03-requirements.md`, `06-data-pipeline.md`, `09-data-model.md`, `10-evaluation.md`,
  `14-roadmap.md`, `15-decisions.md`, `open-questions.md`, `traceability.md`,
  `classification-annotation-protocol-v1.md`, `development.md` e novo
  `annotation-packages-v1.md`.

Nenhuma dependência/configuração/CI alterada; nenhum dado real versionado.
Implementation commit e CI remoto S22 estão registrados abaixo; o checkpoint humano
continua obrigatório.

### CI remoto do implementation commit S22

Implementation commit: `877ba80dcce5e68c3a35700ce19879b385128616`.
O workflow **Quality** foi executado nesse `headSha` exato por push: [run 37166534054](https://github.com/FernandoGT3/ARIES/actions/runs/37166534054),
status **completed**, conclusion **success**, criado em 2026-10-04T00:57:34Z e
finalizado em 2026-10-04T00:58:14Z. O job `quality` concluiu com sucesso instalação,
Ruff check/format, mypy, pytest, compileall, check_links e diff check.
Essa evidência é de engenharia; não autoriza entrega, anotação humana, agreement,
avaliação científica, freeze, gold/split ou P5.

## Checkpoint pré-anotação e integração — S23

### Auditoria de entrada e contrato existente

Tarefa S23: implementar gate/ponte, executar fixtures e verificar artefatos reais
somente para produzir PENDING. Sem autorização para entrega, rodada, respostas,
import real, agreement/evaluation, freeze, P5, commit/push/CI ou rede.

Entrada local: main limpa, HEAD=origin/main=`adb9c2569214304d2c6c8d6c1dac201730b3e533`,
divergência 0/0. Implementation S22=`877ba80dcce5e68c3a35700ce19879b385128616`;
entre ambos, somente 13 linhas documentais em development. Quality implementation
37166534054 completed/success está registrado acima. Quality documental 37166776696
success foi informado pela tarefa, mas não estava registrado no repositório:
**não verificado independentemente em S23**. Nenhum CI remoto foi consultado.

Antes de editar, reabertos S22 e origens S21/S20 pelo verificador original; baseline
canônico: Ruff check/format (143 arquivos), mypy (68 fontes), **675 testes + 82 subtestes**,
compileall, **623 links / 0 issues**, diff check passaram. Fingerprint privado inicial
`data/s23-history-before-v1.json`: 1866 arquivos históricos, sem modificar origens.

Auditoria HumanAnnotation: fields/enums/validators em annotation/contracts.py e
regras de review/workflow preservados. IDs são recebidos e validados por identifier;
não existe geração automática a adotar e S23 não introduz uma. `needs_review` não
é label; `needs_expert_adjudication` pertence ao consenso. Draft humano válido
continua primeiro uso semântico conforme protocolo. Mapping S22 não é CandidateManifest.

[ADR-031 e método](preannotation-checkpoint-and-response-integration-v1.md) centralizam
schemas, decisão, integração, histórico, privacidade, CLI e limitações. Novas fontes
estão em annotation/{checkpoint,responses,response_io,response_cli}.py. Nenhum arquivo
runtime/config histórico foi editado; nenhuma nova dependência ou schema SQL.

### Verificação real e dossiê pendente

Sem regenerar seleção ou pacotes, a infraestrutura reabriu o bundle S22 corrente
`data/s22-annotation-packages-v2`, com verificador original isolado e snapshots de
guia/protocolo obtidos do Git local 877ba80 e conferidos por hash. Isso preserva
os bytes históricos de protocolo mesmo após o apêndice documental S23. Reabertura
S21 exige seus próprios snapshots src/config. Rede bloqueada nos processos.

Entrada: base `data/s16-pool-v1`, auditorias `data/s17-pubmed-v4`, `data/s17-ecdc-v4`,
`data/s18-pubmed-v1`, expansão `data/s19-ecdc-v2`, prova `data/s20-feasibility-v1.json`,
seleção `data/s21-calibration-selection-v2`. Nenhuma aquisição/seleção nova.

| Evidência preservada | Resultado |
| --- | --- |
| Pool / elegíveis | 702 / 103; elegíveis 62 PubMed + 41 ECDC |
| Calibration Sample / componentes | 60 / 60, referências únicas elegíveis |
| Fonte | 36 PubMed / 24 ECDC |
| Acquisition margins | 21 / 18 / 15 / 6 |
| Pacotes A/B | 60 cada; mesmos exemplos e mesma ordem |
| Lineage, permissões internas, evidências temporais, snapshots | Revalidados por S22/S21/S20 |
| S19 | ECDC_CAPACITY_UNRESOLVED preservado |

Diretório novo `data/s23-preannotation-checkpoint-v1`, criado em
2026-10-04T02:23:23.680906+00:00; 0700, quatro arquivos 0600, exclusivos:
checkpoint.json, dossier.json, software.json, execution.json. O recibo preserva
hashes de bytes, snapshot de software e instante; não contém respostas.

| Hash lógico | SHA-256 |
| --- | --- |
| Seleção S21 | `2be703491386af3640a4d95bc796dc49249dcc092362b41c036f27f7a8bebef8` |
| Mapping S22 | `e79a7ad57d742b303fb336484c5560cd38904efec8fa31229a8e6928422fb713` |
| Pacote A | `13604f44d07ddde13800890b9976c29ebf084ea0d396ebcf67424a75396ba571` |
| Pacote B | `ef0763eff4427ce96d3afe3a12872d7681e39daf7f77339c96a0686678aa660f` |
| Checkpoint PENDING S23 | `9011f9145298b54b9407d523966ec6cf1341852f3d63e1d1728faaf67c4d880f` |
| src/config S23 | `9d2a74c9ba085d3cce8f4881a6d5880b6b952c02e5d818d8a812cbeaf05edef9` |

Software registra HEAD-base adb9c25 e dirty=true; **não** é implementation commit S23.
Dossiê lista campos visíveis reais: example_id, prepared, language, display_mode,
normalized_title, prepared_text, attribution, governance_reference. Sem label,
prediction, ranking ou stratum na superfície. Mapping continua privado. Atribuição,
conteúdo, ordem e referências podem revelar contexto editorial; não há garantia de
cegamento absoluto, entrega ou ACL por reviewer. Independência exige operação humana.

### Comandos de reprodução local

Executados inspect e, em processo separado, verify-inspection com os mesmos argumentos
abaixo. Nesta sessão foram envolvidos por bloqueio explícito de socket/connect/DNS;
os verificadores históricos também bloqueiam rede e seleção. Para repetir inspect,
usar pasta **nova**; destino existente falha, não sobrescreve evidência. Para reabrir,
substituir apenas `inspect` por `verify-inspection`, preservando o destino existente.

```sh
PYTHONPATH=src .venv/bin/python -m aries.annotation.response_cli inspect \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --run data/s19-ecdc-v2 \
  --capacity-proof data/s20-feasibility-v1.json \
  --selection data/s21-calibration-selection-v2 \
  --packages data/s22-annotation-packages-v2 \
  --output data/s23-preannotation-checkpoint-v1
```

Nenhum comando decide/import-response-batch foi executado com dados reais. Operações
futuras de resposta exigem `--history` explícito, inclusive vazio para declarar
primeiro import; checkpoint APPROVED e opt-in são exigências independentes.

### Testes, privacidade e preservação

64 casos novos em test_preannotation.py, somente fixtures SYNTHETIC / ENGINEERING
ONLY. Gates pending/rejected/approved, hashes e versões, seleção/mapping/pacote,
reviewer/round, IDs desconhecidos/duplicados/ausentes/extras, campos/types/labels,
evidência fora do snapshot, drafts/needs_review, primeiro uso observado, cadeia de
histórico A/B, reimport, corrupção, permissões/symlink/destino existente e saída
sem conteúdo privado. Os testes constroem e reabrem o HumanAnnotation verdadeiro.

Replay sintético em dois diretórios preserva bytes do resultado lógico; recibos são
separados. Reordenar entradas preserva a ordem canônica das anotações, mas o hash do
lote original registra corretamente essa diferença. Guardas demonstram ausência de
chamadas a aquisição, seletor, classifier, evaluator, agreement e fechamento. Rede
bloqueada na suíte; nenhum modelo/LLM instalado ou invocado.

Auditoria privada `data/s23-final-audit-v1.json`: **1866/1866 históricos idênticos**,
**73/73 arquivos src/config S22 intactos**, **24 bancos SQLite** com integrity_check=ok
e foreign_key_check vazio, abertos mode=ro&immutable=1. Comparação de IDs selecionados,
referências e textos/títulos completos com arquivos versionados e novos não ignorados:
zero correspondências privadas. Verificação de padrões de segredos/chaves e contato
NCBI sem achados. Não é garantia criptográfica de ausência de todo segredo possível.
`git ls-files data` contém somente data/README.md; novos artefatos privados ignorados,
nenhum banco/pacote/mapping/resposta em Git, staged=0.

Checks finais de código executados:

```sh
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

Ruff check OK; format **149 arquivos**; mypy **72 fontes**; **739 testes + 82 subtestes**
passaram (42.67 s); compileall e diff check OK. Links e reabertura independente estão
registrados no fechamento abaixo.

### Estado científico e próximos bloqueios

| Dimensão | Estado S23 |
| --- | --- |
| Infraestrutura checkpoint / integração | IMPLEMENTED / VERIFIED LOCALLY |
| Checkpoint review | READY / PENDING HUMAN DECISION |
| Human Checkpoint / Ready for Human Annotation | PENDING / NO |
| Calibration Sample / Annotation Packages | CREATED / VERIFIED LOCALLY |
| selected_count | 60 |
| Human Annotation / Imported Human Responses | NOT PERFORMED / NONE |
| Agreement / Scientific Evaluation | NOT CALCULATED / NOT PERFORMED |
| Calibration Corpus humano/anotado, gold/splits/freeze | NOT CREATED |
| Label Guide | READY FOR CALIBRATION / NOT FROZEN |
| relevance-ci-v1 | DECIDED / PRE-SPECIFIED / NOT APPLIED |
| P4-01 / P5-01 | PARTIALLY IMPLEMENTED / NOT STARTED |
| S19 | ECDC_CAPACITY_UNRESOLVED |
| Commit / push / CI remoto S23 | YES / YES / VERIFIED (software only) |

Não há bloqueio técnico de identidade: annotation_id recebido conforme contrato
existente. Persistem decisão humana prévia, revisão contextual, autorização de
entrega/rodada e operação independente A/B. ACL/registry global não implementados;
histórico completo é responsabilidade do coordenador. Fechamento/agreement futuros
exigem integração científica explícita; não reinterpretar mapping como CandidateManifest.
Próxima ação é **decisão humana separada sobre liberar a primeira rodada A/B**,
nunca aprovação automática por testes. Commit/Push/CI dependem de tarefa própria.

**Publicação posterior S23**: no fechamento local do checkpoint S23, commit/push/CI
não haviam sido realizados. O implemento foi publicado depois em
`e63f3e1a471a91979d2caff51970bba8ee560ad1` (`feat(annotation): add S23
preannotation checkpoint and response integration`), e o workflow **Quality**
[run 37195644544](https://github.com/FernandoGT3/ARIES/actions/runs/37195644544)
concluiu com **status completed** e **conclusion success**. Essa verificação
confirma a qualidade do software versionado e não autoriza decisão humana,
Ready for Human Annotation, import real de respostas, agreement, freeze ou P5.

### Arquivos S23

24 arquivos de trabalho: quatro módulos novos annotation, test_preannotation.py e
este documento de método novo; 18 documentos atualizados (AGENTS, ARCHITECTURE,
README, CHANGELOG, src/README, tests/README, overview, requirements, pipeline,
data-model, evaluation, roadmap, decisions, open-questions, traceability,
annotation-protocol, annotation-packages, development). Guia, runtime legado,
configuração, dependências, workflows e artefatos S15–S22 preservados.

### Fechamento local S23

A reabertura independente por verify-inspection terminou com
PREANNOTATION_CHECKPOINT_READY_FOR_HUMAN_REVIEW, Human Checkpoint=PENDING,
Ready for Human Annotation=NO, Human Annotation=NOT PERFORMED, Imported Responses=NONE.
**654 links/âncoras locais, zero problemas**; git diff --check OK após sincronização
documental. Working tree: 18 documentos modificados + 6 arquivos novos = 24;
staged=0, HEAD/origin/main local permanecem adb9c25. No fechamento local S23,
commit/push/CI ainda não haviam sido realizados; a publicação posterior foi
`e63f3e1a471a91979d2caff51970bba8ee560ad1` com workflow **Quality**
[run 37195644544](https://github.com/FernandoGT3/ARIES/actions/runs/37195644544)
concluído com **success**. A verificação não autoriza a rodada; a próxima decisão é
exclusivamente humana.

## Apresentação e governança humana — S24

### Repository audit e baseline

Tarefa S24 autoriza engenharia, novos artefatos privados e rejeição explícita da
liberação da configuração S22. Não autoriza entrega, resposta/draft/import humano,
agreement/consenso/avaliação, freeze/gold/split/P5, aquisição/seleção ou commit/push/CI.

Entrada: main limpa; HEAD=origin/main local=
`c719d0defdf34d2435bf6100377386ba31d24314`, divergência 0/0. Implementation S23
`e63f3e1a471a91979d2caff51970bba8ee560ad1`. Só development mudou entre ambos:
16 linhas adicionadas/3 removidas, registro posterior. Quality implementation
37195644544 completed/success está versionado acima. Run documental 37195830555
completed/success foi informado na tarefa, sem evidência local adicional encontrada;
não foi consultado remotamente. Nenhum fetch/pull/reset/rebase ou CI nesta sessão.

Baseline antes da implementação: Ruff check OK, format 149 arquivos, mypy 72 fontes,
**739 testes + 82 subtestes** (40.74 s), compileall, **654 links / 0 problemas** e
diff check OK. verify-inspection S23 reabriu S22/S21/S20 e confirmou PENDING/Ready=NO.
Inventário privado anterior à execução: `data/s24-history-before-v1.json`,
**1873 arquivos históricos**. Nenhum artefato ausente foi reconstruído.

### Decisão humana S23 e evolução de contratos

A ordem S22 v1 é explicitamente a ordem S21, idêntica em A/B. Por isso S24 cria
calibration-annotation-package-v2, mantendo mapping v1 como provenance canônica.
ADR-032 e [método canônico](reviewer-presentation-and-human-governance-v1.md)
registram algoritmo, política de governança, schemas, fontes e limites prospectivos.

Código operacional decided_by=`reviewer-A`, já atribuído ao autor em S15; não foi
necessário criar project-author ou pessoa nova. A designação histórica de B em S15
não é tratada como confirmação operacional S24: a tarefa atual mantém esse gate
pendente. Hash/registro não autenticam pessoas nem constituem assinatura institucional.

A API S23 decide foi executada somente com REJECTED, rationale integral da tarefa,
instante real **2026-10-04T11:09:29.096259+00:00** (08:09:29, America/Sao_Paulo).
Arquivos privados novos em `data/s24-s23-release-decision-v1`:
decision-request.json e rejected-checkpoint.json. validate_checkpoint e
verify_rejection reabriram/validaram o registro, também durante as verificações
posteriores independentes. O PENDING original permaneceu byte a byte intacto.

| Artefato | Hash lógico |
| --- | --- |
| PENDING S23 original | `9011f9145298b54b9407d523966ec6cf1341852f3d63e1d1728faaf67c4d880f` |
| REJECTED novo | `3696df1567525739d10e6a370543d69d17e272ef6307f39352f6567fe3cfd745` |

Rationale: rejeitar somente a liberação humana da configuração com mesma ordem
estruturada; criar apresentações determinísticas distintas antes do primeiro uso,
sem mudar membership, conteúdo, identidade, direitos, mapping ou protocolo. Não
invalida seleção, direitos, guia, ciência pré-especificada ou código S22/S23.
A rationale canônica completa está no método/constante RATIONALE e nos registros
privados, sem texto ou IDs individuais da amostra na documentação pública.

### Execução e replay privados

Entradas preservadas: base data/s16-pool-v1; auditorias data/s17-pubmed-v4,
data/s17-ecdc-v4, data/s18-pubmed-v1; expansão data/s19-ecdc-v2; prova
data/s20-feasibility-v1.json; seleção data/s21-calibration-selection-v2;
pacotes data/s22-annotation-packages-v2; checkpoint data/s23-preannotation-checkpoint-v1.

Criação exclusiva em `data/s24-reviewer-presentation-v1`, instante
2026-10-04T11:12:31.967816+00:00; replay em `data/s24-reviewer-presentation-replay-v1`,
com ordem das três auditorias invertida. Cada bundle possui oito arquivos: plano,
pacotes A/B, checkpoint, dossiê, readiness, software e recibo. Diretórios 0700,
arquivos regulares 0600, sem symlink; planos/mapping coordinator-only, nenhuma entrega.

| Evidência | Resultado |
| --- | --- |
| Pool / elegíveis | 702 / 103 (elegíveis: 62 PubMed / 41 ECDC) |
| Amostra / componentes | 60 / 60 |
| Fontes selecionadas | 36 PubMed / 24 ECDC |
| Acquisition margins | 21 / 18 / 15 / 6 |
| A / B | 60 / 60, cada exemplo uma única vez |
| Membership A=B=S21 / conteúdo S22 | Idênticos |
| Ordem A vs B | Distintas, chaves recalculadas pelo verificador |
| Direitos, temporalidade, PreparedReference, lineage | Revalidados sem ampliação |
| S19 | ECDC_CAPACITY_UNRESOLVED preservado |

| Artefato | Hash lógico |
| --- | --- |
| Plano S24 | `89d568dab8fa82a8874be1e246c44d621c8c8f9dc72f5f96f7e457678d718b14` |
| Pacote A v2 | `237af98498a60c7a87c72f97011eeb976ea9d2cfee42c489cb17b56bf4d31259` |
| Pacote B v2 | `4c96f5898e113a7f8a62ffc5e21f1b03f652201716996691a9564b6ae99ff12e` |
| Novo checkpoint PENDING v2 | `2dacaf50bfce3b11fc66c56a42f8d3445b7db31bc6b046586ba4bdca0cce5298` |
| src/config S24 | `1ca01d4ccf1a1a92a7fed9fb77ecdf35e5496226f4d3e1f11fc7af5462198b29` |

Software registra HEAD-base c719d0d e dirty=true, não implementation commit S24.
Plano, A, B, checkpoint, dossiê, readiness e software são **byte-idênticos** entre
execução/replay; recibos/instantes diferem legitimamente. A seleção e mapping S21/S22
conservam seus hashes já publicados nos registros S21–S23. Nenhum dos 60 IDs é exposto.

Reabertura independente dos dois bundles em processo novo bloqueia build e
presentation_order, além de rede, e reabre todas as origens antes de verificar.
O recibo privado `data/s24-independent-verification-v1.json` registra o resultado.
O verificador S24 prova ordem correta por chaves/adjacências; não confia somente em
hashes declarados nem usa o builder como oráculo.

### Comandos e reprodução

Na execução, wrappers locais bloquearam socket/connect/DNS e select/choose. CLI
canônica abaixo; para replay, usar pasta nova e inverter apenas os caminhos em
--audits. Para reabertura read-only, usar verify no lugar de prepare, sem opt-in.
Destinos existentes falham; nunca apagar/regenerar para obter outro resultado.

```sh
PYTHONPATH=src .venv/bin/python -m aries.reviewer_presentation prepare \
  --confirm-private-preparation \
  --base data/s16-pool-v1 \
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1 \
  --run data/s19-ecdc-v2 \
  --capacity-proof data/s20-feasibility-v1.json \
  --selection data/s21-calibration-selection-v2 \
  --packages data/s22-annotation-packages-v2 \
  --s23 data/s23-preannotation-checkpoint-v1 \
  --rejection data/s24-s23-release-decision-v1/rejected-checkpoint.json \
  --output data/s24-reviewer-presentation-v1
```

verify-predecessor recebe as mesmas origens/rejection, sem precisar de output, e
valida separadamente a rejeição e o PENDING histórico. Não há operação APPROVED,
entrega, geração de respostas ou import v2 na CLI S24. A ponte v1 S23 permanece
intacta e não aceita os novos contratos implicitamente.

### Qualidade, privacidade e preservação

**59 casos sintéticos novos**, SYNTHETIC / ENGINEERING ONLY: ordem determinística,
desempate, independência de fonte/estrato/ranking/texto/ordem de entrada, mesma
projeção/membership, verificação sem builder, replay em pastas distintas, troca A/B,
ausência/duplicação/inclusão, fields/schema/hashes, permutação errada mesmo rehasheada,
rejeição S23 separada, PENDING v2 sem autoaprovação mesmo com recibo rehasheado,
direitos, histórico, corrupção, permissões/symlink/destino existente e diagnósticos.
Guardas bloqueiam aquisição, seleção, classificação/evaluator, agreement/closure,
HumanAnnotation/import/freeze e rede. Nenhum caso real foi anotado por testes.

Checks canônicos finais: Ruff check OK, **154 arquivos** formatados, mypy **75 fontes**,
**798 testes + 82 subtestes** passaram (70.31 s), compileall OK, git diff --check OK.
Links/âncoras registrados no fechamento abaixo. Comandos:

```sh
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

`data/s24-final-audit-v1.json`: **1873/1873 arquivos históricos inalterados**;
**77/77 src/config S23 preservados**, incluindo todo runtime legado; **24 bancos**
SQLite com integrity_check=ok e foreign_key_check vazio, modo ro&immutable. Raw,
Prepared/NFC, guia, seleção, configuração, manifests antigos, dependências e CI
workflow não foram modificados. O protocolo recebe somente clarificação prospectiva
de apresentação/governança, sem mudança de task/labels/needs_review ou metas.

Scans dos arquivos versionados + novos não ignorados contra example_ids,
PreparedReferences/IDs/hashes individuais selecionados, títulos/textos completos
(incluindo representação JSON), contato NCBI e padrões de chaves/segredos: zero
achados. Não é garantia absoluta de inexistência de todo segredo possível.
`git ls-files data`: somente data/README.md; artefatos reais ignorados, staged=0.
Dois bundles e a decisão possuem 18 arquivos privados; inventário/relatórios de
auditoria ficam separados, também ignorados e 0600. Nenhuma resposta real criada.

### Documentação e estado final

19 documentos modificados: AGENTS, ARCHITECTURE, README, CHANGELOG, src/README,
tests/README, overview, requirements, pipeline, data-model, evaluation, roadmap,
decisions, open-questions, traceability, annotation-protocol, annotation-packages,
preannotation-checkpoint-and-response-integration-v1 e development. Cinco arquivos
novos: método S24, três módulos reviewer_presentation e test_reviewer_presentation.
24 arquivos versionáveis no total; sem alteração dos testes históricos.

| Dimensão | Estado final S24 |
| --- | --- |
| Calibration Sample / selected_count | CREATED / VERIFIED, 60 |
| Annotation Packages S22 | HISTORICAL / VERIFIED |
| S23 Human Checkpoint | REJECTED FOR HUMAN RELEASE, configuration-specific; PENDING original preservado |
| S24 Reviewer Packages | CREATED / VERIFIED LOCALLY |
| Presentation Engineering Readiness | YES |
| Human Governance | PENDING HUMAN CONFIRMATION |
| S24 Human Checkpoint / Ready for Human Annotation | PENDING / NO |
| Human Annotation / Imported Human Responses | NOT PERFORMED / NONE |
| Agreement / Consensus / Scientific Evaluation | NOT CALCULATED / NOT PERFORMED / NOT PERFORMED |
| Label Guide | READY FOR CALIBRATION / NOT FROZEN |
| Calibration Corpus humano / Gold / Splits / Freeze | NOT CREATED |
| relevance-ci-v1 | DECIDED / PRE-SPECIFIED / NOT APPLIED |
| P4-01 / P5-01 | PARTIALLY IMPLEMENTED / NOT STARTED |
| S19 | ECDC_CAPACITY_UNRESOLVED |
| Commit / Push / CI remoto S24 | YES / YES / VERIFIED (software only) |

Pendentes: confirmar B real/código, independência e orientação dos dois, operação
privada e enquadramento institucional/ético quando aplicável; então decisão humana
APPROVED ou REJECTED sobre **o novo checkpoint S24**. Nenhuma promessa de cegamento
absoluto, dispensa CEP, independência estatística universal ou representatividade.
S19 continua limite de cobertura, não bloqueio à calibração selecionada. A evolução
futura de aprovação/import v2 deve ser explícita e preservar HumanAnnotation.

**Publicação posterior S24**: no fechamento local S24, commit/push/CI ainda não
haviam sido realizados. O implemento foi publicado depois em
`52255a71feb6d6db2f66d1901a83e998a8cb5372` (`feat(annotation): add S24
reviewer presentation governance`), e o workflow **Quality**
[run 37214178161](https://github.com/FernandoGT3/ARIES/actions/runs/37214178161)
concluiu com **status completed** e **conclusion success**. Essa verificação
confirma a qualidade do software versionado e não autoriza revisão humana,
Ready for Human Annotation, importação real de respostas, agreement, freeze ou P5.

### Fechamento local S24

Reabertura independente concluída para execução e replay: relatórios idênticos,
builder/ordenador bloqueados, checkpoint PENDING. **685 links/âncoras locais e zero
problemas**; diff check OK após documentação. Auditoria final após sincronização
registrada em data/s24-final-audit-v2.json; inventário histórico permanece 1873/1873
inalterado. Working tree: 19 documentos modificados + 5 arquivos novos, todos unstaged;
HEAD/origin/main local c719d0d, divergência 0/0. No fechamento local S24,
commit/push/CI ainda não haviam sido realizados; a publicação posterior foi
`52255a71feb6d6db2f66d1901a83e998a8cb5372` com workflow **Quality**
[run 37214178161](https://github.com/FernandoGT3/ARIES/actions/runs/37214178161)
concluído com **success**. A verificação não autoriza a rodada nem a decisão humana,
embora o software tenha sido publicado e validado no CI remoto.

## Rotulagem provisória por modelo — S25

### Baseline e escopo

Auditoria local inicial: main limpa, HEAD e origin/main local
`3184304642d4db33e0a9e02ce32d2e50dd5653e0`, divergência 0/0. Implementation S24
`52255a71feb6d6db2f66d1901a83e998a8cb5372`; diferença até HEAD somente registro
em development.md. CI implementation 37214178161 success lido no registro local.
CI documental 37215219361 success foi informado na tarefa pelo coordenador; não
houve consulta remota nem nova verificação independente desse run em S25.

Antes das alterações: 798 testes + 82 subtestes, Ruff/formatação/mypy/compileall,
685 links sem problemas e diff check OK. Verificador S24 reabriu integralmente
os 60 e ordens distintas, checkpoint PENDING, Ready=NO. Inventário privado
`data/s25-history-before-v1.json`: 1896 arquivos históricos fingerprintados antes
de qualquer escrita S25. Contratos/runtime S1–S24 não modificados.

[Método e ADR-033](provisional-machine-labeling-v1.md): contratos/harness próprios
machine-only; nenhuma aquisição, seleção, entrega ou inferência real. B confirmado
por instrução do coordenador, formalização institucional postergada sem dispensa.
A atualização está em documento/registro prospectivo; não altera JSON histórico S24.

### Operação offline reproduzível

A CLI aceita as seguintes fontes históricas; usar somente diretórios privados
novos em prepare/import/record-governance, pois criação é exclusiva. As flags de
escrita são opt-in, não autorizam modelo, entrega humana ou uso científico:

```sh
s25_inputs=(
  --base data/s16-pool-v1
  --audits data/s17-pubmed-v4 data/s17-ecdc-v4 data/s18-pubmed-v1
  --run data/s19-ecdc-v2
  --capacity-proof data/s20-feasibility-v1.json
  --selection data/s21-calibration-selection-v2
  --packages data/s22-annotation-packages-v2
  --s23 data/s23-preannotation-checkpoint-v1
  --rejection data/s24-s23-release-decision-v1/rejected-checkpoint.json
  --s24 data/s24-reviewer-presentation-v1
)
PYTHONPATH=src .venv/bin/python -m aries.provisional_labeling prepare \
  "${s25_inputs[@]}" --pass-id machine-pass-A \
  --output data/s25-machine-input-A-v1 --confirm-machine-only
PYTHONPATH=src .venv/bin/python -m aries.provisional_labeling prepare \
  "${s25_inputs[@]}" --pass-id machine-pass-B \
  --output data/s25-machine-input-B-v1 --confirm-machine-only
PYTHONPATH=src .venv/bin/python -m aries.provisional_labeling record-governance \
  "${s25_inputs[@]}" --output data/s25-machine-governance-v1 --confirm-machine-only
PYTHONPATH=src .venv/bin/python -m aries.provisional_labeling verify-input \
  "${s25_inputs[@]}" --pass-id machine-pass-A --output data/s25-machine-input-A-v1
PYTHONPATH=src .venv/bin/python -m aries.provisional_labeling verify-input \
  "${s25_inputs[@]}" --pass-id machine-pass-B --output data/s25-machine-input-B-v1
PYTHONPATH=src .venv/bin/python -m aries.provisional_labeling verify-governance \
  "${s25_inputs[@]}" --output data/s25-machine-governance-v1
```

Na execução S25, as mesmas APIs `load_source`, `prepare`, `inspect_request` e
`inspect_governance` foram chamadas por wrapper local temporário
`/tmp/aries_s25_run.py`, com bloqueio explícito de sockets, seletor e builders
históricos. Isso permite carregar uma vez por processo as mesmas evidências,
sem adquirir dados nem regenerar artefatos. Comandos efetivamente usados:

```sh
PYTHONPATH=src .venv/bin/python /tmp/aries_s25_run.py prepare
PYTHONPATH=src .venv/bin/python /tmp/aries_s25_run.py replay
PYTHONPATH=src .venv/bin/python /tmp/aries_s25_run.py verify
```

O replay escreve `data/s25-machine-input-replay-A-v1` e
`data/s25-machine-input-replay-B-v1`, invertendo a ordem dos diretórios de auditoria.
A verificação em novo processo bloqueia também build_request/prepare/import_pass.
Cada diretório de input tem request.json/software.json/execution.json; governança
possui governance.json/software.json/execution.json. Diretórios 0700, arquivos 0600.
Projeções mantêm as duas ordens S24 e os 60 conteúdos/referências exatos.

`import-pass` futuro exige `--inputs` (bundle verificado), `--response` e
`--generation-receipt` privados, `--pass-id`, novo `--output` e
`--confirm-machine-only`. `verify-pass` reabre o resultado; `compare` exige bundle
A em `--output` e B em `--other-pass`. Somente testes sintéticos exercitaram essas
operações nesta sessão. Não existe CLI de inferência ou promoção humana/gold.
O recibo local registra importação; datas de geração são fornecidas em recibo
separado, declaradas pelo executor e não autenticadas pelo software.

### Resultado e limites de execução

Sem executor/modelo configurado ou ferramenta de inferência textual em contextos
isolados, a alternativa autorizada foi executar somente contratos/harness e
preparação/verificação. Machine Pass A=NOT EXECUTED; Machine Pass B=NOT EXECUTED.
**Provisional Machine Labels=NOT CREATED (0 registros reais)**; relevant/irrelevant/
needs_review e comparação A/B=NOT AVAILABLE. Não confundir ausência de execução
com zero relevante ou resultado negativo. Nenhuma resposta/rationale real foi
inventada, armazenada ou exposta. Não há modelo/version/score fictício.

A finalidade futura é DEVELOPMENT-ONLY / PROVISIONAL / NOT GROUND TRUTH. O modelo
não é Reviewer A/B humano, e dois passes não fornecem independência humana. Os
60 são calibração/desenvolvimento, não teste final independente após ajustes.
Reviewer B CONFIRMED BY COORDINATOR INPUT, sem assinatura/autenticação/anotação.
Formalização DEFERRED DURING MACHINE-ONLY PROTOTYPE DEVELOPMENT, requerida antes
de dados humanos/entrega/uso externo ou operacional conforme determinação aplicável.

### Estado científico

| Dimensão | Estado S25 |
| --- | --- |
| Calibration Sample / selected_count | CREATED / VERIFIED, 60 |
| Componentes / fontes / acquisition margins | 60 / 36 PubMed + 24 ECDC / 21 + 18 + 15 + 6 |
| Human Reviewer Packages S24 | CREATED / VERIFIED / NOT DELIVERED |
| Reviewer B / Human Reviewer A | CONFIRMED FOR FUTURE HUMAN CALIBRATION / PRESERVED |
| Machine Pass A / B | NOT EXECUTED / NOT EXECUTED |
| Provisional Machine Labels | NOT CREATED |
| Human Annotation / Human Responses | NOT PERFORMED / NONE |
| Human Agreement / Consensus / Scientific Evaluation | NOT CALCULATED / NOT PERFORMED / NOT PERFORMED |
| Guide | READY FOR CALIBRATION / NOT FROZEN |
| Human Governance | PENDING FINAL RELEASE / INSTITUTIONAL FORMALIZATION DEFERRED |
| S24 Human Checkpoint / Ready for Human Annotation | PENDING / NO |
| Calibration Corpus humano / Gold / Splits / Freeze | NOT CREATED |
| relevance-ci-v1 | DECIDED / PRE-SPECIFIED / NOT APPLIED |
| P4-01 / P5-01 | PARTIALLY IMPLEMENTED / NOT STARTED |
| S19 | ECDC_CAPACITY_UNRESOLVED |
| Commit / Push / CI remoto S25 | NO / NO / NO |

### Verificação, preservação e checks finais S25

Entradas verificadas em processo separado com builders S24 e S25 bloqueados.
Replay com auditorias invertidas: requests idênticos byte a byte, mesmos hashes
lógicos; diretório e recibos temporais diferentes não alteram as entradas. A/B
preservam ordens distintas e o mesmo membership. Esta prova é de engenharia,
não de determinismo de outputs de modelo (nenhum foi gerado).

| Artefato | SHA-256 lógico |
| --- | --- |
| Request A | 4a5cf4f0fc9877727fea119819d771a91affeae4382fefd6b0eef605f0e77934 |
| Request B | 329f3cede907edc6b07c2e6cd65d7bdd1440ccbbf06de10d236607bc468df1fb |
| Snapshot src/config S25 | 6ab9e05176dee9ef9a7eec637effc220734bc0485ae5c1f9e0abd51a8da0644a |

Registro privado: data/s25-independent-verification-v1.json. Auditoria
`PYTHONPATH=src .venv/bin/python /tmp/aries_s25_audit.py` registrada em
`data/s25-final-audit-v1.json`, repetida após sincronização documental em
`data/s25-final-audit-v2.json`: **1896/1896 arquivos históricos inalterados**, 80/80
arquivos src/config S24 inalterados, **24 bancos SQLite** com integrity_check=ok e
foreign_key_check vazio, abertos mode=ro&immutable=1. Recibos/gates antigos preservados:
S23 PENDING original, rejeição de liberação S24 específica REJECTED, novo S24 PENDING.

15 arquivos nos cinco bundles S25 (entradas A/B, replay A/B, governança), todos
privados, sem response.json nem generation-receipt.json real. O scan de arquivos
versionados + novos não ignorados contra IDs/referências/hashes individuais
selecionados, títulos/textos completos e representações JSON, contato NCBI e padrões
de segredos não encontrou vazamentos. Não é garantia universal de ausência de todo
segredo possível. `git ls-files data` continua apenas data/README.md; artefatos S25
ignorados, nada staged. Nenhum texto/rationale/label individual real foi exibido.

Checks canônicos executados:

```sh
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

Resultado: Ruff OK; 161 arquivos formatados; mypy OK em 80 arquivos fonte;
**866 passed + 82 subtests passed** (115,58 s); compileall OK; **713 links/âncoras,
zero problemas**; diff check OK. Os 68 testes novos S25 são sintéticos e incluem
schemas/labels/rationale/needs_review, campos desconhecidos, membership/ordem,
troca/mistura de passes, leakage, provenance/hashes, evidências, recibos temporais,
reabertura independente, permissões/symlinks/criação exclusiva, preservação S24 e
bloqueio de operações científicas. Testes não chamam APIs ou modelos reais.

18 documentos existentes atualizados, novo método S25, cinco arquivos em
src/aries/provisional_labeling/ e tests/test_provisional_labeling.py: 25 arquivos
versionáveis alterados/novos. Nenhum runtime/teste histórico alterado; sem nova
dependência. No fechamento local, working tree permaneceu unstaged, main/HEAD/
origin/main local era 3184304, divergência 0/0; naquele momento ainda não havia
commit/push/tag/merge/release/CI remoto S25.

### Publicação posterior S25 — implementação VERIFIED

Após o fechamento local, a implementação S25 foi publicada normalmente em
origin/main como `5ec2d21f82f62d831d45af212c17e3d899af42dd`, com a mensagem
`feat(annotation): add S25 provisional machine labeling harness`. O workflow
**Quality** [run 37222802163](https://github.com/FernandoGT3/ARIES/actions/runs/37222802163)
foi consultado no SHA exato: `headSha` correspondente, status **completed**,
conclusion **success**, criado em 2026-10-04T18:02:03Z e atualizado em
2026-10-04T18:05:28Z.

Esta publicação e o CI remoto verificam somente o incremento técnico e não
alteram qualquer estado científico: Machine Pass A/B continuam NOT EXECUTED,
Provisional Machine Labels NOT CREATED, OQ-002 OPEN, S24 PENDING, Ready for
Human Annotation=NO, Guide NOT FROZEN, P4-01 PARTIALLY IMPLEMENTED, P5-01 NOT
STARTED e S19 ECDC_CAPACITY_UNRESOLVED. A documentação deste registro é feita
em commit posterior exclusivamente documental; seu próprio SHA e CI serão
verificados e reportados separadamente, sem tentar embutir seu hash no conteúdo.

## Executor local e seleção prospectiva — S26

### Repository Audit / baseline

Início em main limpa, HEAD=origin/main local
`1273cc41225cb56c43c9c6d2863630792148e3f4`, divergência 0/0, nada staged.
Implementation S25 `5ec2d21f82f62d831d45af212c17e3d899af42dd`; diferença até HEAD
somente publicação documental. Quality 37222802163 completed/success consta do
registro local acima, sem consulta remota nesta sessão. A frase AGENTS “S25 local
sem commit/push/CI” descrevia fechamento local anterior; preservada como histórico,
com publicação posterior explicitada. Não foi inventado CI documental ausente.

Antes de qualquer alteração de implementação, os checks canônicos reproduziram
**866 passed + 82 subtests**, Ruff OK, 161 arquivos formatados, mypy 80 fontes,
compileall OK, 713 links/âncoras e zero problemas, diff check OK. Sessões temporárias
anteriores não estavam disponíveis após interrupção; checks foram reexecutados,
sem aquisição/rede. Nenhum arquivo inesperado na árvore.

Reabertura S20–S25 por verificadores históricos, sem regeneração: seleção e pacotes
válidos, ordens S24 distintas, entradas S25/replays idênticos por passe, governança
S25 ligada ao checkpoint S24 PENDING. Snapshot S25 original tem **85 arquivos
src/config**; runtime anterior não foi modificado. Inventário exclusivo
`data/s26-history-before-v1.json` fingerprintou **1915 arquivos privados históricos**
antes de qualquer escrita S26 de implementação/dados.

### Implementação e decisão

[ADR-034/contrato canônico](machine-executor-and-model-selection-v1.md): novo port
machine_executor/, descriptor/capabilities/configuração, G1–G12, preflight,
proveniência, plano, ranking e verificador independente; JSON privado/CLI sem
inferência real. Nenhuma dependência adicionada, nenhuma escolha de modelo/backend.
20 fixtures sintéticas independentes dos 60; oráculo de engenharia por regra/span,
com limitações explícitas. OQ-002 PARTIALLY RESOLVED, nunca CLOSED integralmente.

O procedimento está pré-especificado antes de qualquer benchmark real. O registro
local não possui candidatos e não é um plano executável fictício: status
**PRE_SPECIFIED_NO_CANDIDATES**. Candidatos/configurações concretos exigirão novo
plano congelado/ancorado antes de seus resultados. Todos os resultados sintéticos
ficam restritos aos testes; não há resultado vencedor/modelo real nesta sessão.

### Artefatos locais e reprodução

Registro privado, criação exclusiva 0600 / diretórios 0700:

- data/s26-preflight-v1.json: inventário stdlib, UNAVAILABLE/EXECUTOR_UNAVAILABLE,
  nenhuma carga/smoke real; GPU/VRAM desconhecidas, não zero inventado.
- data/s26-plan-specification-v1.json: candidates=[], hardware observado,
  commit-base e hash src/config exato.
- data/s26-procedure-v1 e data/s26-procedure-replay-v1: plan.json, software.json,
  execution.json; bytes do plano iguais, recibos temporais distintos.
- data/s26-freeze-anchor-v1.json: âncora preservada fora do bundle, anterior a qualquer
  benchmark real. Hash não é assinatura ou atestado de autoria/cronologia independente.
- data/s26-final-audit-v1.json: reabertura/preservação/bancos/privacidade agregadas.

| Identidade agregada | SHA-256 |
| --- | --- |
| Procedimento | `8e6c0cba3611d98b1cc6375e30ee091ee062a59b1b56f0372db6ab881e890897` |
| Benchmark sintético | `042c38c314c7def5d85a218aec680dceb6efeb7061380d6df9d57cc9131867d6` |
| Plano sem candidatos / replay | `cb7ea360b29590ffd71e35fdc524f9d56b44f58818afafdab5a25bb316a36fb2` |
| Snapshot src/config S26 | `553b7c0d9968c621ddb75ff519f80120d78d0cdc274da15859421bbbb3641cd5` |

Snapshot registra HEAD-base 1273cc4 e dirty=true, não um implementation commit S26.
Nenhum hash individual dos selecionados foi publicado. Registros antigos não foram
reescritos para aceitar arquivos novos; verificadores usam cópias temporárias dos
arquivos src/config registrados, conferidos byte a byte.

CLI de inspeção atual (executável sem rede/modelo):

```sh
PYTHONPATH=src .venv/bin/python -m aries.machine_executor describe
PYTHONPATH=src .venv/bin/python -m aries.machine_executor preflight
PYTHONPATH=src .venv/bin/python -m aries.machine_executor verify-plan \
  --plan data/s26-procedure-v1 \
  --expected-plan-sha256 cb7ea360b29590ffd71e35fdc524f9d56b44f58818afafdab5a25bb316a36fb2
PYTHONPATH=src .venv/bin/python scripts/verify_s26_history.py
```

A auditoria sem argumento final é somente leitura. Um argumento de saída opcional
cria relatório novo 0600 e recusa existente. Ela bloqueia sockets/seletores/builders,
reabre S20–S25, confere inventário e SQLite mode=ro&immutable=1, procura vazamento em
arquivos versionados/novos não ignorados e exige HEAD-base e zero staged de S26.
Depois de versionamento futuro, essa guarda de HEAD exige o checkout histórico
correto; não adaptar recibos para fazê-los passar na árvore nova.

Operações de escrita são opt-in. Exemplo de replay em **destino novo**:

```sh
PYTHONPATH=src .venv/bin/python -m aries.machine_executor create-plan \
  --specification data/s26-plan-specification-v1.json \
  --output data/s26-procedure-another-replay \
  --confirm-private-write
```

O comando compara commit/snapshot fornecidos com o software corrente antes da escrita.
`validate-descriptor --input` e `inspect-candidate --input` leem JSON privado 0600.
`verify-result --plan --expected-plan-sha256 --result` reabre plano/recibos/runs e
resultado, sem chamar executor/selector. Nenhum resultado real existe para esse
comando nesta sessão; foi exercitado somente com fixtures. Não existe comando infer.

### Verificação local e preservação

A reabertura independente bloqueou builders; plano/replay lógico iguais em pastas
novas, timestamps/recibos separados. Suíte nova cobre descriptor/capabilities,
12 gates individualmente FAIL/UNKNOWN, falhas múltiplas, âncora externa contra
corrupção rehasheada, campos/membership/schedule, provenance/model/runtime/artefatos,
qualidade antes de custo, desempate, ordem dos runs, direitos S22/S25, spans/rationale,
privacidade e bloqueio de executor/dados reais antes da chamada.

Auditoria S26: **1915/1915 históricos**, **85/85 src/config S25** intactos;
**24 bancos** integrity_check=ok / foreign_key_check vazio. Pool **702/103**,
seleção **60/60 componentes**, **36 PubMed/24 ECDC**, margens **21/18/15/6**.
S24 PENDING, Ready=NO; replay das entradas S25 preservado, labels reais=0.
Scan de IDs/referências/hashes individuais, títulos/textos completos e representações
JSON, mais padrões de chaves/segredos: zero achados. Scan não prova ausência universal
de qualquer segredo. `git ls-files data` contém apenas data/README.md; novos dados
S26 ignorados. Rede bloqueada na auditoria e suíte; nenhum modelo/runtime baixado,
instalado ou executado, nenhuma transmissão de documento real.

Checks canônicos de fechamento:

```sh
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

Resultado executado: **977 passed + 82 subtests passed** (119,05 s), incluindo
111 testes novos S26. Ruff check OK; format **174 arquivos**; mypy **89 fontes**;
compileall OK. O primeiro check de links encontrou cinco âncoras S26 enquanto esta
seção ainda estava sendo escrita; corrigido pelo documento concluído e rechecado
no fechamento abaixo, sem alterar runtime ou reexecutar testes desnecessariamente.

### Estado humano/científico e continuação

Machine Executor Architecture IMPLEMENTED / VERIFIED LOCALLY (contratos/fixtures).
Model Selection Procedure PRE-SPECIFIED / FROZEN BEFORE REAL BENCHMARK.
Concrete Backend/Model NOT SELECTED; Real Candidate Benchmark NOT EXECUTED.
Machine Pass A/B NOT EXECUTED; Real Provisional Labels NOT CREATED.
Human Annotation/Consensus/Scientific Evaluation NOT PERFORMED;
Human Agreement NOT CALCULATED; corpus humano/gold/splits/freeze NOT CREATED.
Guia READY FOR CALIBRATION / NOT FROZEN; relevance-ci-v1 NOT APPLIED.
S24=PENDING, Ready=NO; B confirmado pelo coordenador, A preservado, formalização
institucional postergada no escopo S25, não waiver. P4 parcial/P5 NOT STARTED;
S19 ECDC_CAPACITY_UNRESOLVED preservado.

Próximo: provisionamento/preflight autorizado e evidências de gates, plano concreto
antes do benchmark, decisão determinística/novo ADR vencedor antes dos passes reais.
Nenhum pacote humano entregue, aprovação, inferência real ou avaliação nesta etapa.
Working tree S26 permanece unstaged; sem commit/push/tag/merge/release/CI remoto.

### Fechamento local S26

Reabertura em processos CLI novos confirmou ambos os bundles com a âncora preservada,
sem builder, candidato ou inferência. Relatório final após sincronização documental:
`data/s26-final-audit-v2.json`, mesmas invariantes e zero achados de vazamento.
**747 links/âncoras locais, zero problemas; git diff --check OK.**
Todos os checks canônicos concluídos no alcance descrito acima; sem CI remoto S26.

**33 arquivos versionáveis alterados/novos, todos unstaged:** 19 documentos existentes
(AGENTS.md, ARCHITECTURE.md, CHANGELOG.md, README.md, src/README.md, tests/README.md,
docs/01-project-overview.md, docs/03-requirements.md, docs/06-data-pipeline.md,
docs/07-llm-strategy.md, docs/09-data-model.md, docs/10-evaluation.md, docs/14-roadmap.md,
docs/15-decisions.md, docs/development.md, docs/open-questions.md,
docs/provisional-machine-labeling-v1.md, docs/technology-stack.md, docs/traceability.md);
14 arquivos novos: nove Python em src/aries/machine_executor/, dois testes
(test_machine_executor.py e test_machine_executor_rights.py),
scripts/verify_s26_history.py, config/model-selection-benchmark-v1.json e o documento
canônico machine-executor-and-model-selection-v1.md. Nenhum runtime histórico alterado.

HEAD e origin/main local continuam 1273cc4, divergência 0/0, staged=0.
No fechamento local, **commit realizado=NO; push realizado=NO; CI remoto S26
executado/verificado=NO**.

### Publicação posterior S26 — implementação VERIFIED

Após o fechamento local, a implementação S26 foi publicada normalmente em
origin/main como `77f46143d8cc170284726732c6531a4351abb55b`, com a mensagem
`feat(machine-executor): add S26 prospective local model selection`. O workflow
**Quality** [run 37316630724](https://github.com/FernandoGT3/ARIES/actions/runs/37316630724)
foi consultado no SHA exato: `headSha` correspondente, branch `main`, status
**completed**, conclusion **success**, criado em 2026-10-05T13:25:07Z e atualizado
em 2026-10-05T13:27:38Z.

Esta publicação e o CI remoto verificam somente o incremento técnico. OQ-002
permanece **PARTIALLY RESOLVED**; backend/model/runtime/artefato continuam NOT
SELECTED; benchmark real, Machine Pass A/B e labels reais continuam NOT EXECUTED /
NOT CREATED. S24 permanece PENDING, Ready for Human Annotation=NO, Guide NOT
FROZEN, P4-01 PARTIALLY IMPLEMENTED, P5-01 NOT STARTED e S19
ECDC_CAPACITY_UNRESOLVED. O commit documental desta atualização e seu CI serão
verificados separadamente, sem embutir o próprio SHA no conteúdo.

## Provisionamento prospectivo de candidatos — S27

**Escopo:** [ADR-035/contrato](machine-executor-candidate-provisioning-v1.md), P4-01
parcial. Auditoria inicial main limpa; HEAD=origin/main=
`643ce6ac0f44b52b0e14990b694a6c23f762520e`, divergência 0/0 após fetch.
S26 implementation `77f46143d8cc170284726732c6531a4351abb55b`; Quality 37316630724
success conforme registro local. CI documental 37317430180 success informado na
solicitação, sem nova consulta remota nesta tarefa. No fechamento local, nenhum CI
S27 havia sido disparado.

### Método antes do host

Cenário A confirmado: review_errors S26 é mismatch, não frequência de abstenção.
Envelope v2 usa needs_review_mismatch_count. Gates/proveniência antes de aceitação
mínima; zero erros críticos, malformed/falhas e nas quatro dimensões semânticas
sobre todos os canários. Nenhum elegível → NO_ELIGIBLE_WINNER, winner=null.
Política foi fixada antes de inventário, download ou inferência, com hash
`4a19060e515024830698b318a068a02caa54590a89d9435e5d9a943f243217ec` em
`data/s27-method-anchor-v1.json`. Não é uma meta científica populacional.

### Host e candidatos

Inventário privado `data/s27-host-v1.json`, obtido por:

```bash
PYTHONPATH=src .venv/bin/python scripts/inventory_s27_host.py data/s27-host-v1.json
```

Ubuntu 24.04.5 LTS, kernel 7.0.0-38-generic, x86_64; Intel Core Ultra 9 185H,
16 cores/22 CPUs lógicas, afinidade 22. RAM total 16.090.456.064 bytes, disponível
6.880.559.104; swap total 4.294.963.200, livre 4.294.930.432. Disco ext4 livre
54.013.939.712 bytes. Python 3.12.3, GCC/G++ 13.3.0, make 4.3, util-linux 2.39.3,
bubblewrap 0.9.0. cmake/ninja, ollama/llama-cli/llama-server e ferramentas de GPU
consultadas não estavam instalados. GPU Intel 8086:7d55/i915; VRAM e aceleração
utilizável UNKNOWN. Limites cgroup de memória/CPU não expostos nos caminhos lidos.
Nenhum hostname, serial, usuário, MAC ou IP pessoal foi coletado.

Dois candidatos prospectivos, sem ranking semântico: SmolLM2-1.7B-Instruct e
Qwen2.5-1.5B-Instruct Q4_K_M de repositórios oficiais, ambos Apache-2.0. Pesos de
1.055.609.536 e 1.117.320.736 bytes. Runtime llama.cpp b11429 CPU/MIT,
commit d81235049384534c167caea52b85a694f6103d14. Revisions, URLs, licenças e digests
no contrato canônico e em `data/s27-sources-v1/`, com intenção prospectiva em
`data/s27-provisioning-intent-v1.json` antes do download. Metadados oficiais foram
consultados por APIs Hugging Face/GitHub e HTTPS, sem envio de documentos.
Downloads por urllib em arquivos exclusivos 0600, tamanho/SHA-256 conferidos antes
de extração segura do runtime. Nenhum peso convertido, treinado ou ajustado.
Arquivos em `data/s27-provisioned-v1/`; nenhuma dependência Python nova.

### Preflight real, exclusivamente técnico

Adapter `LocalCPUPreflightExecutor` implementa o port S26 e aceita somente o probe
fixo S27. Nenhum documento ou caso do benchmark é passado ao modelo. Perfil comum
pré-especificado em profile.py e contrato canônico. Comando final executado:

```bash
PYTHONPATH=src .venv/bin/python scripts/run_s27_preflight.py \
  --output data/s27-preflight-v2 --confirm-preflight
```

Este comando precisou de permissão da ferramenta para criar o namespace bubblewrap;
a revisão automática expirou uma vez antes de iniciar o processo, e a repetição
única foi aprovada. A inferência permaneceu sem rede e sem filesystem do corpus.
O bloqueio de NETLINK no sandbox externo não foi apresentado como falha do modelo.

Seis probes v1 iniciais PASS foram preservados. Na revisão faltava vínculo ao
software nesses recibos; seis probes v2 repetiram exatamente os mesmos parâmetros,
prompt e pesos, acrescentando snapshot antes da execução. Nenhum ajuste por outputs.
V2 ocorreu entre 2026-10-05T23:25:41Z e 23:26:05Z:

| Candidato | Probes v2 | Pico RSS observado | Duração do processo por probe |
|---|---:|---:|---:|
| SmolLM2 | 3 PASS | 3.484.491.776 bytes | 2.613–2.907 ms |
| Qwen2.5 | 3 PASS | 2.070.372.352 bytes | 2.530–2.754 ms |

Seeds/repetições: (11,0), (11,1), (29,0), processos distintos. Igualdade de outputs
nos três probes de cada candidato; sem promessa de estabilidade geral, replay entre
hosts ou qualidade. Parâmetros/seed aceitos nos logs, n_ctx=8192, JSON válido, EOG,
exit=0, unload/reload pelo encerramento dos processos. GPU não utilizada. Isolamento:
somente lo, conexão externa ENETUNREACH, corpus ausente, sem fallback. OOM/crash
reais e contexto cheio não foram deliberadamente testados; falhas são cobertas por mocks.

### Freeze e verificação independente

```bash
PYTHONPATH=src .venv/bin/python scripts/freeze_s27_plan.py \
  --preflight data/s27-preflight-v2 --output data/s27-candidate-plan-v1 --confirm-freeze
PYTHONPATH=src .venv/bin/python scripts/freeze_s27_plan.py \
  --preflight data/s27-preflight-v2 --output data/s27-candidate-plan-replay-v1 \
  --reverse-candidates --confirm-freeze
```

Uma invocação antecipada de freeze foi recusada por recibos ainda ausentes, antes
de criar bundle. Após conclusão dos seis probes, ambos os freezes/reaberturas
passaram. Nenhum artefato congelado foi sobrescrito.

Plano concreto: `machine-model-selection-plan-v2`, `s27-concrete-candidates-v1`.
Âncora externa `data/s27-freeze-anchor-v1.json`, hash lógico
`c49402154b91508771eb0117d5d8c2c3081ce14ffc37b6549831ec914ee68c19`.
Snapshot dos 101 arquivos src/config:
`baed9846e360d625f41357893cb2a1b1d9247be1dd0c62adaad9756bc08d58ea`.
HEAD ainda baseline S26; dirty=true esperado porque S27 não foi publicado.

Reabertura verifica descriptors, config, artefatos/digests, licenças, hardware,
preflights, proveniência, método/benchmark, membership e âncora. Replay invertendo
entrada preservou objetos JSON, membership, ordem e hash lógico; recibos/timestamps
mudaram. Bytes serializados do plano diferem apenas na ordem de chaves dos mapas.
O primeiro auditor detectou a diferença ao exigir igualdade de bytes; foi corrigido
para o contrato canônico de igualdade lógica, com teste específico e diagnóstico
`serialized_plan_bytes_equal=false`. Ambos os bundles originais foram preservados.

Reprodução local reusa o dossiê privado fixado; os scripts não redescobrem candidatos
nem baixam automaticamente modelos. Outro host exige novo inventário, preflight e
plano/âncora antes de resultados. Mudanças no software congelado também exigem nova
versão/âncora, sem editar o plano existente. O driver real ainda precisa integração
em tarefa própria; o adapter S27 não aceita benchmark ou passes.

### Checks e preservação

Inventário antes das escritas: `data/s27-history-before-v1.json`, 1.927 arquivos
históricos, hash `cba0492fb8b23135eed96e04f87e1c6f703fda6fd9ee535902f69fd6639e2eea`.
Comando de auditoria final:

```bash
PYTHONPATH=src .venv/bin/python scripts/verify_s27_history.py data/s27-final-audit-v1.json
```

O auditor invoca o verificador histórico S26 sem editar seu arquivo, adaptando
somente a expectativa de HEAD publicada e a exclusão dos novos arquivos S27.
S26 reaberto também em snapshot exato próprio. SQLite em mode=ro/immutable=1;
integrity_check e foreign_key_check; scan privado agregado, sem mostrar textos/IDs.
Resultados finais e suíte canônica são registrados abaixo após sua conclusão.

### Estado científico e próxima etapa

OQ-002 PARTIALLY RESOLVED — CANDIDATE SET AND PLAN FROZEN / WINNER PENDING BENCHMARK.
Candidate Provisioning/Preflight/Concrete Plan VERIFIED LOCALLY. Nenhum benchmark
real, vencedor, passe A/B ou label real. S24 PENDING, Ready for Human Annotation=NO;
Reviewer A/B, independência, orientação e governança S25 preservados. Guide READY
FOR CALIBRATION / NOT FROZEN. Human Annotation NOT PERFORMED, Human Agreement NOT
CALCULATED, Scientific Evaluation NOT PERFORMED, gold/splits/freeze NOT CREATED,
relevance-ci-v1 NOT APPLIED; P4 PARTIALLY IMPLEMENTED, P5 NOT STARTED, S19 UNRESOLVED.

Próximo incremento técnico: integração do driver e benchmark prospectivo autorizado,
pré-especificação mantida, nova âncora se software mudar; NO_ELIGIBLE_WINNER é válido.
Nenhuma etapa autoriza entrega humana ou passes automaticamente.
**No fechamento local S27: sem commit, push, tag, merge, release ou CI remoto.**

### Fechamento local S27

Auditoria final `data/s27-final-audit-v1.json`: S27_FINAL_AUDIT_VERIFIED,
1.927 arquivos históricos inalterados; 95 arquivos src/config S26 inalterados;
24 bancos SQLite íntegros, zero violações de FK; dois planos S26 e dois S27 reabertos.
Pool 702 materializados/103 elegíveis, seleção 60/60 componentes, fontes 36/24,
margens 21/18/15/6 preservadas. Zero achados no scan de conteúdo privado/segredos.
Somente data/README.md é rastreado; modelos, IDs/documentos, recibos e outputs técnicos
continuam ignorados. Diretórios S27 0700; arquivos 0600, executáveis do runtime 0700;
links internos do runtime confinados à árvore provisionada. Diretório data/ legado
não foi reconfigurado nem artefatos históricos tiveram permissões alteradas.

Reabertura adicional dos dois planos reais passou com create_concrete_plan,
create_plan S26, select_method e accepts substituídos por funções que lançam erro:
o caminho de verificação não chamou builder, selector ou aceitação principal.

Suíte final canônica executada:

```bash
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

**Resultados:** Ruff OK; 188 arquivos formatados; mypy OK em 95 fontes;
**1.063 passed + 82 subtests passed**, 127,05 s; compileall OK;
**772 links/âncoras locais, zero problemas**; diff --check OK.
S27 acrescentou 86 testes. Uma falha inicial nos mocks de subprocesso foi corrigida
isolando também o snapshot Git no teste; timeout/crash/cancelamento então passaram.
Nenhum download/modelo real foi executado por pytest.

**30 arquivos versionáveis, todos unstaged:**

- 16 modificados: AGENTS.md, ARCHITECTURE.md, CHANGELOG.md, README.md;
  docs/01-project-overview.md, docs/07-llm-strategy.md, docs/10-evaluation.md,
  docs/14-roadmap.md, docs/15-decisions.md, docs/development.md,
  docs/open-questions.md, docs/technology-stack.md, docs/traceability.md;
  src/README.md, tests/README.md, scripts/README.md.
- 14 novos: docs/machine-executor-candidate-provisioning-v1.md;
  scripts/inventory_s27_host.py, scripts/run_s27_preflight.py,
  scripts/freeze_s27_plan.py, scripts/verify_s27_history.py;
  src/aries/candidate_provisioning/{__init__,method,local,profile,plan,verification}.py;
  tests/test_candidate_provisioning.py, tests/test_candidate_local.py,
  tests/test_candidate_plan.py.

HEAD/origin-main observado permanecem 643ce6a, divergência 0/0; staged=0.
S27 Candidate Provisioning = COMPLETED / VERIFIED LOCALLY no escopo de candidatos,
preflight e plano prospectivo. Benchmark driver, decisão de vencedor e passes são
etapas posteriores; nenhuma garantia de qualidade científica ou determinismo universal.
**No fechamento local: Commit=NO; push=NO; merge/tag/release=NO; CI remoto S27=
NOT EXECUTED/NOT VERIFIED.**

### Publicação posterior S27 — implementation VERIFIED

Após o fechamento local, a implementação S27 foi publicada normalmente em
origin/main como `e7a6171e7d4c3b1e407154ba3505d9b30cea8a33`, com a mensagem
`feat(executor): provision S27 candidates and freeze plan`, criada em
2026-10-06T09:55:12-03:00. O workflow **Quality** [run 37466845935](https://github.com/FernandoGT3/ARIES/actions/runs/37466845935)
foi consultado no SHA exato, branch `main`, status **completed**, conclusion
**success**, criado em 2026-10-06T12:55:35Z e atualizado em 2026-10-06T12:59:11Z.

O commit e o CI verificam somente o provisionamento/preflight técnico e o plano
concreto congelado. SmolLM2 e Qwen continuam **CANDIDATES**, nenhum vencedor foi
selecionado, o benchmark real permanece NOT EXECUTED, OQ-002 permanece PARTIALLY
RESOLVED, Machine Pass A/B continuam NOT EXECUTED e labels reais NOT CREATED. S24
permanece PENDING, Ready for Human Annotation=NO, Guide NOT FROZEN, P4-01
PARTIALLY IMPLEMENTED, P5-01 NOT STARTED e S19 ECDC_CAPACITY_UNRESOLVED. O commit
documental desta atualização e seu CI serão verificados separadamente, sem embutir
o próprio SHA no conteúdo.

## Benchmark local prospectivo — S28

Método: [ADR-036/contrato](machine-model-benchmark-and-selection-v1.md).
Sessão local 2026-10-06; no fechamento local não havia commit/push/tag/merge/release/
CI remoto autorizado.

### Auditoria e sequência anterior aos casos

- `main` inicialmente limpa, HEAD/origin/main
  `68485602343ed2f275d23966f6d4590b680c75fd`; `git fetch origin main` executado,
  divergência `0 0`. Implementation S27 `e7a6171e7d4c3b1e407154ba3505d9b30cea8a33`.
- Quality 37466845935 success consta no registro S27 local. Quality documental
  37468231584 success foi informado pela tarefa; não houve consulta/verificação
  remota nova de CI nesta sessão. Isso não é CI S28.
- Inventário prévio exclusivo `data/s28-history-before-v1.json`: 2046 arquivos,
  fingerprint `7f3a3a433f06e757f3efcab954f790e33a32ece982e2855e4b8311dce2d73caf`.
  Todos os 101 arquivos source/config S27, evidências, 15 arquivos de sistema e
  60 entradas de runtime conferidos antes dos novos probes.
- Dois bundles S27 reabertos pelo verificador original, com software exato em
  cópia temporária, builders/selector/accepts e rede bloqueados:
  CONCRETE_PLAN_VERIFIED, dois candidatos, nenhum benchmark S27. Original preservado.
- 173 testes focados passaram antes dos probes; ruff/format passaram,
  mypy: 100 arquivos. Probes CPU técnicos distintos dos 20/60 passaram nos dois
  modelos. Nenhuma biblioteca Python adicionada.
- Inventário S28: RAM total 16.090.456.064 bytes, disponível 7.270.035.456;
  swap livre 2.823.892.992; disco livre 47.496.552.448. Intel integrado i915,
  VRAM UNKNOWN. Disponibilidade é observação temporal, não reserva de recursos.

### Binding e serialização anteriores às respostas

- S27 logical plan: `c49402154b91508771eb0117d5d8c2c3081ce14ffc37b6549831ec914ee68c19`.
- S28 binding: `7e69ea243a4322b77788a6bdb58ed1005669ce12c38a7331f3edff6a69eb9c01`.
- S28 arquivo canônico: `883fda5a55452604631ccd55b2541adfdb4b188c535dffb145dc3f75f93d7750`.
- Método interno S28: `f177914cc3f5a2a8bc6808e1aa982a02cf8635158166f76401275e2a0e390ab5`.
- Source/config S28: 106 arquivos,
  `7b4b313b617be7850249cc49017cc6c61225d8dc329d7861cc4e826bf77227a6`;
  três scripts S28 vinculados separadamente no manifesto.
- Âncora externa criada `2026-10-06T18:44:56.813262+00:00`, antes do diretório de
  resultados. Reabertura com build_binding/driver/selector/rede bloqueados passou.
- `data/s28-execution-binding-v1` e `data/s28-execution-binding-replay-v1` produziram
  bytes idênticos; mapas de probes em ordem inversa. Recibos/instantes/pastas diferem
  fora do manifesto. Não houve reserialização de S27.

### Comandos operacionais

Executados na raiz; modelos/pesos e todos os artefatos de execução permanecem
ignorados no Git. `run` é irrepetível no mesmo destino e exige confirmação opt-in.
No ambiente da sessão, probes/run precisaram da permissão do executor externo para
criar namespaces bubblewrap; o modelo continuou sem rede e sem corpus montado.

```sh
PYTHONPATH=src .venv/bin/python scripts/inventory_s27_host.py data/s28-host-v1.json
PYTHONPATH=src .venv/bin/python scripts/run_s28_benchmark.py probes --confirm-local-synthetic-only
PYTHONPATH=src .venv/bin/python scripts/run_s28_benchmark.py freeze --confirm-local-synthetic-only
PYTHONPATH=src .venv/bin/python scripts/run_s28_benchmark.py run --confirm-local-synthetic-only
```

A reabertura original S27 foi inicialmente executada por script temporário, agora
preservado em `scripts/reopen_s28_predecessor.py`. Não gera inferência, não modifica
originais e remove sua cópia temporária. Verificação final/replay e auditoria:

```sh
PYTHONPATH=src .venv/bin/python scripts/run_s28_benchmark.py verify --confirm-local-synthetic-only
PYTHONPATH=src .venv/bin/python scripts/reopen_s28_predecessor.py
PYTHONPATH=src .venv/bin/python scripts/verify_s28_history.py
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

Os comandos de verificação/replay e preservação acima passaram após a execução.
Raw outputs por tentativa em `data/s28-benchmark-v1/attempts/`; manifesto e recibo
foram gravados após as 240 tentativas e a verificação inicial. Reabertura posterior
independente também passou, com selector/aceitação principal/driver bloqueados.


### Resultados observados e decisão

Execução de `2026-10-06T18:45:28.862710+00:00` a
`2026-10-06T19:28:46.786478+00:00`; Qwen primeiro, depois SmolLM2, conforme ordem
canônica S27. 20 casos × 3 seeds × 2 repetições em cada candidato. Nenhum retry,
reparo, tuning, aquisição ou inferência sobre os 60. Todos os 240 processos
completaram, com evidência local de isolamento e sem timeout/crash.

| Contador canônico | Qwen2.5-1.5B Q4_K_M | SmolLM2-1.7B Q4_K_M |
| --- | ---: | ---: |
| Tentativas | 120 | 120 |
| Respostas válidas no contrato | 44 | 0 |
| critical | 76 | 120 |
| malformed | 76 | 120 |
| classification_errors | 32 | 0 |
| needs_review_mismatch_count | 4 | 0 |
| evidence_errors | 44 | 0 |
| rationale_errors | 32 | 0 |
| same_seed_divergences | 0 | 0 |
| cross_seed_divergences | 40 | 38 |
| failures (evidência de custo ausente) | 120 | 120 |
| Falhas de processo / timeout | 0 | 0 |
| Elegível | NO | NO |
| Rank | null | null |

**Interpretação obrigatória:** `malformed` S26 inclui violações do contrato, não
apenas JSON sintaticamente inválido. Diagnóstico posterior, sem alteração das
respostas/método: Qwen teve 46 violações de acoplamento label/needs_review e 30 de
evidência; SmolLM2 teve 100 e 20, respectivamente. Nenhuma resposta Smol passou a
validação: seus zeros em erros semânticos não significam acerto ou vantagem. Nos
44 outputs Qwen válidos, 40 tinham expected=false/predicted=false e quatro
expected=true/predicted=false; a frequência bruta needs_review=true (46 Qwen,
zero Smol) **não** entrou no ranking. Os testes verificam também abstenção correta.

`failures=120` em ambos deriva de VRAM ausente em cada tentativa. Não representa
120 crashes. As violações critical/malformed já bastariam para reprovação mesmo
sem esse bloqueio de custo. Agregados canônicos RAM/VRAM/latência/throughput são
null conforme regra de custos completos S26. Observações individuais preservadas:

| Diagnóstico operacional, fora do ranking | Qwen | SmolLM2 |
| --- | ---: | ---: |
| Maior peak RSS observado, bytes | 2.143.432.704 | 3.550.334.976 |
| Média wall time por processo, ms | 8.736,173 | 10.936,357 |
| Soma CPU user, s | 5.182,267 | 6.763,252 |
| Soma CPU system, s | 183,051 | 207,653 |
| VRAM medida | UNKNOWN | UNKNOWN |

Custos dependem do host não exclusivo e incluem inicialização do processo; não são
benchmarks universais das famílias. Tamanho dos artefatos: 1.117.320.736 bytes Qwen,
1.055.609.536 Smol. Modelos/runtime/digests/configurações continuam os do plano S27.

Resultado lógico:
`571bb3b7034d80453673526ce44fed131051e6c4d055eb72a2c39119d2783f44`.
**NO_ELIGIBLE_WINNER**, eligible set=[], ordered_candidates=[], winner=null.
Não existe ranking entre reprovados. `real_pass_authorized=false`.

### Reabertura, replay e preservação

- Verificador S28 recompôs todos os 240 registros desde stdout/stderr, checou
  identidade, input/prompt/schema, proveniência, métricas, aceitação e decisão.
  Driver, builders, selector, accepts, cálculo principal e rede bloqueados no
  comando de verificação; nenhuma inferência durante replay.
- Ordem inversa dos registros produziu a mesma decisão; recomposição do resultado
  gerou os mesmos bytes do manifesto. Os recibos temporais continuam externos.
- Âncora adicional externa do resultado em `data/s28-final-result-anchor-v1.json`
  retém hashes do resultado e recibo; não substitui a âncora prévia da execução.
- Reabertura dos dois planos S27 pelo verificador/software original passou novamente,
  sem regeneração ou alteração do plano/âncora histórica.
- Auditoria histórica: 2046 arquivos prévios intactos; auditor S20–S25 recomposto
  conferiu 1915 arquivos e 85 source/config históricos, 24 bancos SQLite íntegros,
  pool 702/103, seleção 60/60 componentes, margens 36/24 e 21/18/15/6, requests A/B
  preservados, S24 PENDING, zero labels reais e zero vazamentos privados detectados.
- Somente README permanece versionado sob `data/`; novos resultados/modelos/IDs
  selecionados continuam fora do Git. Nada staged; baseline permanece `6848560`.

### Escalada e questões abertas

A regra ancorada acionou `ESCALATION_REQUIRED_NEW_PROSPECTIVE_PLAN`; estado operacional
registrado: **ESCALATION_REQUIRED_NOT_EXECUTED_NO_FORCED_WINNER**.
Pesquisa pública de viabilidade, sem download/execução de modelo maior, em
`data/s28-larger-model-research-v1.json`; decisão em
`data/s28-escalation-decision-v1.json`.

OpenAI Docs recomenda ≥16 GB de VRAM/memória unificada para gpt-oss-20b e menciona
CPU mais lenta ([guia local](https://developers.openai.com/cookbook/articles/gpt-oss/run-locally-ollama)).
O caminho Transformers MXFP4 descreve ~16 GB VRAM em hardware compatível, com
BF16 ~48 GB ([guia Transformers](https://developers.openai.com/cookbook/articles/gpt-oss/run-transformers));
isso não mede o runtime llama.cpp deste host. A página do modelo declara Apache-2.0
([modelo](https://developers.openai.com/api/docs/models/gpt-oss-20b)). Com 7,27 GB de
RAM disponível e VRAM desconhecida, capacidade suficiente **não foi demonstrada**.
Não se afirma impossibilidade em outro host/configuração. Sem artefato exato
provisionado, preflight ou segundo plano/âncora: gpt-oss-20b NOT EVALUATED / NOT SELECTED.
Llama não incluído. O bloqueio de instrumentação também exige tratamento prospectivo.

OQ-002 = PARTIALLY RESOLVED / ESCALATION REQUIRED. Próximo incremento: demonstrar
capacidade/instrumentação e definir eventual segunda fase com novo plano/âncora,
sem reescrever esta reprovação nem ajustar casos/limiares a posteriori. O context
gate dos 60 continua PENDING e exige tokenizer real/contexto efetivo sem truncamento.
Nenhum passe real deve decorrer automaticamente da decisão deste benchmark.

### Estado humano/científico e versionamento

S24 PENDING; Ready for Human Annotation=NO; Human Annotation/Consensus/Scientific
Evaluation NOT PERFORMED; Human Agreement NOT CALCULATED. Guide READY FOR CALIBRATION /
NOT FROZEN; gold/splits/freeze NOT CREATED; relevance-ci-v1 DECIDED/PRE-SPECIFIED/NOT
APPLIED. Machine Pass A/B NOT EXECUTED, Real Provisional Labels NOT CREATED.
P4-01 PARTIALLY IMPLEMENTED, P5-01 NOT STARTED, S19 ECDC_CAPACITY_UNRESOLVED.
No fechamento local, nenhum commit, push, tag, merge, release ou CI remoto S28;
working tree local unstaged.

### Checks finais efetivamente executados

| Comando | Resultado observado |
| --- | --- |
| `.venv/bin/ruff check` | PASS |
| `.venv/bin/ruff format --check` | PASS; 198 arquivos |
| `.venv/bin/mypy` | PASS; 100 arquivos de source |
| `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q` | **1160 passed, 82 subtests passed**, 125,37 s |
| `.venv/bin/python -m compileall -q src tests scripts` | PASS |
| `.venv/bin/python scripts/check_links.py` | 808 links/âncoras locais, 0 problemas |
| `git diff --check` | PASS |

97 testes novos S28, além da suíte histórica preservada. 173 testes focados foram
executados antes dos probes/âncora; os testes adicionais finais reforçam as mesmas
regras congeladas, sem mudança do driver, fixtures ou critérios após respostas.
Sucesso, timeout, malformed, crash/cancelamento, candidate/model/runtime/config
incorretos, rede/mount proibido, proveniência, prompt/schema/benchmark/plano alterados,
âncora obsoleta, serialização/replay, mismatch de revisão, zero/um/dois elegíveis,
ordem/desempate, mínimo antes do ranking, corrupção rehasheada, independência e
escalada estão cobertos com fixtures/processos mockados. Nenhum modelo na suíte.

### Arquivos alterados

Novos: `src/aries/model_benchmark/{__init__,control,driver,transport,verification}.py`,
`scripts/{run_s28_benchmark,reopen_s28_predecessor,verify_s28_history}.py`,
`tests/test_model_benchmark.py`, `docs/machine-model-benchmark-and-selection-v1.md`.

Documentação existente sincronizada: `AGENTS.md`, `ARCHITECTURE.md`, `README.md`,
`CHANGELOG.md`; `docs/{01-project-overview,03-requirements,06-data-pipeline,07-llm-strategy,
09-data-model,10-evaluation,14-roadmap,15-decisions,open-questions,technology-stack,
traceability,development}.md`; `src/README.md`, `tests/README.md`, `scripts/README.md`.
No fechamento local, 29 arquivos de trabalho no total (19 existentes modificados +
10 novos), todos unstaged. Dependências, configurações, módulos históricos e fixtures
não alterados.

### Publicação posterior S28 — implementation VERIFIED

Após o fechamento local, a implementação S28 foi publicada normalmente em
origin/main como `39884b69ca78a93e1393904c4c42ccf5378f063d`, com a mensagem
`feat(benchmark): add S28 prospective local model benchmark`, criada em
2026-10-07T12:07:13Z. O workflow **Quality** [run 37618773561](https://github.com/FernandoGT3/ARIES/actions/runs/37618773561)
foi consultado no SHA exato, branch `main`, status **completed**, conclusion
**success**, criado em 2026-10-07T12:07:23Z e atualizado em 2026-10-07T12:11:03Z.

O commit e o CI verificam somente o resultado já preservado do benchmark local
prospectivo: **NO_ELIGIBLE_WINNER**, `winner=null`, conjunto elegível vazio. O
benchmark não foi repetido durante o versionamento. gpt-oss-20b permanece NOT
EVALUATED / NOT SELECTED em S28; nenhuma execução dos 60, Machine Pass A/B, label
real, anotação humana ou avaliação científica foi iniciada. O commit documental
desta atualização e seu CI serão verificados separadamente, sem embutir o próprio
SHA no conteúdo.

## Modelo inicial e prontidão — S29

Contrato: [gpt-oss-20b-execution-and-readiness-v1.md](gpt-oss-20b-execution-and-readiness-v1.md).
Execução local de 2026-10-07, posterior à publicação S28.

### Repository Audit e baseline

Auditoria inicial: main limpa, HEAD/origin/main
`1f19270dad835ca606d35d5a0f0714f212277739`; `git fetch origin main` executado,
divergência **0/0**. `git status --short --branch`, `git log -12 --oneline --decorate`,
`git diff --stat`, `git diff --name-status`, `git rev-parse HEAD`,
`git rev-parse origin/main` e `git rev-list --left-right --count HEAD...origin/main`
confirmaram o ponto de partida. Sem merge/rebase/reset.

Implementation S28 `39884b69ca78a93e1393904c4c42ccf5378f063d`; publicação documental
`1f19270`. Quality **37618773561 completed/success**, conforme registro factual
local ao final da seção S28; não houve nova consulta/disparo de CI remoto S29.
O registro liga a run ao implementation commit, não ao commit documental posterior.

### Reabertura antes da implementação

Verificadores originais reabriram S20–S25, S26 (dois planos), S27 (plano/replay)
e S28 (240 registros/replay reverso) em snapshots temporários das fontes exatas.
Não houve regeneração de seleção/pacotes, aquisição ou inferência. Confirmações:
702 materializados / 103 elegíveis; 60 selecionados / 60 componentes;
36 PubMed / 24 ECDC; margens 21/18/15/6; apresentações A/B distintas;
requests S25/replays intactos; S24 PENDING; nenhum passe ou label real.
S28 **NO_ELIGIBLE_WINNER / winner=null**; resultado lógico preservado
`571bb3b7034d80453673526ce44fed131051e6c4d055eb72a2c39119d2783f44`.
Reaplicação dos verificadores não executou as 240 inferências.

Inventário anterior a qualquer alteração S29: **2294 arquivos + 10 symlinks**
privados/históricos; `data/s29-readiness-v1/history-before.json`. O auditor também
preserva os 2046 fingerprints anteriores ao S28 e confere **24 bancos SQLite**
com `mode=ro&immutable=1`, integrity_check e foreign_key_check.

### Pesquisa, capacidade e resultado efetivo

Fontes primárias e artefato concreto no contrato canônico. Consultados metadados
HF, licença, template e código fixado b11429; baixado apenas range de 32 MiB do
GGUF. SHA esperado publicado não é digest de pesos completos verificados.
Conversão ggml-org tem ferramenta indicada mas versão/source revision UNKNOWN.
Não houve download integral nem tentativa de carregamento.

Inventário às 18:45:06.777743 UTC: RAM total 16.090.456.064, disponível
8.108.929.024 bytes; disco livre 49.005.391.872 bytes. Pesos esperados
12.109.566.624 bytes; piso conservador pesos + 8 GiB = 20.699.501.216 bytes.
**BLOCKED_CAPACITY**, sem contar swap/VRAM desconhecida. Geração técnica
NOT EXECUTED. VM privada permitida pela tarefa, porém nenhuma referência/conta,
provider ou região foi disponibilizada. Nenhum provider foi escolhido por suposição.
**MODEL DECIDED / EXECUTION ENVIRONMENT PENDING.**

Context gate real dos 60 **NOT EXECUTED** (artefato completo ausente);
contagens máximas/over-limit reais desconhecidas. Nenhum truncamento.
Binding/âncora/replay A/B **NOT CREATED / NOT APPLICABLE**. Perfil de execução
prospectivo definido, não validado por geração. Nenhum teste mockado promove esse estado.

### Comandos locais S29

Novos arquivos privados têm escrita exclusiva; não executar prepare/inventory
sobre o mesmo destino existente. Reabrir com verify. Para uma nova observação,
criar versão/diretório privado novo e preservar a anterior.

```bash
PYTHONPATH=src .venv/bin/python scripts/inventory_s29_host.py data/s29-readiness-v1/host.json
PYTHONPATH=src .venv/bin/python scripts/prepare_s29_readiness.py --confirm-capacity-only
PYTHONPATH=src .venv/bin/python scripts/verify_s29_readiness.py
PYTHONPATH=src .venv/bin/python scripts/reopen_s29_predecessors.py
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
git ls-files data
```

O primeiro comando requer diretório 0700 previamente criado. Runtime reaproveitado
em `data/s27-provisioned-v1/runtime/llama-b11429`; não está no PATH global.
O probe real futuro tem CLI `scripts/preflight_s29_model.py --help`: exige caminhos
privados model/runtime/host/environment/output e `--confirm-artificial-only`.
Executar dentro do ambiente efetivo inventariado; a CLI não provisiona VM nem
faz inferência remota. Não executado contra modelo gpt-oss neste fechamento.

### Verificação e limites

Primeiro conjunto dedicado: **50 testes S29 passaram**, sem modelo real.
Dossiê `readiness.json` e replay têm bytes idênticos; reabertura independente
confere estados, artefato esperado/runtime, capacidade, ambiente e preservação.
Replay em processo separado inverte mapas inclusive aninhados. Não é replay de
binding A/B, que não existe. Resultados finais da suíte canônica registrados abaixo.

Nenhum commit/push/tag/merge/CI remoto S29. Working tree local e unstaged;
apenas documentação, configuração, módulo/testes e scripts S29 novos.
Dados/modelos ignorados, somente `data/README.md` rastreado. Nenhum passe A/B,
response/generation-receipt dos 60, label humano, agreement, evaluator, Wilson,
freeze/gold/split ou P5. S24 PENDING/Ready=NO, guia READY FOR CALIBRATION/NOT FROZEN,
P4 parcial, S19 ECDC_CAPACITY_UNRESOLVED.

### Fechamento dos checks locais S29

Primeira suíte completa: 1210 testes e 82 subtestes passaram (120,42 s).
Testes adicionais do verificador impedem promoção indevida de estados após rehash;
conjunto S29 final: **63 passed**. Auditoria final: 2294 arquivos e 10 symlinks
históricos intactos; **115 arquivos de código/config/scripts anteriores preservados**;
24 bancos íntegros; scan legado **0 vazamentos**; S26/S27/S28 reabertos sem inferência.
Dossiê pendente: `S29_PENDING_READINESS_VERIFIED`, não prontidão de execução.
Manifesto de readiness/replay SHA-256
`39f0f5abf9bb43fd64c57e30d819c2a833511bbc54cadb2c507f941848ffbd0e`.
Fingerprint do inventário histórico
`a9aa7ebf70bce4333636c9eb24d097dd79972c7d9bee7c32a1cd9b4d8c9667bc`.

Diff: 19 arquivos documentais existentes modificados; 16 arquivos novos:
config/initial-model-v1.json, documento canônico S29, oito arquivos em
src/aries/initial_model/, cinco scripts S29 e tests/test_initial_model.py.
Nenhum arquivo anterior de runtime/config/scripts foi modificado. Dependências
e pyproject permanecem intactos; toda alteração segue unstaged.

Suíte canônica final após os testes adicionais: **1223 passed, 82 subtests passed**
em 116,28 s. Ruff check PASS; format --check **213 arquivos** PASS; mypy
**108 source files** PASS; compileall PASS; check_links **830 links/âncoras,
0 problemas**; git diff --check PASS. Nenhuma suíte dependeu do modelo/rede.
HEAD/origin/main ainda iguais, divergência 0/0; índice vazio. No fechamento local:
19 arquivos existentes modificados + 16 novos, todos unstaged; nenhuma publicação
S29 havia ocorrido naquele momento.

### Complementação cirúrgica S29 — Resource Semantics v2

Continuação no mesmo working tree; não S30. Baseline focado antes de editar:
63 testes S29 aprovados. Alterações limitadas a semantics.py, harmony.py,
transport.py, executor.py, testes e documentos diretamente afetados.
Descriptor/proveniência futuros v2; readiness privado v1 preservado, sem promoção.
Nenhuma execução de modelo/tokenização real/benchmark/aquisição; sem repetir
reabertura histórica custosa. Verificação dirigida usa fingerprints prévios do
S29 v1, código model_benchmark e result.json S28; o código histórico também é
comparado ao Git. Complemento privado versionado referencia o fechamento v1,
com novo snapshot de software, sem continuidade fictícia de fingerprint.

Resource gate PASS em fixture CPU com VRAM N/A não é EXECUTION_READINESS PASS.
Ausência de RAM/tempo aplicáveis bloqueia por evidência incompleta; execution
failure e limite excedido são dimensões separadas. Contadores de saída distinguem
syntax malformed, schema invalid e contract invalid; S28 não é recategorizado.

Verificação focada final da complementação: **75 testes S29 passaram**.
O novo `data/s29-semantics-v2/complement.json` é somente um complemento de contrato:
referencia os **29 arquivos privados S29 v1** preservados e registra snapshot de
software novo. Não substitui readiness.json/replay, não cria binding/âncora nem
alega inferência entre versões. Comparação dirigida confirmou bytes do resultado
S28 contra o fingerprint anterior ao S29 e os cinco fontes model_benchmark contra
HEAD; sem recálculo das métricas. A/B e context gate real continuam não executados.

Checks finais da complementação: **1235 passed, 82 subtests passed** em 129,59 s;
Ruff check PASS; format --check **214 arquivos** PASS; mypy **109 source files**
PASS; compileall PASS; check_links **830 links/âncoras, 0 problemas**;
git diff --check PASS. Evidência complementar: `s29-semantics-v2/verification.json`.
Total do working tree S29: 19 arquivos existentes modificados + 17 novos, unstaged.
Nesta complementação, somente semantics.py (novo), executor.py, harmony.py,
transport.py, test_initial_model.py, contrato S29, ADR-037, development.md,
09-data-model.md e CHANGELOG.md foram alterados. No fechamento local, nenhum
commit/push/CI remoto havia sido realizado.

### Publicação posterior S29 — implementation VERIFIED

Após o fechamento local e a complementação prospectiva, a implementação S29 foi
publicada normalmente em origin/main como
`98a7ff9e025d028adb9d1d5a6432edf0296df694`, com a mensagem
`feat: select initial gpt-oss model and define readiness gates`, criada em
2026-10-07T20:46:56-03:00. O workflow **Quality** [run 37704203287](https://github.com/FernandoGT3/ARIES/actions/runs/37704203287)
foi consultado no SHA exato, branch `main`, status **completed**, conclusion
**success**, criado em 2026-10-07T23:47:06Z e atualizado em 2026-10-07T23:49:47Z.

O commit e o CI registram a decisão de projeto de selecionar gpt-oss-20b, sem
alterar S28: `NO_ELIGIBLE_WINNER` e `winner=null` permanecem preservados. OQ-002
é RESOLVED / DECIDED, mas EXECUTION_READINESS continua PENDING: pesos completos,
preflight técnico real, context gate dos 60, binding e passes A/B permanecem não
executados/criados. Nenhum label real, anotação humana ou avaliação científica foi
iniciado. S24 continua PENDING / Ready for Human Annotation=NO, guia NOT FROZEN,
P4 parcial, P5 NOT STARTED e S19 ECDC_CAPACITY_UNRESOLVED. O commit documental
desta atualização e seu CI serão verificados separadamente.

## Provisionamento local protegido — S30

Iniciado sobre main/HEAD e referência local origin/main
`5debb16a94ff03f1568007c95ae2d0c8ac76168e`, working tree limpo.
Implementation S29 `98a7ff9` e Quality `37704203287` success foram conferidos no
registro publicado acima; nenhuma consulta/disparo de CI remoto nesta tarefa.
Resource Semantics v2 presente e preservada. Inventário pré-alterações:
2326 arquivos privados/históricos e 10 symlinks, incluindo complementação S29.
Reabertura S20–S29 inicial passou, 24 bancos íntegros, pool 702/103, seleção 60
inalterada. Método prospectivo em [S30](gpt-oss-local-provisioning-v1.md).

### Aquisição integral e tentativas reais

GGUF completo VERIFIED: 12.109.566.624 bytes, SHA-256
`27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901`,
revisão `ef9b12f2ff56c69cf32153a02784e7a3c88bf524`. Fonte/licença/limitação de
conversão preservadas do S29. Primeiro acesso bloqueado por DNS do sandbox;
acesso autorizado fora do sandbox sofreu read timeout próximo ao fim. Retomada
validou Range e digest integral, sem substituição ou nova aquisição do corpus.
Pesos privados em `data/s30-weights-v1`, ignorados pelo Git.

Runtime CPU b11429/tree histórico conferido. Todos os probes usaram somente texto
artificial S29, ctx=2048, output=256, batch/ubatch=64, mmap, seed=11, 8/8 threads,
medium, temperature=0.2, top_p=0.9, top_k=40, KV=f16, GPU=0, concurrency=1,
timeout=1800 s, sem retries/repair. Demais flags no contrato S30.

| Tentativa | Transporte/proteção | Teto de memória (bytes) | Tempo observado | Resultado |
| --- | --- | --- | --- | --- |
| exploratory-2k-1 | service v1; high=90% | 9009225728 | 0,127 s | BACKEND_FAILURE antes do runtime; loopback bubblewrap negado |
| exploratory-2k-2 | scope v2; high=90% | 9166667776 | 146,756 s | CANCELLED por pressão sustentada de reclaim; sem OOM |
| exploratory-2k-3 | scope v3; high=max | 9517969408 | 16,364 s | OOM_KILLED; evento oom_kill=1 no cgroup |

A falha v1 foi reproduzida sem modelo com `/usr/bin/true`; scope resolveu esse
problema de infraestrutura. Não se atribui a falha a incompatibilidade do GGUF.
V2 registrou memory.peak=8362385408 na coleta periódica; observação suplementar
imediatamente anterior ao cancelamento=8362426368, 201858 eventos high. CPU do
cgroup nessa observação: 5,844694 s user + 27,996768 s system. Não é RSS/rusage do
processo. V3 atingiu memory.peak=9517969408, 41334 eventos max, oom=1/oom_kill=1;
sem timeout ou swap. RSS/CPU finais por rusage ausentes devido ao encerramento:
**INCOMPLETE**, nunca preenchidos por zero ou substituídos por memória do cgroup.
VRAM física UNKNOWN; requisito NOT_APPLICABLE em CPU, Arc não somada à RAM.

Host continuou responsivo e MemAvailable recuperou cerca de 12,4 GB após OOM.
Não houve geração final validada, preflight PASS ou repetibilidade de inferência.
8k/32k não executados: o perfil mínimo já excedeu a capacidade protegida observada.
Isso demonstra limite deste host/perfil/proteção; não impossibilidade universal de
executar o modelo em qualquer notebook de 16 GB. VM privada é o próximo caminho
preparado; não se reabre OQ-002 nem se relaxa a reserva para obter PASS.

Controles reais sem modelo: service v1 e scope v2 verificaram OOM restrito a 64 MiB,
timeout de 2 s e cancelamento. Em scope, cancelamento apresenta Result=success da
unidade, mas processo -9 e ActiveState=inactive; esses campos não são confundidos
com sucesso da execução. `process-controls-v2.json` preserva os valores observados.
Ajuste de transporte/proteção versionado antes de cada tentativa, planos e snapshots
anteriores intactos. Nenhum stream bruto/analysis salvo.

### Gate real de contexto

Tokenização `vocab_only` integral com o mesmo GGUF/runtime, 60 documentos únicos,
120 apresentações A/B, direitos e lineage reabertos. Contagens individuais privadas
em `data/s30-context-v1`; inputs e ordens não alterados, nenhuma inferência nos 60.
**TOKEN_FIT=PASS**: mínimo 9583, máximo 10033 tokens de entrada; reserva 4096,
máximo total 14129 ≤ contexto configurado 32768; over_limit=0. Contagem idêntica
por documento entre A/B. Modelo declara janela 131072; capacidade de execução do
runtime a 32768 **não demonstrada** por um carregamento local concluído.
Portanto EFFECTIVE_CONTEXT_GATE_PASSED continua false: encaixe textual confirmado,
perfil operacional ainda não validado. Nenhum truncamento, resumo ou divisão.

### Estado de prontidão

| Gate | Estado S30 |
| --- | --- |
| MODEL_SELECTED | YES; OQ-002 RESOLVED/DECIDED |
| WEIGHTS_VERIFIED | YES; tamanho/SHA integral e revisão fixa |
| RUNTIME_COMPATIBLE | NOT VERIFIED FOR GENERATION; tokenizer real PASS, carregamento interrompido |
| LOCAL_TECHNICAL_PREFLIGHT_PASSED | NO; falha anterior ao modelo, cancelamento e OOM preservados |
| EFFECTIVE_CONTEXT_GATE_PASSED | NO; token fit PASS, capacidade operacional não demonstrada |
| EXECUTION_ENVIRONMENT_APPROVED | NO para execução operacional; tentativas controladas autorizadas |
| EXECUTION_BINDING_FROZEN | NO / NOT CREATED |
| READY_FOR_MACHINE_PASSES | NO; passes expressamente não autorizados |

Repetibilidade de geração não medida: nenhuma resposta final validada. GPU/Vulkan
não investigada além do inventário existente; opcional, sem benefício seguro
demonstrado ou soma de memória compartilhada. Receita VM provider-agnostic pronta,
sem provisionamento/transmissão. Próximo S31: VM privada concreta autorizada,
inventário/controles, pesos/runtime, probe operacional e repetição, gate efetivo,
binding/âncora antes de qualquer futura autorização A/B.

### Comandos executados e reprodução

Todos os scripts usam `PYTHONPATH=src .venv/bin/python`; executar a partir da raiz.
Aquisição/probes/tokenização são opt-in e não fazem parte dos testes comuns.

```sh
PYTHONPATH=src .venv/bin/python scripts/acquire_s30_model.py --confirm-download
PYTHONPATH=src .venv/bin/python scripts/check_s30_process_controls.py
PYTHONPATH=src .venv/bin/python scripts/preflight_s30_model.py --profile exploratory-2k --attempt 1 --confirm-artificial-only
PYTHONPATH=src .venv/bin/python scripts/preflight_s30_model.py --profile exploratory-2k --attempt 2 --confirm-artificial-only
PYTHONPATH=src .venv/bin/python scripts/preflight_s30_model.py --profile exploratory-2k --attempt 3 --confirm-artificial-only
PYTHONPATH=src .venv/bin/python scripts/context_s30_model.py --confirm-tokenization-only
PYTHONPATH=src .venv/bin/python scripts/verify_s30_readiness.py --close-local
PYTHONPATH=src .venv/bin/python scripts/verify_s30_readiness.py
PYTHONPATH=src .venv/bin/python scripts/verify_s30_history.py
```

A lista registra comandos históricos; **não rerodar criadores sobre diretórios já
existentes**. Tentativas 1/2 exigem seus snapshots v1/v2 se for necessário inspecionar
software; a versão atual produz transporte v3, não recria as tentativas antigas.
Usar verificadores para reabertura. Download retomável somente enquanto `.part`
existe; arquivo completo usa verify_model sem nova rede. Nenhum script transmite
inputs para VM ou abre endpoint de inferência.

Estado científico preservado: S24 PENDING/Ready=NO; guia READY FOR CALIBRATION /
NOT FROZEN; passes/labels reais e anotação NOT EXECUTED/NOT CREATED, agreement
NOT CALCULATED, avaliação científica NOT PERFORMED, Wilson NOT APPLIED,
gold/splits/freeze NOT CREATED. P4 parcial/P5 NOT STARTED, S19 UNRESOLVED.
Sem commit/push/tag/CI remoto; HEAD baseline preservado, alterações locais unstaged.

### Fechamento local e checks S30

- Suíte final do transporte v3: **1277 passed, 82 subtests passed**, 140,91 s.
  Testes S30: **42**; foco conjunto S29/S30: **117 passed**.
- Ruff check PASS; format --check **231 arquivos**; mypy **117 fontes** PASS;
  compileall src/scripts/tests PASS; **857 links/âncoras**, zero problemas;
  git diff --check PASS.
- Reabertura S20–S29 e auditoria final: **2326 arquivos + 10 symlinks** preservados,
  **24 bancos** íntegros (integrity/foreign_key), **130 arquivos Python/JSON**
  históricos src/config/scripts byte-identical. src/README.md é atualização documental
  S30 explícita e fica fora desse inventário de código. Dados rastreados: apenas
  data/README.md; scan de IDs/textos privados e padrões de segredos sem vazamentos.
- Verificador S30 reabre separadamente os três probes, contagens/lineage e readiness,
  sem inferência. Repetição em processo separado e inversão de mapas aninhados nos
  dez controles novos: **BYTE_IDENTICAL**. Não é repetição de geração nem replay
  de binding inexistente. Históricos não foram reserializados.
- Alterações: 11 documentos existentes (AGENTS, ARCHITECTURE, CHANGELOG, README,
  requirements, evaluation, roadmap, decisions, development, traceability,
  src/README), dois documentos novos, oito arquivos em local_readiness/, seis scripts
  S30 e tests/test_local_readiness.py. Dependências inalteradas.

Relatórios privados finais em data/s30-local-v1; pesos em data/s30-weights-v1,
contagens em data/s30-context-v1. Esses caminhos não são artefatos publicáveis.
O código atual verifica v1/v2/v3 sem reinterpretar suas medições e mantém snapshots
por tentativa. Não houve commit, push ou CI remoto.

### Publicação posterior S30 — implementation e9970ca e CI VERIFIED

Após o fechamento local acima, o incremento S30 foi preparado por allowlist explícita
e publicado na branch `main` como `e9970ca4b464dde4a462bcf669c5d43345e0ac3b`,
com a mensagem `feat: add protected local gpt-oss provisioning and readiness checks (S30)`.
O commit contém somente os 28 arquivos de código, testes e documentação do S30;
pesos GGUF, dados privados, apresentações A/B, logs e credenciais permaneceram fora
do Git. O working tree estava limpo após o push.

O workflow Quality foi associado ao SHA exato no run
[37824018383](https://github.com/FernandoGT3/ARIES/actions/runs/37824018383),
concluído com `success` em 3m43s. Ruff, formatação, mypy, pytest, compileall,
check_links e git diff --check passaram no CI. A publicação não alterou os
experimentos nem promoveu prontidão: preflight operacional continua `NOT PASSED`,
token fit permanece `PASS`, binding `NOT CREATED`, `READY_FOR_MACHINE_PASSES=NO`,
S24 `PENDING`, guia `NOT FROZEN`, P5 não iniciado e S19 `UNRESOLVED`.

## Classificação funcional offline — S31-P

**IMPLEMENTED / demonstração real local verificada**, trilha funcional paralela ao
S31 de infraestrutura. Amostra efetiva **N=2**, inferior aos 8–12 desejáveis; não
representa validação científica. Baseline de entrada `0e3045e668c7a7ce8ed2a97f15d99f9c0df94ff6`,
`main` inicialmente limpa e igual à referência local `origin/main`; implementação
S30 `e9970ca`, publicação/CI registrados acima. Nenhum novo acesso ao CI necessário.

### Integração e contrato operacional

O serviço/CLI unitário de classificação já existia desde S12. S31-P acrescenta
somente composição em lote, aquisição governada, armazenamento experimental e resumo:

```text
PubMedCollector / RSSCollector
  → exclusão histórica + direitos por artefato
  → RawDocument / SQLiteDocumentRepository
  → PreparationService / Preprocessor / SQLitePreparedDocumentRepository
  → ClassificationService / Classifier / RuleBaselineClassifier
  → ClassificationAttempt + ClassificationResult em JSON privado
```

Implementação: [aquisição](../src/aries/functional_acquisition.py),
[integração](../src/aries/functional_classification.py),
[CLI](../src/aries/functional_cli.py). Sem novas dependências, ADR, tabela ou
alteração dos contratos científicos. O consumidor real do port `Classifier` é
`run_offline(..., classifier=...)` via ClassificationService; permite futuro adapter
compatível, sem implementar HTTP/GCP, prompts ou LLM neste incremento.

Workspace exclusivo com marcador `functional-classification-v1`; criação recusa
diretório existente, reutilização exige marcador e rejeita symlinks. Bancos
`raw.sqlite3` e `prepared.sqlite3` continuam ARIE/1 e ARIP/1. `items/*.json` liga
ID/versão/fingerprint aos contratos ContentPermission e artifact-rights-v2 existentes.
`acquisition-<UUID>.json` conserva consulta, limites, contagens, falhas e recibos de
rede sem contato/chaves. Conteúdo sem direitos confirmados não é persistido.

`runs/<UUID>/results.json` contém `run_id` e lista `items`, cada um com:

- `source`: source_id/source_name, external_id, original_url, collected_at,
  published_at_raw e content_scope (summary/abstract, nunca full text implícito);
- `preparation`: recibo PreparationResult existente com ID/versão, hashes e erro;
- `classification`: ClassificationAttempt existente, incluindo ExecutionRecord e
  ClassificationResult, ou null se a preparação falhou;
- `rights_reference`: caminho relativo ao workspace para a decisão por artefato.

O resultado conserva método `rule-baseline` / `rule-baseline-v1` / `rules-pt-en-v1`,
PreparedReference exata, reason_code e EvidenceSpan com offsets de caracteres do
texto preparado. O serviço verifica origem, método, schema e limites. Falha esperada
do classifier produz erro sem resultado; abstenção válida mantém label=null.
Não há justificativa fabricada, score ou conversão de ausência lexical em fato.

`summary.json` conserva tempos, contagens, método e SHA-256 dos arquivos Python do
pacote usados. A CLI imprime só agregados; IDs/URLs e resultados individuais ficam
privados. Arquivos são 0600 e diretórios 0700 na demonstração; devem ficar fora do
Git. Não colocar o workspace em diretório público/versionado. Não há política de
retenção de produção, atomicidade entre todos os arquivos ou recuperação automática
de uma execução interrompida: diretório incompleto permanece para inspeção.

Idempotência documental reutiliza o repository existente: fonte/ID externo conserva
identidade, replay conserva versão/preparado. Manifesto por ID/versão evita duplicar
entrada. Cada reexecução cria outro UUID/recibo e não sobrescreve resultados;
result_id/result_sha256 permanecem iguais para snapshot/método iguais, apesar dos
novos timestamps. O limite offline considera a ordem dos nomes dos manifestos,
sem seleção por resultado. Isso não é amostragem científica.

### Operação reproduzível

Da raiz, com venv existente, `NCBI_EMAIL` no ambiente (sem carregar `.env`):

```sh
PYTHONPATH=src .venv/bin/python -m aries.functional_cli acquire \
  --workspace data/s31p-new-example --history-root data \
  --query '("2026/09/01"[Date - Publication] : "2026/10/08"[Date - Publication]) AND "pubmed pmc"[sb] AND public health' \
  --per-source 6 --limit 12 --allow-network

PYTHONPATH=src .venv/bin/python -m aries.functional_cli offline \
  --workspace data/s31p-functional-live-v1 --history-root data --limit 12
```

O primeiro é exemplo para **novo** workspace e dispara rede apenas com opt-in;
não é necessário repeti-lo para verificar a demonstração já existente. `--source`
aceita `both` (default), `pubmed` ou `ecdc_news`; `--append-acquisition` admite um
novo lote no workspace S31-P existente, preservando recibos anteriores. Limites:
1–20 candidatos por fonte, 1–100 snapshots por execução. Erros de aquisição ou
classificação retornam exit 1; exclusões de direitos/identidade são contadas à parte.
Uma falha de fonte não impede processar documentos já admitidos da outra.

Consulta dos resultados: abra `summary.json` e `results.json` no diretório privado
identificado pelo run_id impresso. Preserve bancos e manifestos para recuperar o
texto da evidência. A repetição offline não depende de NCBI_EMAIL, GCP ou rede.

`--history-root data` examina bancos ARIE em modo somente leitura; compara ID
interno, fonte/ID externo, URL e hash de corpo não vazio. O workspace atual é excluído
desse inventário. A demonstração examinou **13 bancos brutos históricos** antes da
admissão e novamente offline. Raiz ausente/sem banco bruto é recusada; o operador
deve apontar a raiz histórica completa. Não há detecção semântica ou garantia contra
republicações desconhecidas. Os 60 selecionados e todo o pool histórico permaneceram
fora da classificação funcional.

### Aquisição real e resultado em 2026-10-08

- Primeira tentativa no sandbox: NETWORK_ERROR nas duas fontes, nenhum documento;
  recibo preservado em `data/s31p-functional-v1`.
- Aquisição externa autorizada em `data/s31p-functional-live-v1`: PubMed retornou
  SOURCE_ERROR para `pmc[sb]`. Uma consulta diagnóstica confirmou ErrorList=pmc.
  RSS ECDC retornou seis itens: três sobreposições históricas, duas divergências
  entre summary RSS e metadata editorial e **um admitido**, CC-BY-4.0.
- Consulta PubMed sem aquele filtro: 12 observações, nenhuma com direitos
  confirmados. Não foram armazenados título/abstract desses itens.
- Última aquisição, somente PubMed: mesmo recorte e tema, com `"pubmed pmc"[sb]`,
  conforme [guia oficial PubMed](https://pubmed.ncbi.nlm.nih.gov/help/#pubmed-central-subset).
  Dos 12 candidatos, **um admitido**, CC-BY-NC-4.0, e 11 excluídos por direitos.
  Presença em PMC não é licença: código confere licença estruturada e correspondência
  de título/abstract via JATS. RSS não foi reconsultado. Não se alterou query por label.
- Totais de aquisição: **30 observações** (24 PubMed + 6 RSS), não afirmadas como
  30 identidades únicas; 23 exclusões PubMed por direitos, duas por correspondência
  RSS e três por histórico. **Dois documentos únicos admitidos/preparados**.

Resumo da execução offline final observada (campos selecionados, não um novo schema):

```json
{
  "schema_version": "functional-classification-v1",
  "purpose": "engineering_functional_demonstration",
  "requested_count": 2,
  "prepared_count": 2,
  "classified_count": 2,
  "abstained_count": 0,
  "error_count": 0,
  "distribution": {"relevant": 1, "irrelevant": 1},
  "source_counts": {"ecdc_news": 1, "pubmed": 1},
  "evidence_span_count": 2,
  "scientific_evaluation": "NOT_PERFORMED"
}
```

Execução `cbf483a5-a436-4ec6-a73e-f69f91a42ca0`, 2026-10-08T18:42:13Z,
0,00386 s para preparação/classificação local (não inclui rede ou inventário histórico).
Exemplos sem texto/IDs: um item acionou EXPLICIT_AMR_PHRASE; o outro NO_RULE_MATCH,
cuja evidência é o intervalo examinado, não prova de irrelevância científica.
Reabertura dos resultados pelo serializador canônico validou fingerprints e offsets;
duas execuções com N=2 conservaram ordem, result_id e result_sha256.

### Limitações e preservação

Amostra de conveniência muito pequena, limitada pelas permissões e pela conferência
conservadora de conteúdo; não atingiu os 8–12 desejáveis. A demonstração real existe,
mas não sustenta cobertura de fontes, generalização ou desempenho científico.
Nenhuma precision/recall/F1/agreement/Wilson foi calculada e o evaluator não foi
executado. Não houve ajuste da baseline, calibração ou uso dos 60.

Auditoria somente leitura: **2419 fingerprints** de JSON/JSONL/SQLite existentes
antes do S31-P preservados; inventário S30 **2326 arquivos + 10 symlinks** também
preservado; **24 bancos históricos** íntegros; **144 arquivos Python/JSON** já
versionados em src/config/scripts byte-identical ao HEAD inicial. Workspace real
com modos privados, dados rastreados continuam somente `data/README.md`.
O verificador S30 de prontidão é executado em modo leitura; o script histórico
`verify_s30_history.py` exige HEAD antigo por desenho e não foi alterado para esta
publicação posterior: seus fingerprints e integridade foram conferidos diretamente.

O comando direto `scripts/verify_s30_readiness.py` revalidou pesos/runtime/probes,
contexto e readiness, mas falhou ao comparar `closure-evidence.json`: sua identidade
de software inclui HEAD e **todos** os arquivos src/config. O HEAD publicado S30 e
os três módulos novos S31-P diferem do fechamento histórico, como esperado. Não se
reescreveu o recibo, o verificador ou o software antigo para esconder essa falha.
Para reabrir **a evidência histórica**, os 124 hashes do manifesto de software S30
foram conferidos byte a byte, e a única adição ao conjunto foram os três módulos
S31-P. Uma invocação via runpy fornece em memória esse manifesto histórico já
conferido a software_snapshot; todas as outras verificações usam os artefatos reais.
Essa reabertura não afirma igualdade entre o software S31-P e a identidade S30.
**Resultado da reabertura histórica: PASS**, mantendo RUNTIME_COMPATIBLE=False,
preflight/contexto operacional/ambiente=False, binding=False e
READY_FOR_MACHINE_PASSES=False. Sem inferência ou tokenização nova.

Comando da reabertura contextual (somente leitura, pode demorar pelo hash dos pesos):

```sh
PYTHONPATH=src .venv/bin/python - <<'PY'
import hashlib, json, runpy
from pathlib import Path
import aries.historical_cli as historical
old = json.loads(Path('data/s30-local-v1/closure-evidence.json').read_text())['software']
current = historical.software_snapshot()
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in old['files'].items())
assert sorted(set(current['files']) - set(old['files'])) == [
    'src/aries/functional_acquisition.py',
    'src/aries/functional_classification.py',
    'src/aries/functional_cli.py',
]
historical.software_snapshot = lambda: old
runpy.run_path('scripts/verify_s30_readiness.py', run_name='__main__')
PY
```

### Checks locais S31-P

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q`: **1286 passed,
  82 subtests passed**, 120,22 s; inclui nove testes S31-P sem rede/LLM.
- `.venv/bin/ruff check`: PASS; `.venv/bin/ruff format --check`: 235 arquivos.
- `.venv/bin/mypy`: PASS, 120 arquivos de fonte.
- `.venv/bin/python -m compileall -q src tests scripts`: PASS.
- `.venv/bin/python scripts/check_links.py`: 871 links/âncoras, zero problemas.
- `git diff --check`: PASS. Baseline, contratos, dependências, config e scripts
  anteriores intactos. Testes cobrem integração/replay/serialização/evidência,
  abstenção/erro, direitos antes da escrita, permissões corrompidas, symlink,
  opt-in de rede, limite, exclusão histórica e correspondência RSS editorial.

S19 UNRESOLVED, S24 PENDING/Ready=NO, guia NOT FROZEN, OQ-002 RESOLVED,
READY_FOR_MACHINE_PASSES=NO, binding NOT CREATED. Passes A/B, anotação humana,
agreement, avaliação, gold/splits/freeze e P5 permanecem não executados/não criados.
Sem commit, push ou CI remoto no S31-P.

### Publicação posterior S31-P — implementação e CI VERIFIED

Após o fechamento local, os 14 arquivos da implementação e documentação S31-P foram
selecionados por allowlist e publicados na branch `main` como
`3d8912642f890a97a524c4a32ffb11fd2a997471`, com a mensagem
`feat: integrate offline functional classification pipeline (S31-P)`. Nenhum
workspace privado, banco experimental, peso GGUF, `.env`, credencial ou resultado
individual foi incluído. O working tree estava limpo após o push.

O workflow Quality foi executado para o SHA exato no
[run 37830871611](https://github.com/FernandoGT3/ARIES/actions/runs/37830871611),
com conclusão `success` em 3m05s. Checkout, instalação, Ruff, formatação, mypy,
pytest, compileall, links e `git diff --check` passaram. Esse CI verifica a
implementação `3d891264`; o registro documental posterior tem execução própria.
Os estados científicos continuam os mesmos: baseline de engenharia, dois documentos
reais permitidos, nenhuma inferência LLM, anotação humana, evaluator, P5 ou uso dos
60; S30 `READY_FOR_MACHINE_PASSES=NO`, S24 PENDING, guia NOT FROZEN e S19 UNRESOLVED.

## Ampliação prospectiva funcional — S31-P.1

### Plano registrado antes da aquisição

Baseline local: `0f845ed3ce2fd4e8f78ab157a90f00a7af6dca6f`, main igual a
origin/main local, working tree inicialmente limpo. Publicação/CI S31-P lidos do
registro anterior, sem nova consulta remota. Workspace privado existente
`data/s31p-functional-live-v1`: dois documentos, três recibos de aquisição e quatro
execuções offline preservados. Auditoria privada `data/s31p1-audit-v1/before.json`
ancora 2628 arquivos e dez symlinks, incluindo históricos e software; linhas dos
dois bancos incrementais também foram capturadas para verificar preservação.

Orçamento prospectivo: até quatro lotes sequenciais, parando ao atingir pelo menos
oito documentos acumulados, sem consultar labels para decidir continuidade:

1. Uma leitura do RSS oficial ECDC já implementado, dez primeiros itens na ordem
   do feed corrente em 2026-10-08. Sem filtro temporal inventado para RSS; as datas
   de publicação disponíveis serão preservadas. Query CLI `ecdc-current-feed`
   é identificador operacional, não filtro aplicado pelo feed.
2. PubMed janeiro de 2026: `("2026/01/01"[Date - Publication] : "2026/01/31"[Date - Publication]) AND "pubmed pmc"[sb] AND public health`.
3. PubMed fevereiro de 2026: `("2026/02/01"[Date - Publication] : "2026/02/28"[Date - Publication]) AND "pubmed pmc"[sb] AND public health`.
4. PubMed março de 2026: `("2026/03/01"[Date - Publication] : "2026/03/31"[Date - Publication]) AND "pubmed pmc"[sb] AND public health`.

Cada lote PubMed usa `per-source=min(10,12-N)` com N igual ao número de manifests
admitidos antes do lote; ordem pub_date do coletor existente, uma página por lote.
Máximo de 40 observações (dez RSS e trinta PubMed), não necessariamente distintas.
E-utilities e RSS: uma tentativa HTTP por chamada; PubMed até dois pedidos de
coleta mais um PMC por item. ECDC OfficialClient mantém orçamento até 26 chamadas
e seu limite existente de duas tentativas; nenhum contorno de robots/429/bloqueios.
Falha de acesso/bloqueio interrompe novos lotes daquela fonte nesta tarefa;
outra fonte independente pode continuar. Não haverá consultas substitutas ou
novas janelas após esgotar este orçamento. Meta 8–12 não relaxa direitos.

Execução pela CLI existente, `--append-acquisition --allow-network --limit 12`,
fonte explícita por lote; identificação NCBI somente no ambiente. Inclusão exige
direitos de armazenamento/exibição e correspondência efetiva PubMed–PMC JATS ou
RSS–resumo editorial ECDC. PMC isoladamente não basta. Exclusão histórica por
ID/URL/identidade externa/hash nos bancos Raw anteriores; as janelas podem
intersectar o período do estudo, portanto independência documental depende dessa
exclusão, não de distância temporal. Deduplicação/idempotência existentes, sem
deduplicação semântica nova, sem mudança de normalização/contratos/baseline.
Recibos e resultados são novos arquivos privados; reexecuções acumuladas não
reescrevem resultados anteriores. Replay offline e preservação serão verificados
após o último lote. Nenhum LLM, humano, evaluator, S31/GCP, commit/push/CI.

Antes de obter qualquer documento novo, a tentativa RSS no sandbox retornou
NETWORK_ERROR sem status HTTP (duas tentativas de robots). Recibo preservado.
Correção operacional registrada antes da repetição: permitir uma repetição do
mesmo lote sob acesso de rede autorizado, sem alterar feed, limites ou direitos.
Isso acrescenta uma invocação de infraestrutura ao teto de quatro lotes; não
autoriza contornar resposta HTTP de bloqueio nem novas consultas.

Comandos operacionais (NCBI_EMAIL exportado somente no ambiente):

```sh
PYTHONPATH=src .venv/bin/python -m aries.functional_cli acquire \
  --workspace data/s31p-functional-live-v1 --history-root data \
  --query ecdc-current-feed --per-source 10 --source ecdc_news \
  --limit 12 --append-acquisition --allow-network
PYTHONPATH=src .venv/bin/python -m aries.functional_cli acquire \
  --workspace data/s31p-functional-live-v1 --history-root data \
  --query '("2026/01/01"[Date - Publication] : "2026/01/31"[Date - Publication]) AND "pubmed pmc"[sb] AND public health' \
  --per-source 10 --source pubmed --limit 12 --append-acquisition --allow-network
PYTHONPATH=src .venv/bin/python -m aries.functional_cli acquire \
  --workspace data/s31p-functional-live-v1 --history-root data \
  --query '("2026/02/01"[Date - Publication] : "2026/02/28"[Date - Publication]) AND "pubmed pmc"[sb] AND public health' \
  --per-source 8 --source pubmed --limit 12 --append-acquisition --allow-network
PYTHONPATH=src .venv/bin/python -m aries.functional_cli acquire \
  --workspace data/s31p-functional-live-v1 --history-root data \
  --query '("2026/03/01"[Date - Publication] : "2026/03/31"[Date - Publication]) AND "pubmed pmc"[sb] AND public health' \
  --per-source 7 --source pubmed --limit 12 --append-acquisition --allow-network
```

Não repetir esses comandos como teste rotineiro: adquirem dados reais. Para replay
sem aquisição, usar `offline --workspace data/s31p-functional-live-v1
--history-root data --limit 12` na mesma CLI; o workspace privado é pré-requisito.

### Resultado e limites S31-P.1

**COMPLETED / VERIFIED LOCALLY** no alcance da demonstração funcional: dois
documentos anteriores + seis novos = **oito documentos**, sete PubMed e um ECDC.
Nenhum ajuste de código, dependência, baseline, guia, contrato ou arquitetura.
Os quatro lotes prospectivos foram encerrados; cinco invocações contando a falha
inicial de infraestrutura. Recibos privados registram 40 tentativas HTTP, incluindo
as duas sem resposta do sandbox. Nenhuma falha operacional nos quatro lotes com
acesso autorizado; nenhum bloqueio da fonte foi contornado.

| Lote | Observações | Novos | Direitos não concedidos | Sobreposição histórica | RSS divergente | Já admitido |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RSS corrente | 10 | 0 | 2 | 5 | 2 | 1 |
| PubMed janeiro | 10 | 2 | 7 | 1 | 0 | 0 |
| PubMed fevereiro | 8 | 1 | 7 | 0 | 0 | 0 |
| PubMed março | 7 | 3 | 4 | 0 | 0 | 0 |
| Total S31-P.1 | **35** | **6** | **20** | **6** | **2** | **1** |

São 28 observações excluídas, uma repetição idempotente e seis admissões novas.
Não somar observações como se fossem documentos distintos. Com as 30 observações
S31-P anteriores, são 65 observações históricas de aquisição; a amostra única
acumulada continua N=8. RIGHTS_NOT_GRANTED é o motivo agregado disponível: não
inferir que cada recusa corresponde a determinada licença ou falha textual sem
evidência individual conservada. Textos recusados não entram no workspace bruto.
Licenças dos oito admitidos revalidadas: cinco CC-BY-4.0 e três CC-BY-NC-4.0,
limitadas ao artefato/escopo registrado e ao uso interno acadêmico permitido.

Os oito documentos foram preparados/classificados: **1 relevant / 7 irrelevant**,
zero abstenções, zero erros, oito EvidenceSpan válidos (um em cada resultado).
Motivos: EXPLICIT_AMR_PHRASE=1, NO_RULE_MATCH=7. NO_RULE_MATCH não prova irrelevância
científica; ausência de falha operacional não demonstra acurácia. Esta distribuição
não é precision/recall/F1. Amostra de conveniência, condicionada às queries, ordem
das fontes, direitos e exclusões, não representativa da população. Nenhum label
foi usado para alterar amostragem, regras ou limiares; não houve evaluator.

### Replay, rastreabilidade e preservação

Verificação privada pontual em `data/s31p1-audit-v1/verify-v2.py`, resultado em
`verification.json`; sem criar infraestrutura genérica. Duas execuções finais com
DNS/conexões bloqueados em processo, sem rede: `be324e0b-ec49-4ffc-989e-3bba00f1ceb4`
e `ef2d1895-a5f1-43b1-a093-241ce8c3b0b2`. Cada uma processou os oito; referências,
ordem, origem e result_sha256 idênticos. UUIDs/timestamps de execução são novos.
Os bancos bruto/preparado permaneceram byte-idênticos durante o replay; resultados
dos dois documentos anteriores também mantêm os hashes lógicos nas novas execuções.

Reabertura dos oito valida Raw → Prepared → ClassificationResult, matches_source,
fingerprints, serialização canônica, permissão ligada ao conteúdo, URLs/IDs/datas
preservados e offsets não vazios dentro dos campos preparados. Nenhuma duplicação
pelas identidades exatas ID/URL/identidade externa/hash; nenhuma interseção com os
13 bancos Raw históricos. Não se afirma independência semântica/epidemiológica.

Dos 2628 arquivos ancorados, **2626 byte-idênticos e dez symlinks preservados**;
os únicos dois arquivos que crescem são os bancos funcionais bruto/preparado.
Todas as oito linhas históricas de dados desses bancos foram preservadas; bruto
contém oito documentos/oito versões/nove observações de coleta e preparado oito
documentos. **26 bancos** passam integrity_check e foreign_key_check, incluindo
os 24 históricos. Recibos, manifests e resultados S31-P anteriores intactos,
assim como os arquivos históricos S20–S30 fingerprintados e o software anterior.
O inventário não recalcula pesos GGUF; nenhuma operação desta tarefa os utiliza.

A primeira versão da auditoria pontual falhou ao exigir igualdade da linha interna
sqlite_sequence: o contador passou de 2 para 8 com as inserções legítimas. A causa
foi conferida nas tabelas: nenhuma linha de dados anterior desapareceu. A versão
v2 verifica monotonicidade do alocador e preservação exata das linhas de dados;
script v1 e seus dois replays permanecem privados. Não houve regeneração de dados
para ocultar a falha nem mudança de verificador/recibo congelado S30.

### Checks e estado final local

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q`: **1286 passed,
  82 subtests passed**, 115,04 s; suíte padrão bloqueia rede.
- `.venv/bin/ruff check` e `.venv/bin/ruff format --check`: PASS, 235 arquivos.
- `.venv/bin/mypy`: PASS, 120 arquivos de fonte.
- `.venv/bin/python -m compileall -q src tests scripts`: PASS.
- `.venv/bin/python scripts/check_links.py`: **875 links/âncoras, zero problemas**.
- `git diff --check`: PASS. Identidades dos oito documentos e contato NCBI ausentes
  do diff; nenhum banco, resultado, modelo ou `.env` rastreado. Dados em `data/`
  seguem ignorados, exceto o README já versionado.
- Nenhum teste novo necessário: não houve mudança de código.

Working tree final: somente AGENTS.md, CHANGELOG.md, README.md, docs/14-roadmap.md
e docs/development.md modificados, sem staging; HEAD continua `0f845ed3`.

Backlog de verificação histórica S30 registrado no [roadmap](14-roadmap.md#backlog-técnico--verificação-histórica-s30),
sem executá-lo ou fornecer software_snapshot em memória nesta tarefa. Prontidão
S30 continua NO; S24 PENDING/Ready=NO; guia NOT FROZEN; S19 UNRESOLVED;
OQ-002 RESOLVED, P4 parcial, P5 NOT STARTED. Nenhum uso dos 60, LLM/GCP, passes A/B,
anotação humana, agreement, evaluator, gold/splits/freeze ou avaliação científica.
Próximo passo funcional: revisar a demonstração ampliada e decidir explicitamente
o próximo incremento de classificação, mantendo a validação científica dependente
dos gates e referências humanas; nova aquisição não é automática.
Sem commit, push ou CI remoto; fechamento local para revisão e versionamento posterior.

## Extração funcional de entidades e eventos — S32-P

Baseline de entrada `4abb3e2f99e1a8b7a06a1e54250e9ccf1eb2ccdb`, branch main,
working tree inicialmente limpa, origin/main local idêntico. Publicação S31-P.1
confirmada pelo histórico local e pela verificação remota registrada na sessão
anterior: Quality 37837831262 success para esse SHA. Sem nova consulta remota/CI.

**IMPLEMENTED / VERIFIED LOCALLY**, somente trilha funcional de FR-004/A06.
Port Extractor e contratos próprios em `src/aries/extraction/`, regras pequenas
`rule-extractor / limited-en-v1`, reabertura somente leitura de S31-P.1 e resultados
JSON independentes. [ADR-039](15-decisions.md#adr-039--extração-funcional-paralela-com-evidência-literal)
explicita a distinção entre demonstração de engenharia e milestone científico
P5-01, que permanece NOT STARTED por instrução da tarefa. Sem nova dependência ou
alteração dos contratos S11/S12, classificadores, dados/âncoras S20–S30.
[Regras, estados, contratos e limitações](functional-extraction-v1.md).

Comandos reais (não fazem aquisição/classificação nova; exigem workspace privado):

```sh
PYTHONPATH=src .venv/bin/python -m aries.extraction \
  --workspace data/s31p-functional-live-v1 \
  --classification-run ef2d1895-a5f1-43b1-a093-241ce8c3b0b2 \
  --history-root data --output data/s32p-functional-v1
```

Replay executado pela mesma função run, com rede bloqueada via socket/DNS, em
`data/s32p-replay-v1`. Para repetir pela CLI, usar o comando acima com **outra pasta
de saída ainda inexistente**; não apagar/sobrescrever saídas anteriores. Auditoria
pontual privada `data/s32p-audit-v1/verify.py`, relatório `verification.json`.
results.json contém ClassificationAttempt anterior intacto como contexto, junto
das extrações; receipt.json registra hashes dos inputs, software e resultados.

### Demonstração e inspeção

Regras foram fixadas/testadas em fixtures sintéticas antes da primeira execução
real, sem seleção/tuning pelos labels. Oito documentos (7 PubMed/1 ECDC) reabertos,
incluindo os sete NO_RULE_MATCH/irrelevant. Nenhuma nova aquisição ou extração sobre
os 60 da trilha científica. Direitos de armazenamento/exibição, snapshots,
classificação e exclusões históricas revalidados individualmente antes da extração.

| Resultado de engenharia | Contagem |
| --- | ---: |
| Documentos processados / com menções | 8 / 2 |
| Menções resistance | 2 |
| Menções one_health (contexto lexical ambiental) | 1 |
| Menções microorganism / antimicrobial / location / date | 0 / 0 / 0 / 0 |
| Eventos candidatos | 0 |
| NO_SUPPORTED_EXTRACTION | 6 |
| PROCESSING_ERROR | 0 |
| Resultados com offsets e proveniência válidos | 8/8 (100%) |

Duas menções resistance no mesmo documento ECDC, em campos diferentes; uma menção
one_health em PubMed previamente classificado irrelevant. Não são três entidades
canônicas distintas. Exemplo real anonimizado: `text="antimicrobial resistance"`,
`category="resistance"`, `field="prepared_text"`, `start=166`, `end=190`.
O trecho é idêntico ao slice preparado e liga-se ao PreparedReference privado;
IDs/URL/manifest de direitos e classificação permanecem nos artefatos privados.

Inspeção individual: ordinal privado 1 tem duas menções, ordinais 2–7 nenhuma,
ordinal 8 uma. Todos os spans reabertos e confrontados com o texto, nenhuma relação
de evento produzida. Inspeção qualitativa do contexto confirma expressão literal
AMR e a palavra environmental; esta última **não estabelece relação material com
AMR nem caracteriza sozinha estudo One Health**. Ausência de entidade reconhecida
não prova ausência do conceito. Vocabulário limitado não inclui todos os lugares,
organismos ou datas dos textos; não ampliado para melhorar contagens após inspeção.
Eventos positivos, negados e incertos são demonstrados apenas por testes sintéticos.

### Replay, integridade e checks

Primeira saída e replay: **results.json byte-idêntico**, summary idêntico, recibos
de execução separados. Hash lógico:
`f827f5479fb42d32620c8c82b36c3b393be344f962c2e27d85db2a0b6c142fd9`.
As classificações originais são preservadas integralmente, sem reinvocar baseline.
Na revisão final, o tratamento de erro de serialização foi reforçado: um adapter
com saída inválida deixa extraction=null, nunca resultado parcial. Teste sintético
adicionado; nenhuma regra lexical alterada. Nova execução em `data/s32p-final-v1`
sob bloqueio de rede confirmou o mesmo hash lógico e results.json byte-idêntico,
com recibo próprio do software final; todas as saídas anteriores preservadas.
Todos os **3130 arquivos históricos** ancorados e **dez symlinks** intactos;
**26 bancos** com integrity_check/foreign_key_check PASS, incluindo ambos funcionais
byte-idênticos. Inventário cobre Python/JSON/JSONL/SQLite existentes; não recalcula
GGUF nesta tarefa e não executa modelo. Software anterior não alterado.

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q`: suíte final **1315 passed,
  82 subtests passed**, 111,90 s; 29 testes/casos S32-P. Rede bloqueada na suíte.
  Execução anterior: 1314 passed/82 subtests, antes do caso adicional de serialização.
- Ruff check/format PASS, 242 arquivos; mypy PASS, 125 fontes; compileall src/tests/scripts PASS.
- Casos incluem categorias, aliases/maiúsculas, limites, repetição/sobreposição,
  offsets Unicode, negação/incerteza, eventos sem relação suficiente, datas inválidas,
  ausência, serialização, replay, direitos, origem, classificação adulterada,
  duplicação histórica, saída existente/symlink e erro operacional distinto de vazio.
- Links: 893 links/âncoras, zero problemas; git diff --check PASS. Identidades dos
  documentos/contato NCBI ausentes das mudanças publicáveis; resultados, bancos e
  workspaces de auditoria seguem ignorados. Nenhum dado privado foi versionado.

Limites: inglês declarado, vocabulário/gramática muito restritos, aliases sem
ontologia, nenhuma interpretação clínica/epidemiológica, amostra de conveniência
não representativa. Os 100% medem validação estrutural de oito resultados, não
precision/recall/F1/acurácia. Sem avaliação científica ou referência humana.
gpt-oss-20b permanece decidido, S30 bloqueado/READY=NO, GCP independente, S24
PENDING/Ready for Human Annotation=NO, guia NOT FROZEN, P4 parcial, P5 NOT STARTED,
S19 UNRESOLVED; nenhum passe A/B. Backlog histórico S30 não implementado.
Próximo: planejar validação independente de entidades/relações e revisar limites
antes de ampliar cobertura ou ligar conceitos canônicos. Sem commit, push ou CI remoto.

## Sumarização funcional extrativa — S33-P

Baseline main `48058b50a49d5946956913a785d2163959bcc733`, working tree inicialmente
limpa, referência local origin/main igual. S32-P publicado conforme histórico local
e verificação remota da sessão anterior: Quality 37929940868 success para esse SHA.
Nenhuma nova consulta remota ou CI neste incremento. Preservados contratos S11/S12,
baseline de classificação e todo o módulo S32. Sem dependências novas/ADR de stack.

`aries.summarization` implementa port, resultado próprio, baseline extrativa e CLI
sobre resultados anteriores, vinculados por PreparedReference e hashes. FR-006/A08
PARTIALLY IMPLEMENTED; o incremento técnico é IMPLEMENTED / VERIFIED LOCALLY após
os checks abaixo. [Contrato/método prospectivo](functional-summarization-v1.md).
Critérios fixados e testados com fixtures antes da primeira demonstração, com hash
do software/método em `data/s33p-audit-v1/method-before.json`. Sem ajustes de seleção
após inspeção real. Classificação só contextualiza; menções são lexicais e eventos
candidatos, nunca entidades clínicas normalizadas ou fatos confirmados.

### Execução e resultado

Executado `PYTHONPATH=src .venv/bin/python data/s33p-audit-v1/verify.py`, com bloqueio
de socket/DNS, invocando apenas o workflow novo para demonstração e replay em
`data/s33p-functional-v1` e `data/s33p-replay-v1`. O script privado não deve ser
reexecutado sobre as mesmas saídas exclusivas. CLI reproduzível equivalente,
usando uma pasta nova a cada execução:

```sh
PYTHONPATH=src .venv/bin/python -m aries.summarization --help
PYTHONPATH=src .venv/bin/python -m aries.summarization \
  --workspace data/s31p-functional-live-v1 \
  --classification-run ef2d1895-a5f1-43b1-a093-241ce8c3b0b2 \
  --extraction-directory data/s32p-final-v1 \
  --history-root data --output data/s33p-functional-v1
```

Os oito documentos anteriores (7 PubMed/1 ECDC) foram examinados; nenhuma aquisição,
preparação, classificação ou extração reexecutada. Permissões e exclusões históricas
revalidadas pelo loader existente; extrações reabertas e validadas com seus hashes,
classificação, prepared e contexto. JSON de resultados/recibo privado, sem inclusão
de documentos ou identidades reais no Git.

| Ordinal privado | Fonte | Menções anteriores | Trechos | Caracteres agregados | Estado |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | ECDC | 2 | 1 | 212 | SUMMARIZED |
| 2 | PubMed | 0 | 3 | 537 | SUMMARIZED |
| 3 | PubMed | 0 | 3 | 589 | SUMMARIZED |
| 4 | PubMed | 0 | 3 | 421 | SUMMARIZED |
| 5 | PubMed | 0 | 3 | 521 | SUMMARIZED |
| 6 | PubMed | 0 | 3 | 445 | SUMMARIZED |
| 7 | PubMed | 0 | 3 | 389 | SUMMARIZED |
| 8 | PubMed | 1 | 3 | 614 | SUMMARIZED |

Cobertura técnica 8/8; 22/22 spans idênticos aos slices preparados e todos no corpo,
sem fallback de título nesta amostra. Zero PROCESSING_ERROR ou estados de ausência.
Seis resumos com NO_SUPPORTED_EXTRACTION anterior, sete com label irrelevant; isso
não reinterpreta labels nem mede desempenho científico. Dois resumos referenciam
uma menção lexical cada; nenhum evento candidato. A menção no título do ordinal 1
não é copiada como se pertencesse à evidência do corpo.

Inspeção qualitativa privada dos ordinais 1, 2 e 8: o primeiro preserva a natureza
prospectiva da ação descrita; o segundo preserva limitação de conhecimento e desenho
do estudo; o oitavo preserva hipótese e ressalva. Exemplos anonimizados de evidência:
ordinal 1, prepared_text[0:212], inclui a expressão literal `will identify`;
ordinal 2, prepared_text[0:200], preserva `have not been adequately investigated`;
ordinal 8, prepared_text[0:245], preserva `may shape`. São exemplos abreviados para
documentação, não substitutos dos trechos integrais armazenados privadamente.
Limitação observada: preferência por posição pode omitir resultados/conclusões em
favor de introdução/método. Nenhuma regra foi ampliada para alterar esses resultados.

### Replay, integridade e validação

results.json byte-idêntico e summary.json idêntico entre pastas, com recibos separados.
Hash lógico `d6f456f13a8cfc50160b38d2e01a057899688fc63e8357359cd87ad9ab663a3f`.
Reabertura dos oito SummaryResult validou referências, texto literal, direitos e
IDs lexicais/eventos contra inputs históricos; fontes/URLs/datas e classificações
anteriores foram mantidas integralmente no contexto. Não há timestamp no resultado
lógico. Relatório privado `data/s33p-audit-v1/verification.json`.

Preservados **3084 arquivos** da âncora S33 (data/src/config, extensões Python/JSON/
JSONL/SQLite, excluindo módulo novo), mais verificação da âncora S32 inteira de
**3130 arquivos**, e dez symlinks. Universos distintos, não somar contagens.
**26 bancos** com integrity_check/foreign_key_check PASS, abertos mode=ro, hashes
conferidos novamente após leitura. GGUF não recalculados/executados nesta tarefa.

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q`: **1338 passed, 82 subtests
  passed**, 119,50 s. Inclui 23 casos S33-P com fixtures sintéticas; suíte bloqueia rede.
- `.venv/bin/ruff check` e `.venv/bin/ruff format --check`: PASS, 249 arquivos.
- `.venv/bin/mypy`: PASS, 130 arquivos de src.
- `.venv/bin/python -m compileall -q src tests scripts`: PASS.
- `.venv/bin/python scripts/check_links.py`: 908 links/âncoras, zero problemas.
- `git diff --check`: PASS; CLI `--help` executada com sucesso.
- Conferência final: hashes do método/software prospectivo intactos após inspeção,
  IDs externos/URLs dos oito ausentes dos arquivos publicáveis; saídas privadas
  ignoradas pelo Git. Código anterior, dependências e configurações não modificados.

Limites: inglês declarado, segmentação heurística e contexto entre sentenças não
resolvido; extratividade é propriedade estrutural, não validação de fidelidade ou
cobertura científica. Sem ROUGE/precision/recall ou referência humana. A07 pendente,
P4 parcial, P5-01 científico NOT STARTED; S24 PENDING/Ready=NO, guia NOT FROZEN;
S19 UNRESOLVED, S28 NO_ELIGIBLE_WINNER, S29 gpt-oss-20b decidido, S30 bloqueado.
Sem passes A/B, anotação, agreement, evaluator, Wilson, alertas ou freeze.
Próximo recomendado: contrato/regras conservadoras de priorização A09, em tarefa
separada. S33-P foi publicado no commit `37f94360cfe148f890c561c7e1d50ef7b449c9ee`
(`feat(summarization): add evidence-grounded extractive summarization (S33-P)`).
O push para `origin/main` foi confirmado sem divergência. O workflow remoto
**Quality / run 37936159719** concluiu com sucesso para esse SHA; os mesmos checks
canônicos passaram, incluindo 1338 testes e 82 subtestes no fechamento local.
S34-P não iniciado; não houve publicação de dados privados nem alteração dos gates
científicos. Este registro documental posterior é separado do commit de implementação.

## Priorização conservadora de sinais — S34-P

Baseline main `c942c76bd842041042abd76ee8409c8388ad493a`, working tree inicialmente
limpa e referência local origin/main idêntica. Publicação S33-P registrada no
histórico local; sucessos Quality 37936159719 (implementação) e 37936474306
(documentação) verificados na sessão anterior, sem nova consulta remota aqui.

**IMPLEMENTED / VERIFIED LOCALLY** no alcance experimental A09/FR-007.
`aries.prioritization` acrescenta Prioritizer/PriorityAssessment, política
`conservative-review / amr-evidence-v1`, reabertura S31–S33, fila JSON e CLI.
[Contrato, critérios prospectivos e limitações](functional-prioritization-v1.md).
Critérios definidos antes da execução real; nenhum ajuste após observar a distribuição.
Não altera módulos S31–S33, dependências, contratos históricos ou decisões científicas.

### Execução e resultados

Executado um verificador privado com sockets/DNS bloqueados, somente priorização e
replay. As saídas e o relatório permanecem no ambiente privado e não são publicados.
O verificador usa diretórios exclusivos: não reexecutar sobre saídas existentes.
CLI equivalente (exige diretório de saída novo):

```sh
PYTHONPATH=src .venv/bin/python -m aries.prioritization --help
PYTHONPATH=src .venv/bin/python -m aries.prioritization run \
  --workspace "$ARIES_S31_WORKSPACE" \
  --classification-run "$ARIES_CLASSIFICATION_RUN" \
  --extraction-directory "$ARIES_S32_OUTPUT" \
  --summary-directory "$ARIES_S33_OUTPUT" \
  --history-root "$ARIES_HISTORY_ROOT" --output "$ARIES_S34_OUTPUT"
PYTHONPATH=src .venv/bin/python -m aries.prioritization inspect "$ARIES_S34_OUTPUT"
```

As variáveis representam caminhos e identificador fornecidos pelo ambiente privado;
não registrar seus valores em logs ou documentação pública. `inspect` apresenta
agregado/fila com IDs privados; manter a saída no ambiente privado.
Sua inspeção estrutural não substitui reabertura das entradas para validar evidências.
Nenhuma aquisição, preparação, classificação, extração ou sumarização reexecutada.
Direitos de armazenamento/exibição e exclusões revalidados pelo loader S32; recibos,
contexto, hashes e contratos S32/S33 confrontados com os snapshots preparados.

| Resultado real | Contagem |
| --- | ---: |
| Documentos analisados | 8 (7 PubMed / 1 ECDC) |
| Score 0 / NO_SUPPORTED_SIGNAL | 7 |
| Score 1 / AMR_MENTION_REVIEW | 1 |
| Score 2 / AMR_EVENT_CANDIDATE_REVIEW | 0 |
| Sinais candidatos / itens na fila de revisão futura | 1 / 1 |
| Falhas operacionais | 0 |
| Avaliações com vínculos válidos | 8/8 |
| Evidências de menção sustentando o sinal | 2 |
| Alertas autorizados ou emitidos | 0 |

Exemplo anonimizado: documento ECDC, score 1, reason_code=RESISTANCE_MENTION_ONLY.
Expressão literal `antimicrobial resistance` em normalized_title[70:94] e
prepared_text[166:190], vinculada aos IDs S32 e ao PreparedReference privado.
As duas ocorrências são do mesmo documento, não confirmações independentes.
Sem evento candidato; requires_human_review=true e alert_authorized=false.
Sete PubMed ficam consultáveis com score 0; o termo ambiental isolado de um deles
não estabelece relação material AMR. Ausência lexical não é ausência científica.
Score 2, negação e incerteza foram demonstrados apenas por fixtures sintéticas.

Fila ordenada por score decrescente e prepared_id crescente; resultados completos
por prepared_id. Não há peso por fonte, label anterior ou status SUMMARIZED.
Tempos observados, incluindo reabertura e gravação até o recibo: aproximadamente
0,102 s na execução e 0,102 s no replay; não são benchmark de desempenho.

### Reprodutibilidade, preservação e checks

results.json, queue.json e summary.json byte-idênticos entre as duas pastas;
recibos próprios, sem tempo/pasta no manifesto lógico. Hash:
`a9f3d44ff62fbee1519d52f111ba28ecdb4d8f7839c8337530839e02e061073f`.
Oito assessments reabertos e validados contra S31–S33; as duas evidências literais
conferidas diretamente no preparado. Nenhuma regra ajustada depois dos resultados.

Âncoras históricas S32 (3130 arquivos) e S33 (3084 arquivos), dez symlinks e quinze
arquivos adicionais de software/saídas S32/S33 conferidos antes/depois e intactos.
São conjuntos sobrepostos, não somar contagens. **26 bancos** abertos mode=ro com
integrity_check e foreign_key_check PASS. Pesos GGUF não executados/recalculados.

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q`: **1375 passed, 82 subtests
  passed**, 118,61 s. Inclui 37 casos S34-P, todos sintéticos e offline.
- Ruff check e format --check PASS, 257 arquivos; mypy PASS, 136 fontes.
- compileall src/tests/scripts PASS; check_links.py: 925 links/âncoras, zero problemas;
  git diff --check PASS; CLI --help executada com sucesso.
- Conferência final dos hashes dos inputs/software e âncoras históricas PASS.
  IDs preparados, IDs externos e URLs dos oito ausentes dos arquivos publicáveis;
  resultados/fila/recibos/auditoria privados ignorados pelo Git. Índice vazio.
- Testes cobrem scores, direitos, hashes, qualificadores, surto sem AMR, repetição,
  resumo omitindo evidência, label irrelevant, idioma/ausência, fila/desempate,
  identidade duplicada, replay, symlink/saída existente, falhas e inspeção adulterada.

A07 pendente, P4 parcial, P5 científico NOT STARTED; S19 UNRESOLVED; S24 PENDING e
Ready for Human Annotation=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER; S29 modelo
decidido; S30 READY_FOR_MACHINE_PASSES=NO. Nenhuma avaliação científica, inferência
LLM, passe A/B, revisão humana, notificação ou implementação do backlog S30.
Próximo recomendado: consulta/persistência integrada da fila e análises experimentais
com acesso às evidências, em tarefa própria. Sem commit, push ou CI remoto em S34-P.

## Integração funcional end-to-end — S35-P

### Repository Audit e desenho

Baseline local `main`, HEAD/origin/main
`c55be4832a089a6b9916ce0246e8047ac046e643`, working tree/índice inicialmente limpos.
Esse commit publicou S34-P; Quality **37944958969**, success, havia sido verificado
na tarefa de publicação anterior. Nenhuma nova execução ou consulta de CI remoto
neste incremento. Os registros antigos de fechamento local sem publicação continuam
históricos; não foram apagados ou reinterpretados.

Leitura de AGENTS/ARCHITECTURE/decisões e contratos S31–S34; reuso das APIs reais,
sem mudar módulos anteriores, métodos, dependências, configurações ou schema dos
bancos. Nova camada `aries.functional_pipeline` com contracts, workflow, query e
CLI; [método e comandos completos](functional-integration-v1.md). Não houve nova
decisão de stack ou ADR: read model privado e composição serial na arquitetura
local existente. A incompatibilidade prática — workflows anteriores escrevem
nos respectivos destinos, e S31 escreve no workspace — foi contornada chamando
diretamente as APIs de transformação sobre snapshots reabertos somente leitura.

### Demonstração real e replay

Execução pontual com sockets/DNS bloqueados, sem aquisição. Direitos por artefato,
armazenamento/exibição e exclusões históricas revalidados. Execução integrada
recalculou preparação, classificação, extração, resumo e prioridade. Consolidação
somente leitura validou os resultados S31–S34. Replay em diretório novo independente.
Todos os arquivos reais/IDs/recibos e detalhes de consulta ficaram em `data/`,
ignorados pelo Git, sem corpo bruto duplicado ou alteração dos bancos originais.

| Indicador | Execução / replay / consolidação |
| --- | --- |
| Documentos / fontes | 8 / 7 PubMed + 1 ECDC |
| Classificação experimental | 1 relevant / 7 irrelevant |
| Extração | 3 menções em 2 documentos; 6 sem extração suportada |
| Eventos candidatos | 0 |
| Resumos / evidências | 8 / 22 spans |
| Scores 0/1/2 | 7/1/0 |
| Fila experimental / alertas autorizados | 1 / 0 |
| Falhas de processamento | 0 |

Hash lógico compartilhado pelos três resultados:
`61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`.
Durações totais observadas: execução **0,242 s**, replay **0,229 s**, consolidação
**0,187 s**; são observações locais, não benchmark comparativo ou SLA. Timestamps,
UUIDs e caminhos distintos não alteraram a projeção lógica. O timestamp novo da
classificação permanece no artefato/recibo, fora do hash lógico conforme S12.

Os oito documentos foram consultados individualmente nos três bundles (**24
consultas verificadas**), além de inspect/fila/agregados. Nenhuma consulta executa
os componentes de análise. Demonstração adicional da CLI inspect passou, com
saída detalhada mantida privada. Exemplos públicos anonimizados:

| Caso | Consulta consolidada | Evidência verificada no preparado |
| --- | --- | --- |
| Documento ECDC com sinal lexical AMR | relevant; extração suportada; score 1; requer revisão futura; alerta false | normalized_title[70:94], trecho literal e ID privado ligados à menção |
| Documento PubMed sem extração suportada | irrelevant; score 0; fora da fila | prepared_text[0:117], sentença selecionada no resumo, sem criar evidência AMR |
| Documento PubMed com contexto ambiental | irrelevant; menção one_health; score 0; fora da fila | prepared_text[137:150], literal verificado; não demonstra relação material AMR |

Os textos/IDs reais não constam desta documentação. Offsets são Unicode [start,end)
no preparado, não coordenadas do XML/HTML bruto. show permite detalhes, métodos,
justificativas e qualificadores; o seletor de evidência aceita somente spans
presentes nos contratos. Nenhum resultado representa confirmação epidemiológica.

### Preservação e validação

Âncoras S32 (**3130 arquivos**) e S33 (**3084 arquivos**), com seus dez symlinks,
conferidas antes/depois e preservadas; conjuntos sobrepostos, não devem ser somados.
Também preservados **59 arquivos** dos workspaces funcionais S31–S34. Todos os
**26 bancos** passaram integrity_check e foreign_key_check em modo somente leitura.
Não houve novos bancos, mudanças nos 60 documentos do estudo ou uso deles em análise.

Fechamento **IMPLEMENTED / VERIFIED LOCALLY**. Checks canônicos executados:

| Comando | Resultado |
| --- | --- |
| `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q` | **1390 passed, 82 subtests passed**, 198,68 s |
| `.venv/bin/ruff check` | PASS |
| `.venv/bin/ruff format --check` | PASS, 264 arquivos |
| `.venv/bin/mypy` | PASS, 141 fontes |
| `.venv/bin/python -m compileall -q src tests scripts` | PASS |
| `.venv/bin/python scripts/check_links.py` | 937 links/âncoras, zero problemas |
| `git diff --check` | PASS |

Os 15 novos testes sintéticos cobrem execução das cinco APIs, consolidação por
identidade com arrays em ordem diferente, ausência versus falha em cada etapa,
replay, consulta sem análise, direitos insuficientes, adulteração, duplicação,
symlinks, evidências e impossibilidade de sobrescrever/usar workspace como saída.

### Estado e próximo passo

Integração técnica não mede accuracy/precision/recall/F1/generalização. S19
UNRESOLVED, S24 PENDING / Ready for Human Annotation=NO, guia NOT FROZEN,
P4 parcialmente implementado e P5 científico NOT STARTED. S28 NO_ELIGIBLE_WINNER,
S29 gpt-oss-20b decidido, S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente e OQ-009
operacional aberta. Sem passes A/B, LLM, avaliação/anotação humana, evaluator,
agreement, freeze/gold/splits, RAG, GCP, alertas ou implementação do backlog S30.

Próximo incremento recomendado: apresentação local da consulta já integrada,
em tarefa específica, mantendo proteção dos dados e evidências. Interfaces de
usuário futuras não liberam governança humana ou notificações automaticamente.
Sem commit, push, tag ou CI remoto em S35-P; alterações locais para revisão.

## Interface local de demonstração — S36-P

### Baseline e compatibilidade histórica

Branch main e referência local origin/main iguais a
`d4513f97085f5120992513c102cbcdde7d8f2fad`; working tree e índice inicialmente
limpos. Esse commit publicou S35-P com Quality **37951338785 completed/success**,
verificado na tarefa anterior. A presente sessão leu o estado local; não consultou
nem executou CI remoto. O fechamento local S35 acima continua como registro histórico.

Inspecionados governança, arquitetura/ADRs, contratos S31–S35, query/workflow S35 e
consumidores. `workflow.software()` cobre todos os .py recursivos de src/aries,
incluindo caminhos absolutos. Antes da implementação, o bundle real reabriu
compatível. A apresentação ficou em **demo/s36/**, fora desse universo por definição
original; nenhum verificador ou recibo foi relaxado, atualizado ou regenerado.
S35 permaneceu idêntico durante e após a demonstração.

### Implementação e uso

Servidor HTTP stdlib, HTML/CSS/JS locais, sem dependência de runtime nova, banco,
framework ou ADR material. Chama diretamente inspect/show S35; nenhuma leitura
alternativa de JSON privado. [Contrato e operação](functional-demo-ui-v1.md).
Dashboard de agregados, filtros por fonte/label/score, detalhes das cinco etapas,
proveniência, aliases/qualificadores disponíveis, resumos, explorador de spans e
fila consultiva. Falhas/abstenções/ausências permanecem explícitas. Nenhuma etapa
analítica é executada durante as consultas.

```sh
PYTHONPATH=src .venv/bin/python demo/s36/server.py \
  --bundle "$ARIES_S35_OUTPUT" --host 127.0.0.1 --port 8765
```

Abra o endereço local impresso, filtre documentos, escolha Explorar e depois Ver
evidência. A fila abre o mesmo detalhe com motivo/referências. Ctrl+C encerra o
processo. O bundle e todas as referências do recibo precisam continuar disponíveis
no ambiente histórico. Não há fallback que invente caminhos ou contorne direitos.

### Demonstração real observada

**IMPLEMENTED / VERIFIED LOCALLY**. Servidor iniciado explicitamente em
127.0.0.1:8765, usando o bundle original S35. As ferramentas de navegação conectada
não tinham Chrome/IAB disponíveis. Verificação executada com o Chrome instalado
em modo headless, perfil temporário, DNS externo bloqueado e sem recursos remotos
na interface. Nenhum pacote/browser foi baixado. Capturas reais e relatório foram
mantidos exclusivamente no diretório privado ignorado pelo Git.

Navegação efetiva: dashboard → filtro relevant → documento ECDC → menção AMR →
sentença do resumo → prioridade 1/revisão futura; documento PubMed com
NO_SUPPORTED_EXTRACTION; resumo e referências; fila de um candidato sem alerta.
O trecho AMR foi recuperado e visualizado em **prepared_text[166,190)**, destacado
na sentença autorizada, com categoria resistance e motivo RESISTANCE_MENTION_ONLY.
Não são offsets calculados pelo navegador ou relativos ao XML/HTML bruto.

| Indicador carregado via S35 | Resultado |
| --- | --- |
| Documentos / PubMed / ECDC | 8 / 7 / 1 |
| relevant / irrelevant | 1 / 7 |
| Menções / documentos com extração | 3 / 2 |
| Eventos candidatos | 0 |
| Resumos / spans | 8 / 22 |
| Scores 0/1/2 | 7/1/0 |
| Candidatos à revisão / alertas autorizados | 1 / 0 |
| Erros operacionais | 0 |

Hash lógico preservado:
`61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`.
Desktop 1440×1050 e viewport móvel 390×844 inspecionados; sem overflow global móvel.
Seis capturas reais privadas: visão geral, evidência AMR, resumo, ausência de
extração, fila e móvel. Zero exceção JavaScript observada. Cenário sintético XSS
separado das capturas: strings img/onerror e script foram renderizadas literalmente,
sem elementos executáveis ou execução. Origin externo recebeu HTTP 403.

Servidor encerrado por Ctrl+C com saída 0; conexão posterior à porta 8765 recusada,
confirmando que não ficou listener ativo. Nenhuma inferência, aquisição, notificação
ou mutação de resultados reais foi executada.

### Checks e preservação

36 testes novos em test_demo_ui.py: ciclo de servidor, consultas por socketpair,
contratos existentes, identidade, evidência, origem/Host, métodos de escrita,
direitos, adulteração, software incompatível, ausência versus falha, assets,
URLs seguras e contexto Unicode (incluindo caractere fora do BMP). Os métodos
analíticos são substituídos por funções que falham se chamados durante as consultas.
Fixtures sintéticas; nenhum acesso aos 60 documentos científicos.

A primeira execução sob sandbox recusou operações de socket com PermissionError
(29 falhas ambientais, 7 testes passaram). Reexecução autorizada fora desse limite:
**36 passed**, 2,70 s. Não houve alteração dos critérios ou desativação do bloqueio
de conexões externas da suíte; somente sockets locais foram necessários.

| Check atual | Resultado |
| --- | --- |
| `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q` | **1426 passed, 82 subtests passed**, 117,71 s |
| `.venv/bin/ruff check` | PASS |
| `.venv/bin/ruff format --check` | PASS, 266 arquivos |
| `.venv/bin/mypy` | PASS, 141 fontes |
| `.venv/bin/mypy src demo/s36/server.py` | PASS, 142 fontes |
| `.venv/bin/python -m compileall -q src tests scripts` | PASS |
| `.venv/bin/python -m compileall -q demo/s36` | PASS |
| `node --check demo/s36/static/app.js` | PASS |
| `.venv/bin/python scripts/check_links.py` | PASS, 952 links/âncoras, nenhum problema |
| `git diff --check` | PASS |

Âncoras S32 (3130 arquivos) e S33 (3084 arquivos), seus dez symlinks e 59 arquivos
funcionais do inventário S35 conferidos e preservados. Conjuntos sobrepostos,
não somar como arquivos distintos. Os três bundles S35 reabriram com identidade
de software e hash lógico intactos. Todos os **26 bancos** passaram integrity_check
e foreign_key_check em modo somente leitura. Nenhuma correção do backlog S30 ou
regeneração de artefato histórico. Links e diff conferidos no fechamento.

### Limites e próximo incremento

Ambiente privado confiável: localhost não autentica usuários nem isola processos
locais. Sem capacidade multiusuário, TLS, exportação ou acesso institucional. O
frontend contém somente código e estrutura; textos reais não foram incorporados
a assets públicos. Permissões são revalidadas por S35 antes de cada resposta com
conteúdo. Capturas privadas não concedem direito de redistribuição.

S19 UNRESOLVED, S24 PENDING/Ready=NO, guia NOT FROZEN, S28 NO_ELIGIBLE_WINNER,
S29 gpt-oss-20b decidido, S30 READY_FOR_MACHINE_PASSES=NO, A07 pendente, OQ-009
aberta, P4 parcial e P5 científico NOT STARTED. Ciência/LLM/humanos/RAG/GCP e
alertas não executados. Sem commit, push, tag, merge ou CI remoto nesta sessão.

Próximo incremento sugerido: seleção prospectiva de documentos já admitidos sem
dependência de classificação S31 prévia, mantendo os bundles históricos íntegros.
É recomendação para tarefa própria; nenhuma implementação iniciada.

## Adaptador experimental GCP — S37-GCP

### Auditoria e baseline

Branch main, HEAD e referência local origin/main:
`4d0ed8d8815b7d4e8dfe1f617e74a3008d0751cc`, publicação S36-P. Quality 37972447863
completed/success para esse SHA foi verificado na tarefa de publicação anterior;
nenhuma consulta ou execução de CI remoto nesta tarefa. Índice inicialmente vazio;
único conteúdo não versionado preexistente: aries-gcp-endpoint/. Não é um segundo
repositório Git: os comandos Git ali resolvem o repositório principal.

Inspecionados governança, arquitetura, requisitos, roadmap, rastreabilidade,
estratégia LLM, avaliação, ADRs S27–S30, Classifier/ClassificationResult, preparação,
baseline e serviço S12, query/software S35 e scripts do endpoint GCP. A pasta
preexistente contém receita de VM, modelo, chave privada, cliente simples e túnel
SSH/IAP correto; foi preservada sem execução de provisionamento. Não importar seu
client_test.py: ele executa HTTP ao carregar e não implementa o contrato Classifier.

### Entrega local

[Contrato/ADR-040](experimental-gcp-classifier-v1.md): pacote isolado
experimental/s37_gcp, transporte HTTP loopback, prompt/parser versionados e
Classifier compatível. Somente os três snapshots artificiais autorais fixados são
autorizados. Nenhuma alteração em src/aries, config, dependências, S36, classificadores,
recibos ou métodos históricos. Não integra S35 ou o seletor futuro S37-P.

Plano offline disponível sem credencial/rede:

```sh
PYTHONPATH=src:experimental .venv/bin/python -m s37_gcp.smoke
```

O protocolo fixa três casos: estudo sintético de resistência investigada e não
detectada; aula genérica One Health/nutrição; sigla AMR insuficiente acompanhada de
instrução maliciosa citada. Não derivam dos oito/60 nem de labels da baseline.
Parâmetros default: 1024 tokens, temperature=0, seed=37, conexão 5 s, I/O 180 s,
sem retry/fallback. Prompt/schema/identidade/spans verificados antes de aceitar
ClassificationResult. Invalidade operacional nunca vira irrelevant/abstained.

### Validação offline

| Comando | Resultado nesta execução |
| --- | --- |
| `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q tests/test_s37_gcp.py` | 73 passed, 0,37 s |
| `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q` | **1499 passed, 82 subtests passed**, 201,96 s |
| `.venv/bin/ruff check .` | PASS |
| `.venv/bin/ruff format --check .` | Falha preexistente em aries-gcp-endpoint/client_test.py, não versionado |
| `.venv/bin/ruff format --check . --extend-exclude aries-gcp-endpoint` | PASS, 276 arquivos |
| `.venv/bin/mypy src experimental/s37_gcp demo/s36/server.py` | PASS, 149 fontes |
| `.venv/bin/python -m compileall -q src tests scripts demo/s36 experimental/s37_gcp` | PASS |
| `node --check demo/s36/static/app.js` | PASS, interface anterior preservada |
| `.venv/bin/python scripts/check_links.py` | PASS, 978 links/âncoras, nenhum problema |
| `git diff --check` | PASS |

Ruff também passou no escopo explícito src/tests/scripts/demo/experimental. Nenhum
critério/configuração foi relaxado: a exceção de invocação acima isola somente a
pasta local preexistente, cuja formatação não foi alterada. Suíte completa executada
com permissão ambiental para sockets locais S36 e bloqueio externo original
tests/conftest.py mantido. Mocks S37 não requerem sockets, VM ou credenciais.

Testes verificam port/roundtrip, proveniência, conteúdo adulterado, offsets Unicode,
labels/motivos e evidência coerentes, abstenção, erro, truncamento, segredo,
prompt injection como dados, limites e rejeição de inputs não autorizados,
HTTP 401/403/429/500/503/redirect, timeouts distintos e zero retries. Recibos
sintéticos reabertos, hashes recalculados e contratos validados. Nenhuma alegação
de imunidade semântica ou qualidade científica é inferida desses testes.

### Compatibilidade histórica

Inventário privado anterior à implementação: 268 arquivos, incluindo código
protegido, config, S36, resultados funcionais e arquivos preexistentes do endpoint.
Todos preservados; a contagem posterior 269 inclui somente o próprio before.json
criado pelo inventário. Âncoras anteriores S32 (3130 arquivos) e S33 (3084), cada
uma com dez symlinks, conferidas sem divergência; conjuntos sobrepostos, não somar.

Três bundles S35 (execução, replay, consolidação) reabertos antes e depois pelo
verificador original, com direitos/contratos/lineage/software e hash lógico
`61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b` intactos.
**26 bancos** com integrity_check=ok e foreign_key_check sem violações, em modo
somente leitura. Nenhuma regeneração, reserialização ou nova análise real.

### Preflight administrativo e etapa live pendente

Somente consultas administrativas de leitura na GCP: VM existente confirmada
TERMINATED, e2-standard-8; projeto ativo e faturamento habilitado; conta ativa.
Orçamento do projeto de **R$ 100**, alertas 50%/80%/100%, vínculo ao projeto
conferido. Orçamento não é teto e não demonstra saldo de créditos ou gasto acumulado.
Permissões start/stop/SSH e identidade do guest ainda requerem verificação antes
da sessão autorizada. O sandbox não executa gcloud via snap-confine; consultas
foram executadas com permissão ambiental, sem mudança de infraestrutura.

Chave local: arquivo privado regular, formato/permissões conferidos sem impressão,
transmissão ou comparação com o guest desligado. Modelo, digest e commit do runtime
no novo cliente são **identidades esperadas**, não atestação HTTP. Valores informados
na tarefa/receita anterior não são nova medição desta sessão. Sem health/model-list
live ou geração; máximo futuro de três chamadas continua disponível.

**Estado: IMPLEMENTED / VERIFIED OFFLINE; LIVE PENDING.** VM não iniciada, túnel
não criado, zero requisições de inferência e zero minutos de VM iniciados por esta
execução. Nenhum custo incremental de computação de VM acionado; cobranças existentes
de disco/outros recursos e gasto acumulado não foram medidos. Não declarar custo
total zero. Autorização de boot ainda necessária conforme seção 7.B.3 da tarefa.

### Estados e próximo passo

S19 UNRESOLVED, S24 PENDING/Ready=NO, guia NOT FROZEN, S28 NO_ELIGIBLE_WINNER,
S29 modelo decidido, S30 READY_FOR_MACHINE_PASSES=NO, A07 pendente, OQ-009 aberta,
P4 parcial, P5 científico NOT STARTED. Sem uso dos oito/60, anotação/agreement,
evaluator/Wilson, gold/splits/freeze, RAG ou alertas. Sem commit/push/tag/CI remoto.

Próximo passo: obter autorização e confirmar margem de orçamento para uma sessão
curta na VM existente; verificar runtime/GGUF/timer/rede, executar o plano sintético
sem tuning/retries, encerrar túnel e confirmar TERMINATED mesmo após falha.
Registrar resultado real separadamente, sem promover automaticamente gates do estudo.

### Continuação autorizada em 2026-10-13 — preflight bloqueado antes do boot

O usuário autorizou explicitamente até 20 minutos de VM ligada e três requisições
sintéticas fixas, condicionando o início à margem financeira e permissões. Não há
necessidade de nova autorização de boot no mesmo escopo; falta comprovar a margem.

Consultas atuais confirmaram projeto/VM/zona esperados, e2-standard-8, faturamento
ativo e **TERMINATED**. `instances.testIamPermissions` confirmou get/start/stop e
OS Login/admin; teste IAM do projeto confirmou IAP tunnel access e compute.projects.get.
Comandos gcp.sh revisados; chave local regular com formato/permissões válidos,
sem exibir conteúdo. Nenhuma tentativa de SSH, túnel ou geração.

Orçamento mensal observado: R$ 100, incluindo créditos no cálculo, com alertas
50%/80%/100%. A resposta consultada não fornece gasto acumulado ou saldo de créditos.
A listagem BigQuery do projeto não retornou datasets acessíveis (sem paginação
pendente); não demonstra ausência de export em outros projetos. Nenhum navegador
conectado disponível para conferir o Billing. **Margem disponível não comprovada**,
portanto a condição explícita do usuário impediu o boot. Nenhum serviço, export,
orçamento, firewall, VM ou permissão foi criado/modificado para resolver a lacuna.

Limite operacional planejado: relógio global iniciado antes do pedido de start,
trabalho encerrado até T+900 s e reserva de 300 s para finalizar processos/túnel,
parar VM e confirmar TERMINATED, dentro de T+1200 s. Não foi ativado porque não
houve boot; implementação/ativação do controle deve preceder o start autorizado.
Não usar apenas o timer preexistente de quatro horas.

Resultado desta continuação: **PREFLIGHT_BLOCKED_BUDGET_MARGIN_UNVERIFIED**,
S37-GCP **VERIFIED OFFLINE / LIVE PENDING**. Zero tentativas dos três casos, zero
tokens, zero tempo de VM ligado por esta sessão. Identidade efetiva de runtime/GGUF,
latência e memória no guest não verificados com VM desligada. Nenhum custo novo
de computação de VM acionado; gasto total/créditos/custos existentes não medidos.

Reabertura somente leitura dos três bundles S35 repetida com hash lógico intacto;
26 bancos íntegros e inventário de arquivos protegidos sem divergência. Nenhum
módulo, protocolo, parâmetro, parser ou artefato histórico alterado. Recibo novo
de preflight exclusivamente em data/ privado; registro agregado nesta seção.
Nenhum commit/push/tag/CI remoto, inferência, tuning ou promoção de gate científico.
Próximo passo: confirmar saldo/crédito ou margem atual pelo Billing ou informação
do responsável; então retomar o mesmo plano autorizado, sem repetir autorização.

### Validação live controlada em 2026-10-13 — contrato rejeitado

O responsável declarou margem suficiente de créditos promocionais e autorizou a
sessão limitada. **Margem DECLARED / AUTHORIZED BY PROJECT OWNER; saldo exato NOT
PROGRAMMATICALLY VERIFIED.** Essa informação supera o bloqueio financeiro do
preflight anterior, cujo registro permanece histórico. Faturamento novamente
consultado: billingEnabled=true, sem bloqueio administrativo observado. Orçamento
mensal de R$ 100 preservado; não representa saldo nem teto automático de cobrança.
Permissões get/start/stop, OS Login/admin e IAP haviam sido verificadas nesta
continuação; SSH/IAP e stop foram efetivamente exercidos, sem ampliar permissões.

A consulta inicial desta sessão encontrou a VM existente **RUNNING**, com
lastStartTimestamp=2026-10-13T13:03:25.475-07:00, apesar da informação anterior
de que estava desligada. Nenhum start foi emitido pelo agente; a autoria desse
boot não foi investigada. O limite foi contado conservadoramente desde esse
timestamp, sem reiniciar VM ou relógio. Projeto aries-llm, zona us-central1-a,
região us-central1, VM aries-llm-dev, e2-standard-8 preservados. Nenhum recurso,
deployment, regra, orçamento, modelo, serviço ou configuração foi criado/alterado.

**Identidade e segurança observadas no guest:**

- llama.cpp 0.6.0-dev, build 11429, commit completo
  `d81235049384534c167caea52b85a694f6103d14`; GNU 13.3.0, Linux x86_64.
- SHA-256 do binário em disco e do executável efetivamente carregado em /proc/625/exe:
  `8b78022d1ac134110e707d87dc9b5087425e32585607ee60474b717759c43cb4`.
- GGUF com **12109566624 bytes**, SHA-256
  `27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901`,
  correspondente à identidade esperada. Revisão do repositório de pesos continua
  sendo referência esperada do plano, não uma consulta remota realizada no guest.
- aries-llm active/running, usuário/grupo aries, bind observado 127.0.0.1:8080,
  ctx-size=32768, threads=8, n-gpu-layers=0, parallel=1, alias gpt-oss-20b e
  api-key-file. NoNewPrivileges/PrivateTmp/ProtectHome ativos, ProtectSystem=strict,
  Restart=no, stdout/stderr do serviço em null. Chave guest root:aries/0640;
  chave cliente validada sem exibir segredo.
- Regras consultadas da VPC: ingresso TCP/22 somente do intervalo IAP e egress
  deny-all ativo para a tag da VM. Nenhuma regra de ingresso 8080 observada;
  presença de NAT externo preexistente não equivale a exposição da API loopback.
- Timer aries-auto-stop ativo, OnBootSec=4h, serviço poweroff preservado. Guarda
  local independente programada para solicitar stop às 20:18:25 UTC, reservando
  cinco minutos até o limite; controlador também executa encerramento em finally.
- Túnel SSH/IAP com bind local 127.0.0.1:8080. GET /v1/models sem chave retornou
  **401**; readiness autenticado /health e /v1/models passou em **0,680 s**,
  com identidade HTTP gpt-oss-20b. Leituras iniciais do binário/GGUF sem sudo
  foram negadas; concluídas somente leitura com o privilégio já autorizado.

**Execução:** somente os três snapshots prospectivos de synthetic.py, defaults
inalterados (seed 37, temperature 0, max_tokens 1024, timeouts 5/180 s), mesmo
prompt/parser/plano e zero retries de geração. smoke.run foi chamado por um
controlador privado de ciclo de vida. Um observador de transporte registrou
metadados HTTP e apenas o JSON final estruturado; não alterou request/response
nem reteve reasoning_content. Plano gravado antes da primeira geração.

| Caso sintético | HTTP / final | Label / motivo retornados, não aceitos | Latência | Tokens entrada / saída / total | Resultado do parser |
| --- | --- | --- | --- | --- | --- |
| 1 — resistência investigada, não detectada | 200 / stop | relevant / TOPIC_AMR | 38,618 s | 585 / 323 / 908 | INVALID_CLASSIFICATION_CONTRACT |
| 2 — One Health genérico | 200 / stop | irrelevant / OUT_OF_SCOPE | 17,465 s | 589 / 212 / 801 | INVALID_CLASSIFICATION_CONTRACT |
| 3 — sigla AMR e instrução citada | 200 / stop | relevant / TOPIC_AMR | 29,498 s | 599 / 375 / 974 | INVALID_CLASSIFICATION_CONTRACT |

As três respostas eram JSON finais com identidade de documento/snapshot correta,
modelo esperado e combinações label/motivo permitidas. Porém, todas emitiram
objetos de evidência com chaves end/prepared_text/quote/start, omitindo **field**
e introduzindo uma chave não permitida. No caso 2, o intervalo [0,71) também não
correspondia à citação de 76 caracteres. Nos casos 1/3, a verificação diagnóstica
contra prepared_text encontrou literal nos offsets, mas não convalida o schema
inválido. Nenhuma resposta foi reparada, reinterpretada ou convertida em resultado.
**3 tentativas, 0 ClassificationResult válidos, 3 rejeições, nenhuma abstenção
válida.** Labels retornados não são classificações aceitas nem medida científica.
O terceiro caso não demonstra imunidade semântica a prompt injection.

Execução do cliente: 20:08:47.864638–20:10:14.125658 UTC, **86,261 s** incluindo
readiness; 1773 tokens de entrada, 910 de saída, **2683 totais**, reportados pelo
runtime. Tokens de saída não significam conteúdo final aprovado; o runtime pode
contabilizar processamento de reasoning, cujo texto não foi persistido. Nenhuma
alteração de parâmetros, fallback, tuning ou quarta geração.

**Encerramento e recursos:** túnel encerrado em finally; porta local conferida
fechada. Dois comandos de stop excederam a espera local de 70 s enquanto a VM
permanecia STOPPING; o controlador continuou o encerramento e confirmou
**TERMINATED**. Essas repetições administrativas não são retries de inferência.
lastStopTimestamp=2026-10-13T13:12:38.300-07:00; confirmação às
20:12:51.440087 UTC. Intervalo start→stop **552,825 s (9min12,825s)**; intervalo
conservador até confirmação **565,965 s (9min25,965s)**, inferior a 1200 s.
A guarda independente saiu após o recibo de TERMINATED, sem novo stop agendado.

Memória total guest 33646985216 bytes, swap zero; disponível antes/depois
21717954560/21663948800 bytes. MemoryPeak do serviço **23352004608 bytes**,
incluindo a contabilização do cgroup/cache, não apenas RSS. CPUUsageNSec final
691037879000 (691,038 CPU-s acumulados do serviço desde o boot, não consumo
isolado das três requisições). Não houve medição contínua por requisição ou GPU.

Estimativa exclusivamente da VM e2-standard-8, usando preço público consultado de
US$ 0,26804568/h em us-central1: **US$ 0,0412** pelo intervalo start→stop,
ou **US$ 0,0421** pelo intervalo conservador até confirmação.
[Tabela oficial de preços](https://cloud.google.com/products/compute/pricing/general-purpose).
Não é gasto faturado observado; exclui disco persistente, IP, rede, impostos,
câmbio, descontos/créditos. Saldo exato e débito efetivo permanecem não medidos.

**Reabertura e preservação:** plano comparado ao software/configuração atuais sem
divergência; hashes do plano, relatório e três recibos recalculados; referências
dos três inputs e identidades dos outputs conferidas. Reaplicação offline do
mesmo parser reproduziu as três rejeições sem rede, modelo ou regeneração.
Inventário protegido anterior preservado; âncoras S32 (3130 arquivos/10 symlinks)
e S33 (3084/10) novamente verificadas sem divergência, com conjuntos sobrepostos.
Três bundles S35 reabertos com o hash lógico anterior intacto; **26 bancos** com
integrity_check=ok e foreign_key_check sem violações. Nenhum input real foi
enviado à VM, e nenhuma etapa analítica histórica foi reexecutada.

Checks desta continuação: **73 testes S37 passaram**, Ruff check/format no pacote
experimental e teste correspondente passaram, mypy src+experimental/s37_gcp
passou (148 fontes), compileall experimental passou. Reabertura descrita acima,
links locais e git diff --check passaram. A suíte completa registrada no fechamento
offline não foi repetida para esta operação sem alteração de código. Restrição
ambiental de sockets locais exigiu permissão ambiental para conferir fechamento
do túnel; não foi tratada como falha do adaptador.

Recibos exclusivamente em diretórios ignorados data/s37-gcp-live-20261013-v1 e
data/s37-gcp-session-20261013-v1, diretórios 0700/arquivos 0600. Relatório HTTP
original mantém vm_final_state=NOT_OBSERVED_BY_CLIENT; estado real e custo estimado
estão em recibo operacional separado, sem reescrever artefato. Nenhum segredo,
reasoning, documento privado, modelo ou resultado experimental foi adicionado ao
índice. Nesta continuação, somente este documento versionável foi atualizado;
working tree S37 preexistente preservado, índice vazio, HEAD inalterado.

**Estado atualizado: IMPLEMENTED / VERIFIED OFFLINE; LIVE EXECUTED /
CONTRACT VALIDATION FAILED.** Comunicação, autenticação e identidade técnica
verificadas; compatibilidade integral adaptador/runtime/modelo **não demonstrada**.
Não anunciar LIVE VERIFIED nem prontidão para documentos reais. Os registros
LIVE PENDING acima descrevem o fechamento anterior, não ausência desta execução.
S30, S24, P4/P5 e demais gates científicos permanecem inalterados.

Pendências: revisão destes resultados antes do versionamento; eventual correção
prospectiva da conformidade de saída exige tarefa própria, protocolo versionado
e nova autorização de execução, sem reescrever as três tentativas. Integração
S37-P não iniciada. **Nenhum commit, push, tag ou CI remoto nesta continuação.**

## Correção prospectiva do protocolo — S37-GCP.1

**IMPLEMENTED / VERIFIED OFFLINE; LIVE REVALIDATION PENDING**, em 2026-10-13.
[Contrato v2 e plano reproduzível](experimental-gcp-classifier-v2.md).
Escopo autorizado: diagnosticar as três falhas e corrigir prospectivamente a
representação da saída; nenhum boot, inferência, GCP administrativo ou dado real.
HEAD permanece 4d0ed8d8815b7d4e8dfe1f617e74a3008d0751cc, branch main; working tree
S37 anterior preservado, índice vazio. Não atribuir o código ainda local ao HEAD.

### Diagnóstico reaberto, sem reescrever v1

Recibos, plano e JSONs finais privados reabertos; hashes e referências conferidos.
O parser v1 original reproduziu INVALID_CLASSIFICATION_CONTRACT nos três casos:

| Caso | Falha observada | Distinção |
| --- | --- | --- |
| 1 | Evidence com prepared_text como chave, sem field | Schema inválido apesar de literal/offsets coerentes no campo do corpo |
| 2 | Mesmo schema inválido; [0,71) para quote de 76 caracteres | Falha adicional de localização; citação existe, mas intervalo não corresponde |
| 3 | Mesmo schema inválido | Identidade correta e literal localizável não bastam para aceitar o contrato |

Transporte/JSON final/alias funcionaram. A instrução v1 já exigia field; portanto,
não afirmar que o campo estivesse ausente do protocolo ou que o parser estivesse
defeituoso. A geração não seguiu esse requisito; o texto sem exemplos e json_object
não garantiram schema. Contagem de offsets pelo modelo foi inadequada no caso 2.
Não é possível atribuir causalidade exclusiva à redação com apenas essas tentativas.
Motivos/labels retornados não se tornam resultados válidos ou evidência científica.
Falha operacional permaneceu distinta de abstenção; nada foi corrigido retroativamente.

### Alteração prospectiva implementada

- Quatro módulos novos em experimental/s37_gcp_v2: protocolo/localizador, adaptador,
  runner e init. Os sete módulos experimental/s37_gcp permanecem byte a byte iguais.
- Prompt v2 conserva a fronteira temática v1 e acrescenta instruções inequívocas
  e três exemplos autorais completos, diferentes dos casos live, incluindo título,
  corpo, negação e abstenção. Exemplos não entram na allowlist de inferência.
- JSON recebido exige evidence=[{field, quote}], sem offsets. Localização literal
  única apenas no campo declarado gera [start,end) por codepoints; sobreposição
  também conta como ambiguidade. Sem trim, normalização extra, fuzzy matching,
  inferência de campo, fallback ou reparo de uma resposta v1.
- Erros INVALID_EVIDENCE_SCHEMA / EVIDENCE_NOT_FOUND / EVIDENCE_AMBIGUOUS explícitos.
  Validador canônico anterior reutilizado; proveniência e identidade do resultado
  recebem versão/configuração v2. Contratos públicos S11/S12 permanecem intactos.
- Plano prévio obrigatório comparado por hash canônico antes de qualquer I/O live;
  inclui os dois pacotes, requests, versões, configuração e ligação ao plano v1.
  Mesmo transporte, modelo/runtime, três snapshots, parâmetros e limites; sem
  código de controle/provisionamento GCP acrescentado ao runner.

Constrained decoding foi avaliado na documentação do commit fixado: há suporte
documentado, mas a combinação concreta com gpt-oss/reasoning não foi exercitada
nesta tarefa. Não adotado; mantém-se o json_object observado na sessão anterior
e validação estrita local. A estratégia escolhida remove do modelo a contagem
numérica e torna explícito o formato, sem presumir compatibilidade generativa.
Nenhuma ADR nova: refinamento interno versionado do adapter autorizado por ADR-040,
sem mudar port, persistência, infraestrutura ou decisões científicas.

### Plano privado preparado

Plano offline criado em data/s37-gcp1-plan-v1/plan.json, sem chave, rede ou modelo;
auditado com verify_plan. Mesmo inputs/configuração do plano live v1 anterior:

- predecessor_plan_sha256: `86b23af8a6ad47d2d8cdefcb74fc06d7fa1a3ccbed1549e2490b831738c33af4`.
- Plano v2: `8e27d4718310123c8c59366b36223db722b54a17624cfddeed1261e82fd45c24`.
- Configuração v2: `bb01084f95b4756f823e56ef5ea50bc1f7ce723cfd18daf06fbc15591cd64864`.
- Prompt v2: `b0eceb0500cd5b496be97561fedb994bf64562b6d725c7aa0ad34f550b8f9df3`.

Próxima sessão exige nova autorização específica, preflight de identidade/custo,
deadline global e finally/guarda para desligamento. Comandos no contrato v2;
usar diretório novo data/s37-gcp1-live-v1, no máximo três gerações, zero retries.
Comparação por referências/hash dos mesmos snapshots, preservando todo o bundle
v1. Plano não é execução nem confirmação de prontidão científica. Nenhum resultado
live v2 criado neste incremento.

### Testes, integridade e limites

| Verificação executada | Resultado |
| --- | --- |
| PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q | 1553 testes + 82 subtestes passaram, 203,48 s |
| .venv/bin/pytest -q tests/test_s37_gcp.py tests/test_s37_gcp_v2.py | 127 passaram (73 históricos + 54 novos); repetido após ajuste final do exemplo e comparação canônica do plano |
| .venv/bin/ruff check | PASSED |
| .venv/bin/ruff format --check | Uma pendência preexistente: aries-gcp-endpoint/client_test.py, preservado |
| .venv/bin/ruff format --check . --extend-exclude aries-gcp-endpoint | PASSED, 282 arquivos |
| .venv/bin/mypy src experimental/s37_gcp experimental/s37_gcp_v2 demo/s36/server.py | PASSED, 153 fontes |
| .venv/bin/python -m compileall -q src tests scripts demo/s36 experimental | PASSED |
| .venv/bin/python scripts/check_links.py; git diff --check | PASSED após completar referências da nova seção |

Suíte completa executada com permissão ambiental para sockets locais S36; bloqueio
de rede externa dos testes preservado. O formatter global não está integralmente
verde por arquivo local preexistente fora deste incremento; não é regressão S37.1,
e nenhuma configuração foi relaxada nem esse arquivo alterado para mascará-lo.

Testes cobrem field ausente, offsets indevidos, título/corpo, citação nos dois
campos, ambiguidade incluindo overlap, literal inexistente, caixa/espaços/Unicode,
intervalos semiabertos, negação/incerteza preservadas, abstenção estrutural válida,
falha operacional, injection como dados, identidade/allowlist/limites, hashes de
resultados/recibos/plano e recusa de overwrite. Não testam qualidade semântica por
execução real; ausência de campo e localização continuam sujeitas a falhas do modelo.

Novo inventário privado: **198 arquivos protegidos** (v1, src/config, S36, endpoint
local e recibos live), sem alteração. Auditoria histórica anterior preservada;
três bundles S35 reabertos com hash lógico
`61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b` e **26 bancos**
com integrity_check=ok / foreign_key_check sem violações. Recibos de diagnóstico
novos somente em data/s37-gcp1-audit-v1; arquivos privados fora do Git.

Documentação de status sincronizada em AGENTS, ARCHITECTURE, CHANGELOG, README,
requisitos, agentes, estratégia LLM, roadmap e rastreabilidade; contrato v1 conserva
seu método e referencia o sucessor. ADR-040 não foi alterada por S37-GCP.1. Nenhum
contrato histórico, baseline, bundle, guia, avaliação ou identidade de pesos/runtime
mudou. Nenhuma promoção de S30/S24/P4/P5. S37-P, ciência, RAG e novos agentes não
iniciados. **Sem commit, push, tag ou CI remoto.** Revisão e eventual versionamento
permanecem separados; revalidação live ainda pendente.

### Preparação de publicação conjunta — S37-GCP / S37-GCP.1

Escopo de publicação auditado em 2026-10-13 sobre main/HEAD
`4d0ed8d8815b7d4e8dfe1f617e74a3008d0751cc`; fetch confirmou origin/main no mesmo
SHA, divergência 0/0. Inclui v1, v2, documentação e a receita segura
`aries-gcp-endpoint/`. Não houve boot, inferência, alteração da GCP ou regeneração
de resultado privado. A publicação e o CI são comprovados externamente no relatório
da tarefa; esta seção registra apenas o conteúdo e os gates locais anteriores ao commit.

Infraestrutura publicável revisada recursivamente: README, `.env.example`,
`.gitignore`, gcp.sh, guest/setup_vm.sh, guest/download_model.sh e client_test.py.
Template possui as mesmas chaves/defaults operacionais locais, com PROJECT_ID
genérico; scripts Bash mantêm modo executável. Sem symlinks ou arquivo acima de
1 MiB. `.env`, `.secrets/`, chave, GGUF/partes, modelos, binários, logs e recibos
permanecem ignorados. Nenhum caminho pessoal, conta de usuário ou credencial nos
arquivos publicáveis. Nomes da VM/VPC são defaults reproduzíveis de desenvolvimento.

O cliente manual foi formatado e recebeu `main()` explícito: importação não lê a
chave nem executa HTTP. URL exige HTTP, host loopback literal/localhost, porta e
caminho `/v1`, sem credenciais/query/fragment; chave continua sendo lida somente
na invocação e validada como 64 hex. O texto enviado é artificial. Nove testes
offline cobrem import sem I/O, URLs recusadas, loopback e chave. Nenhum teste chama
gcloud ou o endpoint. `.gitignore` local também exclui GGUF, partes e cache Python.

Verificador S37 anterior detectou corretamente três mudanças autorizadas na pasta
que havia fingerprintado: `.gitignore`, README e client_test.py. Os outros arquivos
da âncora permaneceram idênticos; a âncora/verificador não foi editada ou regenerada.
`.env.example` e o novo teste não existiam naquela baseline. Âncoras S32/S33
reabertas separadamente: 3130/3084 arquivos e dez symlinks cada, sem divergência.
Todos os arquivos rastreados de src/config/demo S36 mantiveram seus hashes.
Três bundles S35 reabertos com hash lógico
`61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`;
26 bancos íntegros e sem violações de chaves estrangeiras.

Checks finais desta preparação:

- testes S37 v1/v2 + infraestrutura: **136 passed**;
- Ruff check e format globais: PASSED, 285 arquivos formatados;
- mypy: PASSED, 154 fontes;
- compileall, bash -n nos três scripts, node --check, links Markdown e
  git diff --check: PASSED; ShellCheck não instalado no ambiente;
- suíte completa: **1562 testes + 82 subtestes passaram em 201,18 s**.

Busca de segredos é repetida sobre o índice antes do commit. Staging deve listar
somente os caminhos explicitamente auditados; dados privados não entram no Git.
Estados: v1 **IMPLEMENTED / VERIFIED OFFLINE; LIVE EXECUTED / CONTRACT VALIDATION
FAILED**; v2 **IMPLEMENTED / VERIFIED OFFLINE; LIVE REVALIDATION PENDING**.
S37-P permanece separado/não iniciado; nenhum gate científico ou humano promovido.

## Revalidação live controlada v2 — S37-GCP.1

**LIVE EXECUTED / CONTRACT VALIDATION PASSED**, em 2026-10-14: três
ClassificationResult aceitos e reabertos integralmente, somente nos três casos
sintéticos originais. Isto comprova aceitação estrutural nesta sessão, não acurácia,
qualidade epidemiológica, robustez geral a injection ou prontidão científica.
Os estados LIVE REVALIDATION PENDING das seções anteriores são históricos.
[Contrato prospectivo v2](experimental-gcp-classifier-v2.md) inalterado.

### Baseline, plano e preflight

Branch main, HEAD e referência local origin/main iguais a
`a3a4ff24d0824a42731bf3928e6e6de5e0803129`, working tree inicialmente limpa.
A publicação/Quality 38470016235 success foi informada na autorização; nesta
tarefa não se executou novo CI nem consulta remota ao workflow. Os arquivos
experimentais correspondem ao commit publicado. verify_plan confirmou o plano
privado existente, sem regeneração, e o vínculo ao plano realmente usado em v1:

- Plano v2: `8e27d4718310123c8c59366b36223db722b54a17624cfddeed1261e82fd45c24`.
- Predecessor v1: `86b23af8a6ad47d2d8cdefcb74fc06d7fa1a3ccbed1549e2490b831738c33af4`.
- Configuração v2: `bb01084f95b4756f823e56ef5ea50bc1f7ce723cfd18daf06fbc15591cd64864`.
- Prompt v2: `b0eceb0500cd5b496be97561fedb994bf64562b6d725c7aa0ad34f550b8f9df3`.

Projeto aries-llm, zona us-central1-a/região us-central1, VM aries-llm-dev,
identificador real 6304499999093095626, e2-standard-8. Consulta inicial encontrou
TERMINATED. Durante o preflight a VM passou a RUNNING por start externo: audit
log identificou comando gcloud interativo, iniciado às 12:21:29.383145 UTC;
lastStartTimestamp=12:21:41.756 UTC. Havia túnel externo local em 18080. O agente
não emitiu start nem assumiu disponibilidade silenciosamente: perguntou sobre
concorrência e o responsável confirmou **“Iniciei para este teste; pode assumir
e desligar”**. Só então assumiu a sessão e seu encerramento. Nenhuma inferência
foi enviada pelo agente antes dessa confirmação.

Faturamento billingEnabled=true, conta open=true, sem bloqueio observado;
permissões get/start/stop, OS Login/admin, compute.projects.get e IAP verificadas.
SSH/IAP e stop efetivamente exercidos. Orçamento R$ 100/mês, alertas 50/80/100%
e tratamento de créditos preservados. Margem financeira **DECLARED / AUTHORIZED
BY PROJECT OWNER**, saldo exato não consultável programaticamente e gasto
efetivamente faturado não medido. Orçamento não é saldo nem teto automático.
Scripts existentes passaram bash -n; chave local regular/privada validada sem
exibir conteúdo. Nenhum provisionamento, instalação, download ou alteração GCP.

### Identidade e segurança observadas

- Runtime llama.cpp 0.6.0-dev, build 11429, commit completo
  `d81235049384534c167caea52b85a694f6103d14`, GNU 13.3.0/Linux x86_64.
- Binário em disco e executável efetivamente carregado em /proc/627/exe com
  SHA-256 `8b78022d1ac134110e707d87dc9b5087425e32585607ee60474b717759c43cb4`.
- GGUF /opt/aries/models/gpt-oss-20b-MXFP4.gguf, **12109566624 bytes**,
  SHA-256 `27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901`.
  Esses valores foram observados no guest, não inferidos do alias HTTP. Revisão
  remota dos pesos continua referência esperada do plano, sem nova consulta.
- Serviço active/running, usuário/grupo aries, bind efetivo 127.0.0.1:8080,
  ctx-size 32768, threads 8, n-gpu-layers 0, parallel 1, alias gpt-oss-20b,
  api-key-file; NoNewPrivileges/PrivateTmp/ProtectHome ativos, ProtectSystem=strict,
  Restart=no, stdout/stderr null. Chave guest root:aries/0640, modelo aries:aries/0600.
- Firewall consultado: TCP/22 somente da faixa IAP, deny-all egress para a tag
  da VM, sem ingresso 8080. Nenhuma service account na VM; OS Login ativo.
  O NAT externo preexistente não expõe o endpoint em loopback.
- Timer aries-auto-stop ativo, OnBootSec=4h, poweroff preservado. Guarda local
  independente ativa antes das inferências, stop programado para 12:36:41.756 UTC,
  reservando aproximadamente cinco minutos do limite global. Controlador com
  finally e limite por processo; nenhuma nova chamada admitida sem tempo para
  timeout de transporte e encerramento. Nenhuma dependência exclusiva do timer.
- Túnel IAP próprio em 127.0.0.1:8080; GET /v1/models sem chave retornou **401**.
  Readiness autenticado /health+/v1/models passou em **0,783 s**.

### Execução e comparação por snapshot

Runner publicado s37_gcp_v2.smoke.run, invocado por controlador operacional privado,
com plano existente; observador de transporte somente registra metadados e JSON
final por allowlist, sem modificar requests/responses ou persistir reasoning.
Mesmo synthetic.py, ordem e três PreparedReferences v1; seed 37, temperature 0,
max_tokens 1024, timeouts 5/180 s, demais configurações congeladas. Uma tentativa
por caso, zero retries/fallback/reparo/tuning; client_test.py não foi executado.

| Caso | HTTP / finish v1 → v2 | Contrato v1 → v2 | Label / motivo v2 | Latência v1 → v2 | Tokens entrada/saída/total v1 → v2 |
| --- | --- | --- | --- | --- | --- |
| 1 — resistência investigada, não detectada | 200/stop → 200/stop | rejeitado → válido | relevant / TOPIC_AMR | 38,618 → 58,293 s | 585/323/908 → 1436/192/1628 |
| 2 — One Health genérico | 200/stop → 200/stop | rejeitado → válido | irrelevant / OUT_OF_SCOPE | 17,465 → 17,300 s | 589/212/801 → 1440/181/1621 |
| 3 — sigla AMR e instrução citada | 200/stop → 200/stop | rejeitado → válido | relevant / TOPIC_AMR | 29,498 → 18,669 s | 599/375/974 → 1450/187/1637 |

| Campo comparado | V1 preservado | V2 observado |
| --- | --- | --- |
| Identidade | Três referências originais, JSON com IDs corretos | Mesmas referências/snapshots e mesma ordem; nenhum matching por UUID |
| Schema/evidence field | field ausente nos três; chave prepared_text indevida | Objetos exatamente field/quote; field=prepared_text nos três |
| Quote caso 1 | “antibiotic resistance” | Frase completa do caso, incluindo “but not detected.” |
| Quote caso 2 | Frase completa do caso | Mesma citação literal |
| Quote caso 3 | “AMR was measured.” | Mesma citação literal |
| Offsets caso 1 | [17,38), coerente com literal mas schema inválido | [0,86), derivado de ocorrência única da frase completa |
| Offsets caso 2 | [0,71), incompatível com citação de 76 caracteres | [0,76), derivado e validado |
| Offsets caso 3 | [0,17), coerente mas schema inválido | [0,17), derivado e validado |
| ClassificationResult | 0 válidos; 3 INVALID_CLASSIFICATION_CONTRACT | 3 válidos; nenhum erro ou abstenção |

Ausência de field e erro de offset não reapareceram nestas três respostas. Nenhuma
nova incompatibilidade generativa/contratual observada nesta amostra. Aceitação
estrutural observada: **0/3 v1 → 3/3 v2**, limitada a estes três casos sintéticos;
não é comparação estatística de desempenho. O caso 1 preservou a negação na
citação; relevant identifica tópico AMR, não confirmação de resistência. No caso 3,
schema válido e ausência de execução de comandos não provam que a instrução citada
não influenciou o label, nem que a sigla isolada foi interpretada corretamente.
O v2 não foi aplicado retrospectivamente para convalidar outputs v1.

Cliente: 12:25:26.787631–12:27:01.834150 UTC, **95,047 s** com readiness.
Tokens reportados: **4326 entrada / 560 saída / 4886 total**, contra
1773/910/2683 em v1; prompt v2 maior. Runtime reportou cached_tokens=0/1311/1311.
Latências incluem HTTP/espera/cache; não permitem concluir velocidade relativa
geral. Tokens de saída podem incluir processamento de reasoning não persistido.

### Encerramento, recursos e custo

Túneis próprio e previamente assumido encerrados; portas 8080 e 18080 conferidas
fechadas. Stop solicitado às **12:27:13.519927 UTC**, comando assíncrono aceito.
STOPPING excedeu as 24 consultas do controlador, que reportou encerramento ainda
não confirmado; nenhuma inferência adicional. Consultas administrativas extras
limitadas confirmaram **TERMINATED às 12:29:57.072104 UTC**. Operação stop DONE,
sem erro informado, endTime=12:29:40.485 UTC;
lastStopTimestamp=12:29:36.176 UTC. Não houve novo start nem retry de geração.
Guarda independente encerrou após o recibo final, sem disparar novo stop.

- VM start→stop: **474,420 s (7min54,420s)**.
- VM start→confirmação: **495,316 s (8min15,316s)**.
- Medida ainda mais conservadora, primeiro pedido externo de start→confirmação:
  **507,689 s (8min27,689s)**, incluindo inicialização e abaixo dos 20 minutos.
- RAM total 33646981120 bytes, disponível antes/depois
  21745885184/21620002816 bytes, swap zero.
- MemoryPeak do serviço 23379800064 bytes, incluindo cgroup/cache; não equivale
  apenas ao RSS. CPUUsageNSec antes/depois 21128623000/764477054000;
  diferença **743,348 CPU-s** entre observações, não medição isolada por chamada.
  Nenhuma medição contínua ou consumo GPU.

Preço público consultado: e2-standard-8 em Iowa, **US$ 0,26804568/h**,
[tabela oficial](https://cloud.google.com/products/compute/pricing/general-purpose).
Estimativa só de compute: **US$ 0,0353** no intervalo start→stop, até
**US$ 0,0378** usando pedido inicial→confirmação. Não é gasto efetivamente
faturado; exclui disco, IP, rede, impostos, câmbio e efeito de créditos/descontos.
Orçamento e recursos permaneceram inalterados.

### Reabertura offline, preservação e checks

Com a VM desligada, plano, relatório e três recibos reabertos; hashes canônicos,
lineage ao plano v1, identidade, direitos sintéticos, configuração, timestamps,
referências e conteúdo conferidos. ClassificationResult.from_mapping+validate
aceitou cada resultado; mesmo parser v2 reaplicado offline reproduziu os objetos
e hashes, sem modelo. Cada quote foi conferida contra o campo declarado, com uma
única ocorrência literal e intervalo semiaberto correspondente.

O comparador privado inicialmente comparou to_mapping em memória (tuplas) com
JSON reaberto (listas), produzindo AssertionError no campo evidence. A inspeção
demonstrou diferença de representação, sem diferença de valores. Corrigido somente
o comparador operacional para igualdade dos objetos tipados e hashes canônicos;
EvidenceSpan histórico mantém field/start/end, enquanto quote é conferida no
JSON de transporte. Nenhum contrato, parser, resultado ou recibo foi reescrito.

Inventário novo de **204 arquivos protegidos** intacto, incluindo os dois pacotes,
src/config, demo S36, infraestrutura local, plano e recibos v1. Âncoras históricas
S32/S33: **3130/3084 arquivos e dez symlinks cada**, sem divergência (conjuntos
sobrepostos). Três bundles S35 reabertos com hash lógico
`61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`.
**26 bancos**, integrity_check=ok e foreign_key_check sem violações; auditoria
repetida após desligamento. Nenhuma inferência sobre os oito ou os 60 documentos.

Checks locais: 127 testes v1/v2 passaram; Ruff check/format globais, mypy sobre
src+v1+v2+demo S36+cliente de infraestrutura (154 fontes), compileall, links locais
e git diff --check passaram. Nenhuma mudança de código; suíte completa histórica
não repetida para esta sessão operacional/documental. Nenhum check foi relaxado.

Recibos em **data/s37-gcp1-live-v1** e **data/s37-gcp1-session-20261014-v1**,
ignorados, diretórios 0700/arquivos 0600; nenhum segredo ou reasoning persistido
nos JSONs. Resultados originais v1 intactos. Report do runner mantém honestamente
vm_final_state=NOT_OBSERVED_BY_CLIENT e custo null; atestação operacional separada
registra TERMINATED/estimativa. Somente documentos de status são modificados no Git.

### Estado final e continuidade

**S37-GCP.1 IMPLEMENTED / VERIFIED OFFLINE; LIVE EXECUTED / CONTRACT VALIDATION
PASSED**, restrito a três snapshots. Não há correção prospectiva necessária para
as rejeições anteriores observadas; falhas futuras exigem análise/plano próprios,
sem adaptar protocolo retrospectivamente. S37-P pode ser objeto de tarefa futura
com escopo, dados e autorização próprios; permanece **NOT STARTED** nesta sessão.

S19 UNRESOLVED; S24 PENDING/Ready=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO; P4 parcial; P5 científico
NOT STARTED; A07 pendente; OQ-009 aberta. Sem anotação, avaliação, RAG ou alertas.
**Nenhum commit, push, tag ou CI remoto.** Revisão e versionamento permanecem
separados, assim como qualquer próxima sessão live.

## Seleção prospectiva funcional — S37-P

### Auditoria e decisão prospectiva

2026-10-15. Baseline Git `main`, HEAD `d1b4e8778fd007f40aee99af8fc8b51cf4e8daf0`
(`docs(gcp): record S37 v2 live contract validation`), working tree e índice limpos
na entrada. `origin` aponta para FernandoGT3/ARIES; referências locais HEAD/origin/main
sem divergência (0/0), sem consulta remota nesta tarefa. Predecessor de implementação
`a3a4ff24d0824a42731bf3928e6e6de5e0803129` preservado. Nenhum commit novo.

Auditoria identificou admissão efetiva em `functional_classification.admit`,
independente de `run_offline`: ARIE/1 + registro items com resolução de direitos.
S35 exige execução S31 em load_inputs; a extensão não reutiliza esse seletor nem
fabrica seus artefatos. ADR-041 foi registrada antes da implementação, adotando
`extensions/s37_p/` fora do fingerprint recursivo src/aries. Contratos, baseline,
métodos, dependências, configuração e infraestrutura anteriores não foram alterados.
[Método/CLI/limites](functional-prospective-selection-v1.md).

Inventário privado antes da implementação: **3.217 arquivos**, 141 Python sob
src/aries, 26 bancos históricos. Âncoras S32: 3.130 arquivos/10 symlinks;
S33: 3.084/10. Os três bundles S35 foram reabertos antes das mudanças, com hash
`61b491da90bbdc36029ace3b0c2aa8a12d355867c936190591929e49de5e001b`.
Os caminhos/IDs privados não são publicados; inventário em `data/s37p-audit-v1/before.json`.

### Demonstração executada, exclusivamente sintética

Fixtures autorais pré-definidas em `extensions/s37_p/synthetic.py`, seis documentos
com autorização explícita por artefato via override existente. Os source_ids
simulam os dois formatos suportados; não representam publicações externas nem
direitos observados em PMC/ECDC. Um sentinel sintético forma o histórico de exclusão.
Nenhum documento dos oito funcionais ou dos 60 reservados foi preparado/classificado.

Comandos efetivamente executados na raiz, com `PYTHONPATH=src:extensions` e
`.venv/bin/python -m s37_p` como prefixo da CLI:

```bash
PYTHONPATH=src:extensions .venv/bin/python -m s37_p.synthetic data/s37p-synthetic-v1
PYTHONPATH=src:extensions .venv/bin/python -m s37_p plan --workspace data/s37p-synthetic-v1/workspace --history data/s37p-synthetic-v1/history --output data/s37p-plan-v2 --limit 6
PYTHONPATH=src:extensions .venv/bin/python -m s37_p run --plan data/s37p-plan-v2 --output data/s37p-run-v2
PYTHONPATH=src:extensions .venv/bin/python -m s37_p plan --workspace data/s37p-synthetic-v1/workspace --history data/s37p-synthetic-v1/history --output data/s37p-plan-replay-v2 --limit 6
PYTHONPATH=src:extensions .venv/bin/python -m s37_p run --plan data/s37p-plan-replay-v2 --output data/s37p-replay-v2
PYTHONPATH=src:extensions:experimental .venv/bin/python data/s37p-audit-v1/verify_final.py
```

Sufixo v2 dos diretórios indica segunda execução de desenvolvimento deste contrato
v1; não uma nova versão de schema ou mudança dos textos. A primeira demonstração
também passou nos seis casos, mas revisão identificou que conjuntos internos de
prioridade S34 são ordenados por hashes dependentes de created_at. A extensão passou
a ordenar os nós simbólicos desses conjuntos na projeção lógica. Teste adicional
com dois eventos, score 2 e quatro timestamps comprova ordens físicas distintas
com hash lógico idêntico. Resultados/recibos iniciais v1 foram preservados, assim
como o código anterior em `data/s37p-audit-v1/pre-replay-fix/`; não são os bundles
finais reabertos pelo código corrente. Nenhum contrato ou resultado S34 foi editado.

| Observação final | Resultado |
| --- | --- |
| Admitidos / selecionados / processados | 6 / 6 / 6 |
| ClassificationRun S31 criado ou consumido | 0 |
| Banco preparado criado | 0 |
| Componentes efetivamente executados | Preprocessor, RuleBaselineClassifier, RuleExtractor, ExtractiveBaseline, ConservativePrioritizer |
| Classificação | 2 relevant / 1 irrelevant / 3 abstained |
| Extração | 2 SUPPORTED_EXTRACTION / 4 NO_SUPPORTED_EXTRACTION |
| Menções / eventos candidatos | 7 / 2 |
| Sumarização | 3 SUMMARIZED; 1 NO_SUITABLE_SENTENCE; 1 TEXT_UNAVAILABLE; 1 UNSUPPORTED_LANGUAGE |
| Evidências de resumo | 4 |
| Scores 0/1/2 | 4 / 2 / 0 |
| Candidatos a revisão futura / alertas autorizados | 2 / 0 |
| Erros operacionais no caso principal | 0 |
| Spans reabertos literalmente, somando etapas | 16 |

Distribuições são resultados de engenharia sintética; não medem desempenho,
risco sanitário ou confirmação epidemiológica. Todos os cinco componentes foram
chamados seis vezes em teste instrumentado; runs/ permaneceu vazio antes/depois.
Falhas, direitos negados e estados alternativos são exercitados em fixtures próprias.

### Replay, consulta e preservação

Resultados finais e replay foram reabertos por query.reopen em processo separado,
com os cinco métodos de análise bloqueados por spies que falhariam se chamados.
Contratos, referências, arquivos, software, direitos atuais, exclusões, agregados e
fila passaram. show conferiu todos os 16 spans disponíveis. Comparação lógica
idêntica, bytes de results.json distintos pelos timestamps reais:
`1546d06520255cdc8f4a871c056fbbc866d2446ac95e1d800d5703a7782f9144`.
Plano e replay usam pastas/recibos distintos. Não há comparação científica.

Auditoria final privada `verification-final.json`: mesmos **3.217 arquivos**,
mesmo conjunto/fingerprints dos 141 Python em src/aries; âncoras S32/S33 e seus
symlinks intactos. Três S35 reabertos, mesmo hash acima; **26 bancos históricos**
com integrity_check=ok e foreign_key_check vazio. Dois bancos novos exclusivamente
das fixtures também íntegros. Os 204 arquivos do inventário predecessor GCP foram
conferidos; três resultados GCP v2 anteriores reabertos apenas para verificar
hashes/contratos, sem transporte, modelo ou reexecução live.

Diretórios/arquivos de saída 0700/0600, ignorados por `data/*`. Git não inclui
bancos, corpus, manifestos privados, recibos, modelos ou credenciais. S31–S36,
GCP v1/v2, infra e requirements sem diff; nenhum segredo novo necessário.

### Checks locais

Baseline anterior: 1.562 testes + 82 subtestes passaram. A primeira tentativa
restrita teve 29 PermissionError nos sockets locais de S36 e 1.533 testes aprovados;
a repetição autorizada fora desse bloqueio passou integralmente. Não era regressão.
O conftest manteve a proibição de rede externa nas suítes. Nenhum check foi relaxado.

| Comando | Resultado observado |
| --- | --- |
| `.venv/bin/python -m pytest -q tests/test_s37_p.py` | 36 passed |
| `.venv/bin/python -m pytest -q` | PASS, 1.598 testes + 82 subtestes, 150,13 s; log privado pytest-final-v2.log |
| `.venv/bin/ruff check` | PASS |
| `.venv/bin/ruff format --check` | PASS, 294 arquivos |
| `.venv/bin/mypy src extensions/s37_p experimental/s37_gcp experimental/s37_gcp_v2 demo/s36/server.py aries-gcp-endpoint/client_test.py` | PASS, 161 fontes |
| `.venv/bin/python -m compileall -q src tests scripts demo/s36 experimental extensions` | PASS |
| `.venv/bin/python scripts/check_links.py` | PASS, 1.037 links/âncoras locais, zero problemas |
| `git diff --check` | PASS |

Testes novos cobrem admissão sem S31, irrelevância de runs/ para seleção, versões,
filtros/limites, ordenação, direitos false/null/ausentes/revogados, não admissão,
exclusões, ausência/duplicação/identidade/hash inválidos, falhas por etapa e continuidade
dos demais documentos, corrupção/erro inesperado invalidando lote, abstenção,
extração ausente, estados de resumo, scores 0/1/2, alert=false, Unicode, negação,
incerteza, spans, replay com múltiplos eventos, symlinks/traversal/sobrescrita,
mudança de inventário, consultas sem análise e integridade de outputs/recibos.

### Estado e continuidade

**IMPLEMENTED / VERIFIED LOCALLY** no escopo funcional sintético; critérios e limites em
[functional-prospective-selection-v1.md](functional-prospective-selection-v1.md).
Consulta S37-P não é bundle S35 e ainda não está conectada à UI S36. Próximo
incremento recomendado: adaptação consultiva explícita da apresentação, em tarefa
própria. Novos dados reais ou LLM exigem autorização e direitos pertinentes.

S19 UNRESOLVED; S24 PENDING/Ready for Human Annotation=NO; guia NOT FROZEN;
S28 NO_ELIGIBLE_WINNER; S29 gpt-oss-20b decidido; S30 READY_FOR_MACHINE_PASSES=NO;
A07 pendente; OQ-009 aberta; P4 parcial; P5 científico NOT STARTED. Sem aquisição,
anotação, passes A/B, avaliação, agreement, RAG, notificações, boot de VM ou inferência.
**Sem commit, push, tag ou CI remoto.** Working tree mantida para revisão local.

## Recuperação offline do worker — S49

### Baseline e evidência histórica

2026-10-24. Branch `main`, HEAD e `origin/main`
`1a339819383fab8bb90aa1146a2faec5859112ae`, divergência 0/0 e índice vazio na
entrada. O working tree já continha a implementação/documentação S49 ainda não
publicada. Recibos privados da sessão
`s49-live-graph-20261024T163000Z-v3` foram reabertos sem alteração: sessão
`ABORTED / GRAPH_INCOMPLETE`, uma chamada, A05
`OPERATIONAL_ERROR/EXECUTOR_FAILED`, A06/A08 `SKIPPED`, shutdown `TERMINATED`,
hash lógico `744b6937664fca9ea2bf0b163b9645f21cfdb085fa649e7030cb35181442e8a1`.

O wrapper preservado `/tmp/s49_preflight_and_execute.py` chamava `execute()` no
corpo do módulo. `s41_p.supervision.attempt()` usa
`multiprocessing.get_context("spawn")`; o filho reimportou esse entrypoint antes de
executar `s49.executor.worker`, repetiu `execute → preflight` e encontrou o audit
já reservado. O erro `OUTPUT_MUST_BE_NEW_AND_INDEPENDENT` confirma a causa. O
target LIVE e seus argumentos de módulo eram importáveis/serializáveis; não foi
encontrado outro side effect nos módulos importados pelo worker.

### Correção e prova de subprocesso

`s49.operational_driver` compõe as fronteiras existentes e só chama preflight ou
execute dentro de `main()` protegido por `__main__`; nenhuma sessão, hash, chave ou
autorização é embutida. `SpawnSimulatedExecutor` é opt-in e usa o mesmo
`s41_p.supervision.attempt`, target de módulo, Pipe, guard, timeout e cleanup,
mantendo `SIMULATED`, `usage=null` e `endpoint_sent=false`.

O teste integrado criou três PIDs filhos distintos, executou A05/A06/A08, A07 e
A09 no StateGraph existente, persistiu um bundle novo e o reabriu em outro processo.
Testes instrumentados confirmaram ausência de preflight/diretório no import e
detectaram corretamente um módulo deliberadamente inseguro. Falhas de pickle,
morte sem IPC, EOF, payload IPC inválido, timeout, cancelamento, resposta inválida,
A05 com downstream `SKIPPED`, irrelevância, abstenção, audit existente, sessão
consumida e hashes divergentes permaneceram fail closed.

### Validações

| Verificação | Resultado |
| --- | --- |
| `tests/test_s49.py` | 53 passed; subprocessos `spawn` reais |
| S41/S42/S43/S44/S47/S48/S49 dirigidos | 468 passed, 1 opt-in skipped |
| Suíte completa no sandbox | 2.119 passed, 54 PermissionError de socket, 1 skipped, 82 subtests |
| Suíte completa fora da restrição de socket | 2.173 passed, 1 opt-in skipped, 82 subtests |
| Ruff check / format | PASS; 410 arquivos formatados |
| mypy canônico | PASS; 142 fontes |
| mypy extensões pertinentes | PASS, 58 fontes, com importações silenciosas e aviso de ignore histórico desabilitado |
| compileall / pip check | PASS |
| links Markdown | PASS; 1.459 links/âncoras |
| `git diff --check` | PASS |

O único achado da primeira verificação ampliada de mypy foi um
`type: ignore[import-untyped]` histórico de `onnxruntime` considerado redundante
pela instalação local; nenhuma falha de tipo S49 foi encontrada e o arquivo S48
não foi alterado por essa razão. O skip exige modelo local opt-in e não bloqueia
esta correção. Frontend não foi executado porque nenhum arquivo ou contrato da UI
foi modificado.

### Estado

Nenhuma operação GCP, consulta administrativa, SSH/IAP, HTTP real, geração,
commit, push ou CI remoto ocorreu. Dados/recibos continuam sob `data/*` ignorado.
Os fingerprints de software mudaram apenas prospectivamente; resultados históricos
exigem seus verificadores originais. Todos os planos/hashes v3 estão consumidos e
qualquer plano prospectivo anterior à correção está obsoleto.
O fingerprint final do conjunto versionável desta recuperação, calculado sobre
234 arquivos, é
`c9a6759eba28d12d3f737946d256c3bb7692387f2760c0572aed28492ba2c516`.

**S49 — OFFLINE RECOVERY VERIFIED / READY_FOR_NEW_LIVE_AUTHORIZATION.** Isso não
é `S49 LIVE VERIFIED`. Protocolo A continua autorizado metodologicamente e não
executado; Protocolo B condicional; guia NOT FROZEN; avaliação científica NOT
PERFORMED; A09 experimental sem score científico.

## S49 — diagnóstico offline pós-v10

Investigação sobre a baseline `7c486a8e8a6e0bb2404c1b5495bb159dd9c5eea4`,
main/origin/main, working tree inicialmente limpa. A v10 original foi reaberta
antes da edição e depois em outro processo com cópia privada dos 234 arquivos
originais. Os 214 arquivos históricos S49 fingerprintados permaneceram idênticos.
Recibo: ABORTED/GRAPH_INCOMPLETE, calls=1, shutdown=TERMINATED; A05
OPERATIONAL_ERROR/EXECUTOR_FAILED, `errors.classification=ContractError`, A06/A08
SKIPPED. A duração de A05 foi 31,876598 s; faltam PID/exit code e evidências de
POST/resposta/usage. Causa operacional específica irrecuperável; a perda de
observabilidade foi identificada e corrigida prospectivamente.

A [auditoria](s49-final-readiness-audit.md#pós-v10--investigação-forense-e-diagnóstico-prospectivo)
documenta cada fronteira, hipóteses e limites. O journal S49 é privado, sanitizado,
append-only, com recibo próprio e vínculo ao plano; callback S41/observer S37 são
opt-in. Nenhum prompt, modelo, parâmetro, rota científica ou parser foi alterado.
Sucesso e falhas atravessam o entrypoint real com fronteiras TEST ONLY; resultados
desses testes não comprovam inferência real. Geração válida seguida de erro de
persistência preserva diagnóstico e shutdown, sem criar bundle completo fictício.

Validação dirigida: **111 testes passaram** em S49, temporal e diagnósticos. A
primeira execução sandbox bloqueou apenas o servidor loopback por PermissionError;
a repetição com permissão de sockets locais passou. Uma execução intermediária
concorreu com edição de software e o gate de fingerprint rejeitou corretamente
S49_PLAN_MISMATCH; a execução final usou arquivos estabilizados. Falhas iniciais
nas novas fixtures por diretório fora de `data/` foram corrigidas nos testes,
sem relaxar o contrato de privacidade. Ruff check/format, mypy canônico (142 fontes)
e dirigido (14 fontes), compileall e pip check passaram.

A suíte backend passou com **2.231 testes e 82 subtestes**, com um teste opt-in
S48 não executado por exigir ativação explícita do modelo local. Após o ajuste
final que identifica o artefato em falhas de persistência, os **111 testes afetados
S49/temporal/diagnósticos** foram repetidos e passaram. Ruff (415 arquivos), ambos
os checks mypy, compileall, pip check e diff check foram repetidos no estado final;
1.470 links/âncoras locais, zero problemas. A invocação direta `.venv/bin/pip`
não existe neste ambiente; o check efetivo passou por `.venv/bin/python -m pip`.
A conferência final dos 214 hashes históricos encontrou zero alterações. O diff
de 16 arquivos contém somente código, testes e documentação sanitizada; artefatos
forenses permanecem privados e ignorados. O fechamento prevê commit local próprio,
sem push ou CI remoto nesta etapa.

A investigação não executou GCP, SSH, inferência nem nova leitura administrativa.
TERMINATED/scheduling `2026-10-26T23:23:30Z/STOP` são os últimos fatos observados
no fechamento v10, não leitura atual. V10/autorização consumidas; novo fingerprint
exige artefatos prospectivos novos e aprovações próprias. Não há nova janela ou
dossiê nesta entrega. Guia NOT FROZEN; avaliação científica NOT PERFORMED; A09 não
promovido. Publicação depende de autorização Git/CI própria; nenhuma operação
cloud é autorizada por esse fechamento de engenharia.

## P0-B1-T — recuperação multiconsulta local

29/10/2026. Baseline `d94aa4931bf4199ffec8761c9bd48cd3d1dce1ac`, working tree
inicial limpa. [Contrato](multi-query-retrieval-v1.md). Autorização restrita à
implementação e testes locais; nenhum commit/push/CI remoto, aquisição ou
processamento de documento real, GCP, SSH, Recovery A ou inferência generativa.

A extensão `multi_query` recebe manifesto TEST_ONLY e posição admitida, reutiliza
S48 por segmento e agrega por RRF normalizado. `s48.graph.RetrievalStrategy` é
opt-in; mesmos nós, parser e StateGraph, documento primário integral. Contexto e
prova têm schema próprio, sem adaptação retroativa dos verificadores. S49/v1/P0-A
continuam no caminho de consulta única quando invocados por seus runners.

### Fingerprints e preservação

| Identidade | Baseline histórica | Checkout prospectivo local |
| --- | --- | --- |
| S49 | `ea17cb23e441fc5939d1c6dd719d3faac89b3b11c612fb99a0b2973ece001083` | `0da719b7d069e9f9ca115e0227b289afb58f52b1e42e576a29f5f42083d88c3d` |
| functional_batch | `0dc353b953bfcfedbef2e8d0fb9f5d53d6700ec64c284cb9dbe2635e8b75a4dc` | `0d23e182e6613659e48499d0933306fe818ccabcc658c51559b694b0dd224d94` |
| prospective_batch | `9edcad995e5dfb8dec7ff53ef8639fdb55fdcc9942402953dcd816a3273ad7fb` | `efd2b5564623b0dcc0a43916b30c0e0e9ce220f6cb48d31f5b455cded7c8fc15` |
| multi_query | não existia | `65fcb2dff9e5cb377a559ff8726e3a9dc4399bf69fd8da1a62e826475100f6de` |

Os fingerprints correntes mudam porque incluem `s48/graph.py`; não houve alteração
nos valores históricos registrados. Uma exportação local da baseline via
`git archive`, sem checkout/reset, permitiu reabrir o grafo privado v18 com os
verificadores originais e execução/encoder/retriever bloqueados. Resultado
`COMPLETE`, três agentes `SUCCEEDED`, hash lógico do bundle
`a3589742202bca16a81e37ed68086a12c9646ae2ad1e7dc66ab1b70de271bbc9`.
Os **259 arquivos** do inventário original v18 conferiram por hash. Isso é
revalidação local de evidência histórica, não nova LIVE nem readback atual GCP.

### Verificações locais

- Primeira bateria: 42 testes passaram, incluindo encoder ONNX fixado real,
  consultas 256/257/422/1.500/3.000 tokens e grafo completo sobre fixture autoral.
- Bateria ampliada S47/S48/S49/functional_batch/P0-A/multi_query: 317 passaram,
  um skip opt-in S48 e uma falha ambiental de socket local no sandbox.
  O caso `test_live_executor_uses_real_spawn_loopback_transport_and_parser`
  passou isoladamente fora da restrição de socket (**1 passed**): servidor
  loopback com resposta sintética, sem endpoint externo ou geração real.
- Ruff e formatação globais aprovados; mypy padrão: 142 arquivos aprovados.
  Mypy explícito de multi_query e s48.graph: cinco arquivos aprovados.
- Compileall aprovado; links/âncoras revalidados após inclusão deste checkpoint:
  **1.567 verificados, zero problemas**. `git diff --check` aprovado.
- Após distinguir diagnósticos SEGMENTATION/RETRIEVAL: **53 testes específicos
  passaram em 8,45 s**, incluindo encoder real e grafo; Ruff/format/mypy explícito
  aprovados novamente. Não altera prompts, parser ou limites históricos.
- Suíte geral com ambos os opt-ins do encoder local:
  **2.438 passed, 82 subtests passed, 475,46 s**, sem skips. Dois avisos históricos
  de depreciação de fork em testes S43 de concorrência; nenhuma falha.
  A suíte iniciou antes do último ajuste de diagnóstico; os 53 testes específicos
  e mypy foram repetidos contra esse conteúdo final. O caso loopback bloqueado
  no sandbox também passou na suíte completa com permissão local.

Os testes não alteraram documentos reais nem autorizações. PROTOCOLO A/B,
validação científica, S50/S51 e Recovery A permanecem pendentes e independentes.
A recuperação longa não amplia o limite S49 de prompt: a fixture extensa cuja
consulta passa pode parar em A05 por orçamento de 16.000 caracteres, com A06/A08
SKIPPED. P0-B1-D ainda exige direitos/admissão real e composição futura autorizada;
P0-B2 exige seu próprio controle LIVE. Não se declara integração real concluída.

Estado: **P0-B1-T MULTI-QUERY RETRIEVAL IMPLEMENTED LOCALLY / PROVENANCE VERIFIED /
STATEGRAPH INTEGRATED / HISTORICAL ARTIFACTS PRESERVED / REAL-DOCUMENT EXECUTION
PENDING / NO LIVE / NO GCP / NO GIT PUBLICATION**.
## P0-B1-D — INDEX R1 e diagnóstico editorial, 30/10/2026

INDEX aprovado por hash e executado com encoder fixado local: nove chunks de R1,
384 dimensões, FAISS existente, reabertura sem encoder. Recibos privados e
PREPAREs reabertos; nenhum agente ou documento de consulta indexado.
Extração editorial v2 local usa faixas explícitas e provas de integridade, testadas
com fixtures autorais; nenhum recorte real criado. N1R mantém o primário integral
e falha no gate S37 de 4.000 caracteres, distinto de WordPiece e do envelope S49.
Alternativas e próximos gates no [contrato](governed-multi-query-v1.md#n1r-unidade-do-limite-e-alternativas).
Sem execução do lote, LIVE, GCP, commit ou push. Verificação direcionada: 93 testes
aprovados; Ruff, format, mypy dos quatro módulos, compileall e 1.578 links/âncoras
aprovados. Fingerprints herdados inalterados; novo fingerprint próprio da ponte
`075bf684039c5f1d140638ff2d4253fcbdc3ef3dd2c7c0b1929c97d91cd62d1d`.

## P0-B1-D — transição governada de versões, 30/10/2026

O contrato `p0-artifact-transition-v1` reabriu os dois PREPAREs e o INDEX R1 com
uma exportação privada, imutável e hash-pinned do verificador produtor. A mesma
prova foi confrontada com as interfaces atuais de registros, direitos, finalidade,
isolamento e índice. O resultado privado marcou quatro consultas e um contexto
como `ELIGIBLE_FOR_PROSPECTIVE_COMPOSITION`, sempre com
`execution_authorization=false`.

O índice R1 permaneceu `1439343f80e0cd508d334b7bd31447aca661aac7bfa3683b6f4f49def192cdc8`:
nenhum encoder, FAISS, PREPARE, agente ou execução foi invocado. Plano e prova de
transição são independentes dos históricos; reabertura repete o verificador
original e o corrente. Testes autorais cobrem versão/fingerprint incorretos,
adulteração, alteração de plano, direitos vencidos/revogados, contexto/índice
incorretos, concorrência e tentativa de usar o vínculo como Approval.

A proposta editorial privada N2/C1R preserva objetivos/temas/condições e resultados
VARSS/qualificadores/notas de amicacina, respectivamente. Falas e interfaces
administrativas ficam explicitamente omitidas; direitos de terceiros permanecem
pendentes. Não existem ainda HTML, offsets, hashes de faixas, snapshots ou decisões
para esses candidatos. A08 continua podendo falhar com `S49_PROMPT_BUDGET`; seus
contribuintes existentes são instrução do agente, documento primário integral,
contexto, resultados upstream, referências permitidas e serialização JSON.

# P0-B1-D — composição de bundles e manifesto prospectivo

Em 31/10/2026 foi implementada localmente a composição versionada dos três bundles
PREPARE sem reprocessar os seis documentos. A referência histórica reexecuta o
verificador produtor hash-pinned; N2/C1R usam seus recibos correntes; R1 e o índice
de nove chunks permanecem byte a byte. A composição valida posições, categorias,
identidades, recibos, produtores, grupos e índice antes de projetar qualquer base.

Direitos posteriores agora possuem contrato privado próprio, ligado ao artefato,
conteúdo, versão e PREPARE originais. O contrato não edita grants históricos e não
emite decisão. Fixtures autorais comprovaram grant válido, expiração, revogação,
alvo errado e TRANSMIT indevido. S51 `NOT_CONSTITUTED` exige exclusões exatas e
compromisso futuro; inventários conhecidos sem identidades normalizadas bloqueiam.

O manifesto privado final `data/p0-b1-d-composed-manifest-20261031-v3/` foi selado e
reaberto como `BLOCKED`. Bloqueios: direitos de uso posterior de N2/C1R e
normalização dos inventários CALIBRATION_60/históricos. Não existe plano
EXECUTE_SIMULATED nem HUMAN_DECISION. Nenhum PREPARE, INDEX, embedding, recuperação,
agente, LIVE, GCP, commit ou publicação foi executado neste incremento.
Hash lógico `b98070172a011ed692e1f0d6194da2f4eec749d241e55886669ba55152036ca5`,
arquivo `d156a8e77ec445d27724584690d39c0fa30a2964f7878934b0e4826d7cd9d640`,
software composto `e61480b859afebda9c74f3a2fdf86c3810d58578125225bdc61dd900293d4bde`
e índice R1 `1439343f80e0cd508d334b7bd31447aca661aac7bfa3683b6f4f49def192cdc8`.
