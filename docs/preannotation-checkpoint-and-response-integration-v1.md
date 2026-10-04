# Checkpoint pré-anotação e integração explícita de respostas — S23

**P4-01B / ADR-031.** Infraestrutura de engenharia; não constitui decisão humana,
entrega, anotação ou avaliação. Decisão em [ADRs](15-decisions.md#adr-031--checkpoint-humano-pré-anotação-e-integração-explícita-de-respostas),
execução e checks em [development](development.md#checkpoint-pré-anotação-e-integração--s23).

## Fronteira e contrato preservado

Engineering readiness, checkpoint humano, realização da anotação e integração de
respostas são quatro estados distintos. Pacotes válidos não aprovam o checkpoint;
um checkpoint aprovado não comprova anotação; integração não fecha rodada e não
calcula agreement/consenso/avaliação. S23 real termina **PENDING**, com Ready for
Human Annotation=NO. Nenhuma resposta real, inclusive draft, foi criada/importada.

O módulo annotation é estendido por [checkpoint.py](../src/aries/annotation/checkpoint.py),
[responses.py](../src/aries/annotation/responses.py), [response_io.py](../src/aries/annotation/response_io.py)
e [response_cli.py](../src/aries/annotation/response_cli.py). Não há dependência nova.
Mapping S22 continua distinto de CandidateManifest; APIs legadas não são alteradas.

[HumanAnnotation](../src/aries/annotation/contracts.py) é o único contrato científico:
`annotation_id`, `example_id`, `prepared`, `manifest_sha256`, `annotator_id`,
`annotation_round`, `status`, `decision`, `label`, `evidence`, `rationale`, `created_at`,
`provenance`, `task_version`, `label_guide_version`, `annotation_protocol_version`,
`schema_version`. São reutilizados `from_mapping`, enums, identifier, PreparedReference
e EvidenceSpan. Não há generator de annotation_id no contrato anterior: o ID é
**recebido obrigatoriamente** e validado como código opaco pelo identifier existente
(`[A-Za-z][A-Za-z0-9._-]{0,63}`), com unicidade. S23 não escolhe UUID/hash/contador.
`example_id` identifica o documento; não substitui o ID da resposta.

`draft/submitted`, `labeled/needs_review`, labels relevant/irrelevant e rationale
continuam com as regras anteriores: labeled exige label binário e evidência;
needs_review exige label=null e justificativa; rationale opcional tem limite de
1000 caracteres. Offsets [start,end) usam caracteres Python Unicode do PreparedDocument
exato, sem renormalização. `needs_expert_adjudication` pertence ao consenso, não é
label/decision individual permitido. Validação estrutural não comprova a correção
científica da decisão ou da evidência.

## Checkpoint versionado

`preannotation-human-checkpoint-v1` contém exatamente:

| Campo | Semântica |
| --- | --- |
| schema_version | Contrato do checkpoint |
| binding | Seleção/schema/hash lógico S21, mapping/schema/hash S22, hashes A/B e recibo S22, versões, hashes históricos guia/protocolo, reviewers, N=60, provenance |
| binding.scope / annotation_round | CALIBRATION_FIRST_INDEPENDENT_ROUND / 1 |
| status | PENDING, APPROVED ou REJECTED |
| decision | null em PENDING; registro explícito nos outros estados |
| checkpoint_sha256 | Fingerprint canônico de todos os demais campos |

A inspeção calcula somente PENDING. Uma decisão futura usa outro arquivo, sem
sobrescrever o pendente. Seu registro exige `status`, `decided_by` (código opaco),
`decided_at` com timezone, `rationale` não vazio e `pending_checkpoint_sha256`.
O registro deve referenciar exatamente o pendente reconstituído; a transição só
parte de PENDING. A CLI exige arquivo privado de decisão e opt-in próprio, nunca
aprova porque os testes passaram. Hashes não autenticam pessoas, não são assinatura
nem homologação institucional. A responsabilidade de fornecer uma decisão humana
verdadeira permanece operacional, sem identidade/ACL fictícia.

O dossiê `preannotation-checkpoint-dossier-v1` consolida: 60 A e 60 B, mesmos exemplos
na mesma ordem, hashes/lineage/direitos internos verificados, mapping privado,
allowlist sem predictions/labels/ranking/strata e lista dos campos efetivamente
visíveis. Explicita pistas contextuais de atribuição/conteúdo/ordem/referências,
ausência de cegamento absoluto e dependência da independência real dos revisores.
Entrega/ACL por reviewer não são implementadas. Nenhuma heurística ou LLM decide
se o documento está cego. Resultado: PREANNOTATION_CHECKPOINT_READY_FOR_HUMAN_REVIEW.

## Transporte e integração futura

O envelope `s22-response-batch-v1` possui exatamente `schema_version`,
`checkpoint_sha256`, `package_sha256`, `annotator_id`, `annotation_round`, `responses`.
Cada response contém **todos** os campos HumanAnnotation, exceto `prepared`.
Não aceita campos extras, nem defaults para IDs, labels, rationale, status ou datas.
`manifest_sha256` referencia o hash lógico do mapping S22. A única resolução técnica
é `prepared`, obtida de `mapping.items[].s21_selected_record.prepared` pelo example_id.
O mapping e o documento auditado são revalidados contra S21 e a permissão interna.

O import exige checkpoint APPROVED persistido, pacote do reviewer correspondente,
round=1, versões/provenance iguais, 60 exemplos únicos da seleção e annotation_ids
únicos. Evidências são validadas no snapshot exato. Uma resposta anterior ao instante
da aprovação não é aceita como rodada oficial; o arquivo de origem é preservado.
Isso não apaga eventual uso humano anterior ocorrido fora deste fluxo: sua existência
continua exigindo registro e proteção da versão conforme S15.

A validação diagnóstica aceita lote incompleto apenas para contar ausências; retorna
INCOMPLETE, sem criar itens. O import completo exige 60 registros, mas preserva drafts
e needs_review: completude de transporte **não** é fechamento científico da rodada.
A API/CLI não realiza close_round, agreement, consenso, evaluator, classificação,
aquisição ou seleção. Não copia A para B e não usa conteúdo de A para julgar B.

`--history` é obrigatório nas operações de resposta: listar, em ordem de importação,
todos os bundles anteriores; vazio declara explicitamente primeiro import.
A API de import também exige history explícito. Cada bundle histórico é reaberto
contra suas origens e o histórico anterior, detectando reimport, annotation_id
reutilizado (inclusive entre A/B) e exemplo repetido no mesmo reviewer/round/mapping.
Não existe registry global ou descoberta de imports omitidos: fornecer histórico
completo é responsabilidade do coordenador, como no protocolo anterior. Correções
preservam originais; novas rodadas não são implementadas por esta ponte round=1.

`integrate` devolve `s22-integrated-responses-v1`: checkpoint, mapping, hash do lote
original, hashes do histórico, HumanAnnotations existentes, diagnóstico e hash lógico
do resultado. Ordem canônica é a ordem do mapping, sem ordenação por label. O lote
original é preservado; inverter sua ordem conserva HumanAnnotations, mas muda o hash
da entrada e, corretamente, o lineage do resultado.

`observed_human_use` registra o menor created_at e hashes das anotações humanas válidas
recebidas, inclusive draft/needs_review, com escopo PROVIDED_HISTORY_AND_BATCH_ONLY.
Esses registros exigem imutabilidade semântica pelo protocolo existente; não se trata
de freeze/gold ou aprovação para estudo principal. Não afirma ausência de uso externo
não fornecido. Testes com provenance=human são exclusivamente fixtures de engenharia;
o fluxo real S23 não recebe qualquer anotação e não dispara primeiro uso humano.

## Disco, replay e compatibilidade histórica

A entrada real é reaberta por `load_context`: verificador S22 original em cópia
temporária dos arquivos src/config registrados, exigindo bytes idênticos aos atuais;
snapshots documentais históricos lidos do Git local do implementation S22
`877ba80dcce5e68c3a35700ce19879b385128616`, conferidos contra os hashes do mapping.
Isso permite apêndices documentais S23 sem trocar o protocolo ao qual S22 está ligado.
O verificador S22 reabre também S21/prova S20 e evidências auditadas; verificação pura
S22 é repetida na infraestrutura corrente. Nenhum artefato é regenerado. Ausência,
fonte histórica alterada ou corrupção falha com INCOMPLETE, não aprovação implícita.

Saídas são diretórios novos 0700/arquivos regulares 0600, criação exclusiva e recusa
de symlinks no caminho. Inspeção escreve checkpoint.json, dossier.json, software.json
e execution.json. Import futuro escreve source-batch.json, checkpoint.json,
integrated.json, software.json e execution.json. Recibo tem hashes dos bytes de cada
arquivo; resultado lógico independe da pasta/timestamp/recibo. Reabertura confere layout,
permissões, hashes, snapshot de software e recalcula o contrato. Alterar o runtime
exige preservar/usar seu snapshot histórico; não editar recibos para fazê-los passar.

Dados reais permanecem em data/ ignorado. A CLI imprime apenas estados/contagens;
falhas são códigos sem IDs ou texto. Códigos incluem CHECKPOINT_PENDING/REJECTED,
PACKAGE_MISMATCH, MAPPING_MISMATCH, UNKNOWN_EXAMPLE, DUPLICATE_EXAMPLE,
DUPLICATE_RESPONSE_ID, MISSING_RESPONSES, REVIEWER_MISMATCH, ROUND_MISMATCH,
ANNOTATION_SCHEMA_VIOLATION, SOURCE_EVIDENCE_INCOMPLETE e falhas de integridade.
Outros erros de schema/I/O viram INVALID_OR_INCOMPLETE_EVIDENCE. Não são labels.

## Operações

`PYTHONPATH=src .venv/bin/python -m aries.annotation.response_cli --help` descreve
as operações `inspect`, `verify-inspection`, `decide`, `verify-response`,
`import-response-batch` e `verify-import`. Todas recebem base/audits/run/capacity-proof/
selection/packages/output. Na decisão, output é arquivo novo sob diretório 0700;
nas demais operações persistidas é diretório exclusivo.

Somente inspect/verify-inspection são executados sobre artefatos reais em S23.
Decisão futura requer `--checkpoint`, `--decision`, `--confirm-record-decision`;
import futuro requer `--checkpoint`, `--batch`, `--history` e `--confirm-import`.
O booleano não substitui APPROVED válido. verify-response detecta ausências com
exit=1; verify-import reabre o lote persistido sem criar novos registros.
Comandos reais read-only/inspeção estão em development. Aprovação/entrega/primeira
rodada dependem de nova decisão humana separada, nunca da aprovação dos testes.

## Continuação prospectiva S24

S23 terminou PENDING, como registrado acima. A tarefa [S24/ADR-032](reviewer-presentation-and-human-governance-v1.md)
autorizou registrar REJECTED em arquivo separado para liberação humana da configuração
S22, preservando o original. Novo plano/pacotes v2 e checkpoint v2 PENDING possuem
binding próprio. Não são aceitos pelas APIs v1 deste documento nem transformados
em CandidateManifest; aprovação/import v2 futuros exigem continuação explícita.
S24 não cria respostas nem modifica HumanAnnotation ou a semântica do primeiro uso.
