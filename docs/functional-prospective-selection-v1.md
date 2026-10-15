# S37-P — Seleção prospectiva funcional v1

**Estado: IMPLEMENTED / VERIFIED LOCALLY.** Trilha offline, independente de
S37-GCP/v2. [ADR-041](15-decisions.md#adr-041--seleção-prospectiva-sobre-admissão-funcional-existente).
Nenhum resultado desta trilha demonstra qualidade científica.

## Problema e admissão efetivamente existente

S35 consome `extraction.workflow.load_inputs(workspace, classification_run, history)`:
precisa reabrir resultados S31 e PreparedDocument persistido. Seu verificador,
read model e interface S36 continuam com esse pressuposto. S37-P não fabrica
ClassificationRun nem declara compatibilidade binária com bundles S35.

`functional_classification.admit` já implementa admissão **antes** da preparação e
classificação. Em workspace com marcador `functional-classification-v1`, grava:

- `raw.sqlite3`, ARIE/1: `documents`, `document_versions`, `document_collections`;
- `items/<sha256(document_id + ':' + document_version)>.json`: identidade/versão,
  `observed_sha256`, resolução de direitos e `ContentPermission`;
- `runs/` pode estar vazio; `prepared.sqlite3` pode não existir.

Presença no banco, aquisição ou arquivo avulso não equivalem a admissão. É preciso
conferir o par registro/raw, colunas/payload/hash, permissão ligada ao artefato e
`validate_resolution`. Origem é `source_id`/`source_name`/`external_id`/URL, com datas
de coleta e publicação preservadas. `document_id` identifica o documento;
`document_version` identifica a versão; `raw_fingerprint` inclui snapshot completo;
`observed_fingerprint` identifica conteúdo observado para direitos. PreparedDocument
e ClassificationResult surgem apenas durante a execução prospectiva.

## Contrato e seleção

`extensions/s37_p/selection.py` oferece `SelectionParameters`,
`AdmittedDocumentReference`, `discover`, `plan` e `reopen_plan`.
Schema `functional-prospective-v1`; método `identity-version-ascending-v1`.

Referência contém identidade, versão, selection_key SHA-256, origem, hashes bruto e
observado, nome/hash do registro de admissão e hash da resolução de direitos.
Não contém label, score ou execução S31. O seletor não abre resultados de `runs/`.
Não exige ausência de S31: funciona igualmente sem classificação anterior.

Ordenação ascendente `(document_id, document_version)`; todas as versões explícitas
são candidatas, sem escolher silenciosamente a última. Filtros opcionais por IDs e
source_ids usam igualdade exata; listas duplicadas são rejeitadas. Limite inteiro
1–1000, padrão 20; limita versões, não identidades distintas. Aplica direitos,
exclusões e filtros antes do limite. Nenhuma escolha por relevância ou prioridade.

Manifesto privado contém parâmetros, referências selecionadas na ordem e decisões
por candidato: ELIGIBLE, NOT_ADMITTED, RIGHTS_MISSING, RIGHTS_NOT_GRANTED,
HISTORICAL_OVERLAP, FILTERED_OUT, LIMIT_REACHED ou REQUESTED_DOCUMENT_MISSING.
Plano vazio é inspecionável, mas não executável. Corrupção/identidade divergente,
registro órfão/duplicado, banco indisponível ou referência adulterada abortam a
seleção com erro, em vez de serem contabilizados como ineligibilidade legítima.

Exclusão reutiliza `functional_classification.identities`: ID, URL, identidade
externa e hash do texto não vazio. Todos os bancos ARIE/1 sob o histórico explícito
são reabertos somente leitura, excluindo o workspace de entrada; pelo menos um é
obrigatório. O decoder histórico confere colunas/payload/hash; integrity_check e
foreign_key_check precedem leitura. Isso não implementa deduplicação semântica nem
prova que um diretório fornecido pelo operador contém todo o histórico possível.

## Direitos, segurança e integridade

`internal_storage` e `internal_display` precisam ser exatamente true na resolução
existente, reconstruída a cada seleção, execução e consulta. False/null/ausente não
recebem autorização implícita. Nome da fonte, URL e localização não concedem direitos.
Um override autoral de fixture não representa licença de conteúdo externo.

Plano fixa hashes dos bancos de exclusão, raw, workspace.json e registros de admissão,
manifesto e software. Execução reabre o plano antes e depois das análises. Consultas
reabrem o mesmo plano, incluindo direitos atuais. Revogação ou qualquer alteração
da entrada invalida o acesso ao bundle: nenhum conteúdo parcial é devolvido.
Alterações benignas no banco também exigem novo plano; não há atualização silenciosa.

Saídas exigem diretório novo, independente do workspace/histórico/plano. Diretórios
700, arquivos 600; symlinks e segmentos `..` são recusados. Não há sobrescrita,
rede, subprocesso, LLM, configuração de credenciais ou nova persistência analítica.
Os hashes detectam inconsistência, não são assinatura/autenticação de um curador.
Execução é local/serial; não há suporte a escritores concorrentes nas entradas.

## Pipeline e contratos

RawDocument admitido → Preprocessor S11 → RuleBaselineClassifier S12 → RuleExtractor
S32 → ExtractiveBaseline S33 → ConservativePrioritizer S34. Reutilização direta,
sem cópia de regras lexicais ou alteração de limiares. Todos os rótulos e abstenções
válidas seguem para as próximas etapas na demonstração funcional.

Envelope por seleção: `selection_key`, `prepared` (PreparedDocument integral ou null)
e `analysis`. Com preparação válida, `analysis` é o FunctionalAnalysisResult S35
validado pelos mesmos contratos; preserva classificação, extração, resumo,
prioridade e referências. Falha na preparação usa prepared_id=null e envelope
próprio, sem fingir snapshot. Sem banco preparado ou ClassificationRun S31 novo.

Etapas SUCCEEDED/FAILED/SKIPPED: exceções esperadas tipadas interrompem somente o
documento, deixam resultado null e sucessores SKIPPED. Não contam como irrelevant,
score 0, ausência de extração ou abstenção. Violação de contrato retornado, corrupção,
mudança de entrada/software ou erro inesperado abortam o lote; pode restar diretório
incompleto, sem recibo final. Não reusar esse diretório para mascarar a falha.
Validações de contrato ocorrem antes de consumir saídas posteriores.

Abstenção legítima, NO_SUPPORTED_EXTRACTION, NO_SUITABLE_SENTENCE,
TEXT_UNAVAILABLE e UNSUPPORTED_LANGUAGE são resultados válidos distintos de erro.
Prioridades 0/1/2 são ordinais experimentais; `alert_authorized=false` é invariável.
A fila é exclusivamente de candidatos a revisão futura; não autoriza entrega humana.

## Artefatos e reprodutibilidade

Plano: `manifest.json`, `plan.json`. Execução: cópia do manifesto, `results.json`,
`queue.json`, `summary.json`, `failures.json` e `receipt.json`. Recibo inclui UUID,
timestamps reais, duração total/por etapa, hashes de arquivos/software e referência
ao plano. Software inclui `src/aries/**/*.py` e extensão, com caminhos relativos ao
repositório. O fingerprint S35 original permanece intacto.

PreparedReference inclui hash de snapshot com created_at; IDs de menções/eventos e
hashes sucessores dependem desse hash. Portanto replay prospectivo não é byte-idêntico.
Após validar contratos completos, a projeção lógica remove somente created_at de
PreparedDocument/classificação e substitui hashes/IDs gerados dependentes desse
instante por nomes estáveis de nós (`selection_key`, etapa, índice de menção/evento).
As referências são substituídas em toda a cadeia/fila, preservando as arestas.
Os conjuntos `decision.mention_ids` e `decision.event_reviews`, ordenados em S34
pelos hashes físicos, são ordenados pelos nós simbólicos na projeção lógica.
Textos, fontes/datas originais, métodos, parâmetros, estados, motivos, evidências,
qualificadores, ordem e hashes de entrada continuam na comparação. Nenhum contrato
ou hash histórico é reescrito. A projeção não substitui a validação de integridade.

`logical_sha256` cobre manifesto e projeção de resultados/fila; exclui pasta de
execução, UUID e tempos do recibo. Plano também exclui caminhos/created_at do
manifesto lógico. Replay usa diretório novo e pode usar um plano novo equivalente.

## CLI reproduzível e demonstração prospectiva

Na raiz do repositório, Python 3.12 e venv existentes; nenhuma dependência adicional.
Use paths novos. A criação abaixo gera somente seis fixtures autorais e um sentinel
histórico artificial, todos identificados como sintéticos, com direitos por override.
Os source_ids codificam os dois formatos suportados; não afirmam origem PubMed/ECDC.
Textos/casos ficam versionados em `extensions/s37_p/synthetic.py`, antes dos resultados.

```bash
PYTHONPATH=src:extensions .venv/bin/python -m s37_p.synthetic data/s37p-synthetic-v1
PYTHONPATH=src:extensions .venv/bin/python -m s37_p plan --workspace data/s37p-synthetic-v1/workspace --history data/s37p-synthetic-v1/history --output data/s37p-plan-v1 --limit 6
PYTHONPATH=src:extensions .venv/bin/python -m s37_p run --plan data/s37p-plan-v1 --output data/s37p-run-v1
PYTHONPATH=src:extensions .venv/bin/python -m s37_p run --plan data/s37p-plan-v1 --output data/s37p-replay-v1
PYTHONPATH=src:extensions .venv/bin/python -m s37_p inspect data/s37p-run-v1
PYTHONPATH=src:extensions .venv/bin/python -m s37_p queue data/s37p-run-v1
PYTHONPATH=src:extensions .venv/bin/python -m s37_p show data/s37p-run-v1 SELECTION_KEY --evidence-stage classification --evidence-index 0
```

SELECTION_KEY é retornada por plan/inspect. `--document-id` e `--source-id` podem
ser repetidos no plan. show identifica a versão pelo selection_key, evitando
ambiguidade entre versões do mesmo documento. Detalhe de evidência revalida
EvidenceSpan e apresenta trecho literal, coordenadas Unicode semiabertas, identidade
preparada, versão bruta e referência de direitos. inspect/show/queue nunca chamam
prepare/classify/extract/summarize/assess. Falhas esperadas na CLI retornam exit 2;
erro inesperado permanece falha visível, nunca sucesso parcial.

Resultado observado: seis selecionados/processados, zero erros, 2 relevant /
1 irrelevant / 3 abstained, sete menções e dois eventos candidatos. Três resumos
com quatro evidências; outros três documentos têm estados explícitos de ausência
de sentença, texto indisponível ou idioma não suportado. Scores 0/1/2 = 4/2/0;
dois candidatos a revisão futura e zero alertas autorizados. Dezesseis spans
reabertos entre todas as etapas. Replay lógico idêntico, sem ClassificationRun S31.
São contagens de engenharia sobre fixtures, não medidas científicas.
Resultados efetivos e checks estão registrados em
[development.md](development.md#seleção-prospectiva-funcional--s37-p).

## Limites e continuidade

Sem processamento dos oito históricos ou dos 60 reservados; históricos apenas
reabertos para regressão. Sem aquisição, GCP, inferência, anotação, evaluator,
agreement, RAG, notificações ou servidor. S36 continua consultando S35, não S37-P.
Integração consultiva futura exigirá escopo próprio e preservar ambas as interfaces.
Direitos adicionais de documentos reais e governança operacional não são inferidos
do êxito sintético. Política de atualização/revogação concorrente permanece futura.

S19 UNRESOLVED; S24 PENDING/Ready for Human Annotation=NO; guia NOT FROZEN;
S28 NO_ELIGIBLE_WINNER; S29 gpt-oss-20b decidido; S30 READY_FOR_MACHINE_PASSES=NO;
A07 pendente; OQ-009 aberta; P4 parcial; P5 científico NOT STARTED.
