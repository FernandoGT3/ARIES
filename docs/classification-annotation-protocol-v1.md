# Protocolo de anotação de relevância — v1

**annotation_protocol_version = relevance-annotation-v1.**
**S15: Human Study Design = DECIDED; READY FOR CALIBRATION — NOT FROZEN.**
Decisão científica/metodológica do TCC registrada por instrução explícita do autor
em 2026-09-30, [ADR-023](15-decisions.md#adr-023--scientific-classification-study-design-and-human-review-governance).
Não afirma homologação por especialista AMR externo nem participação já realizada.
Task relevance-task-v1; [guia canônico relevance-guide-v1](classification-task-v1.md).

**Scientific Annotation = NOT PERFORMED. Agreement = NOT CALCULATED.
Calibration Sample = CREATED / VERIFIED LOCALLY (S21).
Calibration Corpus humano/anotado = NOT CREATED.
Scientific Evaluation = NOT PERFORMED.**
Infraestrutura offline implementada em [annotation/](../src/aries/annotation/__init__.py).
[Reprodução e evidências](development.md#calibração-científica--s15).

O [protocolo científico prospectivo](scientific-evaluation-protocol-v1.md) reutiliza
estes contratos sem alterar labels, evidências, revisores ou gates. Seu schema
suplementar referencia HumanAnnotation/Adjudication em vez de criar ground truth
paralelo. Nenhuma anotação, freeze ou avaliação foi executada por essa preparação.

## Objetivo e unidade

Obter referência humana auditável para FR-003/RR-003/RR-007/AO-05, independente
do classificador. Unidade: um PreparedDocument exato, identificado por prepared_id,
snapshot_sha256 integral, source_document_id/version e versões de preparação.
Preservar RawDocument imutável, derivado NFC, referências e histórico; PMID/URL
isolados não bastam. Fonte, query e prestígio editorial não determinam pertinência.

## Recorte primário — OQ-011 CLOSED

English (`en`), PubMed e ECDC News / Press Releases via RSS; publicação de
**2025-01-01 a 2026-08-31, inclusive**. As duas categorias já possuem integração
técnica e reduzem variáveis experimentais: literatura científica e comunicação
institucional/oficial. Isso não comprova representatividade ou cobertura histórica.
**Sem filtro geográfico** (clarificação S16): qualquer região pode ser objeto do
documento; ECDC é estrato institucional/fonte, não delimitação do fenômeno.

Cobrir organismos/fenótipos resistentes; genes/mecanismos; vigilância/epidemiologia;
uso de antimicrobianos/stewardship; transmissão/reservatórios One Health ligados
a AMR; intervenções/políticas/pesquisa diretamente relacionadas. Não é um dataset
geral de doenças infecciosas ou de One Health.

O sampler aceita idioma declarado en/eng e variantes regionais simples, sem detecção
ou tradução. Conferência humana de metadata incorreta continua necessária. Preserva
a precisão da publicação: uma data parcial representa intervalo, elegível somente
se integralmente contido na janela. RFC usa o dia no offset original. Data ausente,
inválida, estação ou formato não suportado não é preenchido com coleta/data atual.

Português, SciELO, PAHO/OPAS, ANVISA e outras fontes brasileiras/latino-americanas
permitidas ficam para **external validation**, com versão própria de corpus/protocolo.
Não misturar retroativamente ao benchmark primário.

## Universo e amostragem — OQ-007 CLOSED

**Calibração:** N=60 documentos reais, todos duplamente anotados independentemente.
Serve para entendimento do guia, ambiguidades, agreement e autorização metodológica
para o estudo principal. Não gera desempenho de classifier. Os 60 não entram
automaticamente no test final; reutilização exige decisão prospectiva explícita
que preserve independência experimental.

**Principal:** mínimo planejado de 600 documentos adjudicados; seleção inicial
aproximada de 360 PubMed e 240 ECDC. Sem quota de labels. Estratos de **aquisição**:
35% amr_enriched, 30% hard_negative, 25% random_source, 10% boundary. Esses nomes
não são gold, não garantem balanceamento e ficam ocultos dos revisores.

Hard negatives candidatos incluem infecção/zoonose/outbreak sem AMR, One Health
genérico, antibiótico sem discussão de resistência, resistência em outro domínio,
microbiologia sem implicação AMR e saúde geral. Cada item requer decisão independente.
A categoria de aquisição não determina o label.

**Histórico S15–S19:** [calibration-selection-v1.json](../config/calibration-selection-v1.json) fixa seed,
janela, idioma e quotas da calibração. Distribuição inteira mantém 36/24 por fonte
e totais 21/18/15/6; arredondamento é detalhe operacional registrado de S15:

| Fonte | AMR-enriched | Hard negatives | Random source | Boundary | Total |
|---|---|---|---|---|---|
| pubmed | 13 | 11 | 9 | 3 | 36 |
| ecdc_news | 8 | 7 | 6 | 3 | 24 |

**Decisão prospectiva vigente S20:** as oito células acima permanecem históricas e
diagnósticas. [calibration-design-v2](calibration-design-v2.md) exige somente as
margens simultâneas fonte=36/24 e aquisição=21/18/15/6, N=60, por ADR-028; nenhuma
matriz testemunha vira quota. O sampler greedy descrito abaixo continua legado,
reproduzível, sem equivaler à prova exata ou à seleção v2 implementada em S21.

O pool deve ser curado e versionado antes da seleção. Guardar universo acessível,
queries/filtros efetivamente usados, cobertura temporal, mecanismo de aquisição,
exclusões, seed e arquivos/hashes. Random source é amostra desse universo declarado,
não de todos os documentos existentes. S16 versionou e executou
[acquisition queries v1](historical-acquisition-v1.md): 20 meses × 4 estratos PubMed,
frames limitados e RSS atual ECDC sem histórico presumido. Pool real PARTIAL, 250
referências/0 elegíveis. Consulta de recuperação não é label nem estratégia validada
de revisão sistemática; não usar classifier para completar células.

[Sampler](../src/aries/annotation/selection.py) valida metadata contra raw/prepared
exatos e ordena cada célula por SHA-256 canônico de seed+referência. A ordem de células
é fonte PubMed/ECDC, depois estratos na ordem acima. No máximo um representante
por componente conectado de identidade, ID externo por fonte, corpo exato não vazio
e group_id conhecido; relações transitivas incluem itens inelegíveis. Não faz merge
semântico/eventual nem apaga documentos. Curadoria de relações desconhecidas permanece.

Seleção é determinística para pool/seed idênticos, independente da ordem do pool.
Hash do pool ordenado e plano, selection_order, fingerprint de conteúdo, data e
versão do protocolo integram o registro. O timestamp muda o hash do manifesto,
não seu membership. O algoritmo é conservador/greedy: pode apontar déficit em vez
de buscar outra combinação de grupos. Nunca relaxa quotas, repõe por fixtures ou
retorna corpus parcial como completo. Diagnóstico identifica déficit/exclusões;
nenhum manifesto é escrito quando falta item. Mudança do pool/plano exige nova
versão de artefato; a CLI recusa sobrescrita.

## Direitos e redistribuição — OQ-021 CLOSED como política

Acesso técnico não decide permissão. [RightsRecord](../src/aries/annotation/rights.py)
registra por item/artefato exato: artifact_sha256, may_display_internal,
may_store_internal, may_redistribute (true/false/null desconhecido), license_id,
terms_reference, rights_evidence, rights_checked_at com timezone e rights_notes.
Permissão true exige evidência e data; nenhuma é inferida pelo nome da fonte.
Preservar versões anteriores da evidência de direitos, inclusive revisões/revogação.

- Armazenamento desconhecido: somente referência, sem copiar texto para novo corpus.
- Anotação local: armazenamento **e** exibição internos explicitamente permitidos,
  com autorização específica annotation_display no ContentPermission S16. Nenhuma
  dessas flags autoriza redistribuição/publicação por si só.
- Export textual: também redistribuição explicitamente permitida e atribuição.
- Redistribuição desconhecida/negada: reference_only, sem título, abstract, corpo,
  snippets ou evidência textual. Offsets e referências ao snapshot podem ser usados.
- Restricted/excluded: não habilitados para anotação/export textual. Conteúdo restrito
  permanece fora de Git, fixtures e diretórios públicos, apenas em local autorizado.

Metadata publicável somente quando permitida: IDs, fonte, identificador externo,
URL, publicação, idioma, licença, labels, anotação/grupo/split e hashes. Não presumir
que manifesto privado completo seja publicável: notas de direitos, queries, rationale
ou atribuição podem exigir revisão. Não há novo export de dataset público nesta fase.

Governance_reference é código opaco, não caminho pessoal. Estados legados não
substituem RightsRecord para candidatos humanos. Compatibilidade sem RightsRecord
serve apenas às fixtures synthetic históricas. Contratos verificam declarações;
não verificam juridicamente evidências, identidade dos declarantes ou autorizações.
[Condições oficiais e limites](04-data-sources.md#governança-e-disponibilidade-para-calibração--s15).
Retenção/remoção específicas seguem as condições do item; nenhum prazo universal,
backend de object storage ou licença do código foi decidido. Fechamento da política
não significa que permissões individuais já foram obtidas.

## Apresentação cega

Export JSON por allowlist: example_id opaco, referência exata, idioma, título/corpo
se permitido e atribuição obrigatória. source_id fica no manifesto de linkage;
atribuição ou conteúdo podem revelar a fonte quando necessário, sem promessa de
cegamento editorial absoluto. Atribuição pública deve cumprir condições aplicáveis.

Não exportar prediction, score, label sugerido, baseline behavior, sampling_stratum,
query, selection_reason, group_id, split ou resposta do colega. Recebe apenas
manifesto/snapshots; não chama Classifier. IDs e textos livres devem ser neutros;
a revisão humana do pacote verifica pistas que não podem ser detectadas por schema.
Arquivos são dados inertes, sem execução de HTML/shell e sem fetch automático.
Conteúdo allowed_internal é consultado no ambiente autorizado por referência exata;
não há bypass textual no export nem UI/controle de acesso implementados pelo ARIES.

## Revisores e anotações — OQ-012 CLOSED para este protocolo

| Código | Pessoa designada pela tarefa S15 | Papel |
|---|---|---|
| reviewer-A | Luiz Fernando de Cristo Moloni | Autor, implementação e primeira anotação científica |
| reviewer-B | Prof. Marcos Gonçalves Quiles | Orientador, segundo revisor e supervisão metodológica |

Designação não afirma que já participaram/anotaram/aprovaram resultados. Não há
terceiro adjudicador nem revisão externa por especialista AMR nesta fase. Nomes
ficam neste registro autorizado; artefatos/logs usam códigos, sem email/CPF.

Mesmos 60 itens, pacotes separados, leitura independente. Coordenador restringe
acesso às respostas até ambas as submissões. Import valida seleção×revisores da
rodada; diagnósticos parciais não completam respostas ausentes. Não usar output de
baseline/LLM como verdade ou sugestão na primeira leitura.

HumanAnnotation preserva annotation_id, example_id, PreparedReference,
manifest_sha256, annotator_id (reviewer_id), annotation_round, status draft/submitted,
decision labeled/needs_review, label, evidence, rationale, created_at,
provenance e task/label_guide/annotation_protocol versions. Não duplicar campos
sinônimos. Correção usa novo ID/round/arquivo, conserva originais e motivação.
Rótulos binários exigem EvidenceSpan por campo e [start,end) em caracteres Python
Unicode, não bytes; needs_review exige motivo e label=null. Offset válido não
comprova ciência. Não mover trechos entre snapshots nem renormalizar durante revisão.

## Adjudicação e agreement

1. Receber as duas submissões independentes completas.
2. `close_round` registra hashes, revisores, rodada, manifesto e instante posterior
   às submissões. `agreement` revalida esse fechamento e recusa respostas alteradas.
3. Calcular agreement **pré-consenso**; preservar relatório, closure e originais.
4. Acordos geram consenso provisório, exigindo aceitação humana registrada.
5. Discordâncias vão à discussão de ambos com guia/evidência. Consenso exige label
   adjudicado e rationale; ausência de consenso → needs_expert_adjudication.

Modo `two_reviewer_consensus`, não independent third-party adjudication.
ConsensusAdjudication referencia Adjudication existente, participant_ids A/B e
status agreed/consensus_adjudicated/needs_expert_adjudication. adjudicator_id no
subregistro identifica **quem registrou** a decisão, um dos dois, sem terceiro papel.
O software não escolhe label nem atesta a realização da discussão. Originais são
vinculados por hashes integrais e preservados no bundle. Unresolved mantém label=null
e impede freeze/gold/test; não excluir pendências silenciosamente.

A ausência de terceiro especialista independente limita a força da adjudicação.
Futuros pesquisadores ARIES exigirão nova versão do protocolo, roles por versão/round,
preservação dos originais e decisão explícita sobre readjudicação.

### Gate prospectivo de calibração

**raw agreement ≥ 0.85 AND Cohen's kappa ≥ 0.70**, com N=60 real.
São critérios, não resultados atuais. Convenção operacional `independent-agreement-v1`:
raw agreement = pares com mesmo label binário / todos os pares submetidos.
Qualquer needs_review (inclusive ambos) não conta como acordo binário. Kappa usa
somente pares com dois labels, com denominador e cobertura resolvida explícitos;
needs_review não vira terceira classe. Kappa = (Po−Pe)/(1−Pe), null para zero pares
resolvidos ou Pe=1. Ausentes/drafts impedem fechamento, não reduzem denominador.
Essa convenção conservadora penaliza incerteza no raw agreement; a cobertura e a
seleção de pares limitam a interpretação de kappa. Não é evidência de verdade clínica.

Gate indefinido/falho não aprova início do principal: revisar ambiguidades, criar
nova versão se mudar semântica já utilizada e executar nova calibração apropriada.
O report diferencia ensaio synthetic (NOT_APPLICABLE_ENGINEERING) de rodada humana;
thresholds_met isolado não aprova estudo, direitos, representatividade ou competência.
**Agreement real = NOT CALCULATED.**

## Ciclos e congelamento

Há dois significados distintos de freeze: **imutabilidade semântica por primeiro
uso humano válido** e **aprovação metodológica para o principal após calibração**.
O gate não permite reescrever uma versão já utilizada. Se falhar, preservar v1 e
criar v2 para mudança semântica; registrar cada documento/rodada/versão. Draft ou
needs_review humano válido também congela significado; fixtures nunca o fazem.

S15 altera v1 antes de qualquer uso humano real, conforme autorização explícita.
Estado atual de guia/protocolo: READY FOR CALIBRATION — NOT FROZEN; não aprovado para
principal por agreement ainda inexistente. Histórico S14 preservado em Git 51f7eac.
`protect_used_version` é guarda explícita com histórico e hashes semânticos fornecidos
pelo operador; não é registry automático de Markdown, assinatura ou detecção de
mudanças semânticas. Correções editoriais exigem justificativa e snapshot Git.

Candidato → dupla anotação → fechamento/agreement → consenso → grouping → freeze
versionado do corpus → revisão de leakage → futuro split. Mudanças de membership,
snapshot, direitos ou protocolo exigem novo artefato/versionamento. freeze_corpus
exige nova corpus_version, todas as adjudicações resolvidas e instante consistente;
não cria gold científico/splits nem aprova principal automaticamente.
write_artifact cria arquivo 0600 exclusivamente, limite 1 MiB; não sobrescreve nem
segue symlink existente. Falha de disco pode deixar parcial para inspeção. Hashes
detectam alterações, não autenticação; operador preserva histórico e permissões.

## Grupos e splits futuros

Após anotação, adjudicação, grouping, freeze e revisão de leakage: planejar 60% train,
20% validation, 20% test por grupo. Estratificar labels quando possível sem violar
grupos e reportar diagnóstico por fonte. Mesma identidade/todas as versões, corpos
exatos e famílias conhecidas não atravessam splits. Relações desconhecidas requerem
curadoria; null group_id não comprova independência. Não unir eventos por similaridade.

Objetivo operacional de aproximadamente 60 gold relevant no test. Se a distribuição
observada não sustentar essa quantidade, ampliar antes do freeze, sem forçar labels.
Registrar split_version, corpus/hash, seed/algoritmo e atribuição completa. Tuning e
seleção de threshold/modelo somente em validation; test reservado à avaliação final.
Nenhum split científico, gold ou conversão automática para Corpus avaliado foi criado.

## Metas pré-experimento — OQ-014 CLOSED no alcance classificatório

Decisão prospectiva do autor via tarefa S15, **2026-09-30**, protocolo de avaliação
**relevance-evaluation-v2**. Prioridade: recall relevant, condicionado à precisão
e cobertura abaixo; FN cost > FP cost, **sem razão numérica inventada**.

| Métrica | Acceptance target |
|---|---|
| recall_relevant (inclui abstenções no denominador positivo) | ≥ 0.90 |
| Limite inferior do IC 95% do recall | ≥ 0.80 |
| precision_relevant | ≥ 0.75 |
| f1_relevant | ≥ 0.82 |
| macro_f1 | ≥ 0.80 |
| coverage | ≥ 0.90 |
| abstention_rate | ≤ 0.10 |
| operational_errors no test final | = 0 |

Reportar FN_classified e FN_abstained separados; não converter abstenção em
irrelevant. Fórmulas, null e macro política B [continuam v2](10-evaluation.md).
Metas não são resultados. S17/ADR-025 fecha `relevance-ci-v1`: Wilson bilateral
95%, alpha=0.05, sem continuidade, para recall_relevant confirmatório primário.
[Política aceita](10-evaluation.md#política-de-ic95--decisão-s17), apenas documental;
substitui a proposta S16, sem mudar evaluator v2 ou targets. Volume operacional,
latência, orçamento e SLOs gerais não são definidos por estas metas classificatórias.

Avaliação futura registra task/guide/evaluation/classifier/configuration/corpus/split
versions, hashes e ligação ao bundle/rodada/grupos. split_version opcional do report
legado é insuficiente quando null para reprodução científica. Benchmark exige
corpus humano permitido/adjudicado/congelado, protocolo, grupos/splits e metas
prévias; passar em testes de software não atende esses requisitos sozinho.

## Checkpoint humano

**Estado histórico S21: Human Study Design = DECIDED (S15, revisão amostral S20). Ready for Human Annotation?
NO — seleção criada/verificada em S21, pacotes/revisão pré-anotação pendentes.
Checkpoint S21 autorizou somente seleção; novo checkpoint antes de uso humano.** OQ-007/008/011/012/014 encerradas nos escopos acima;
OQ-021 encerrada como política, não como confirmação de todos os direitos.

Auditoria histórica S15: três PubMed com publicação em 2027; três ECDC em setembro
de 2026, nenhum na janela. S16 acrescentou aquisição real limitada: 240 PubMed + 10
ECDC, todos reference_only por falta de direitos individuais. 0 elegíveis,
**Calibration Corpus = NOT CREATED**; seleção registra déficit e não gera pacotes.
Aquisição técnica real não constitui anotação ou validação científica. Testes e
fixtures permanecem ENGINEERING ONLY. [Evidência](development.md#aquisição-histórica--s16).

No checkpoint histórico S16, a próxima ação era resolver direitos e ampliar o pool.
No estado S20, a prova exata exigia checkpoint e seleção. S21 concluiu a seleção;
próximo: preparação/conferência dos pacotes em tarefa autorizada própria. Rodada humana A/B é
futura, não executada automaticamente. P4-01 PARTIALLY IMPLEMENTED;
P4-01A VERIFIED, P4-01B infraestrutura IMPLEMENTED, ciência NOT PERFORMED. P5 não iniciado.

## Reposição prospectiva — S16

Política `calibration-replacement-v1`, [ADR-024](15-decisions.md#adr-024--pool-histórico-governado-e-reposição-pré-anotação).
Target de calibração continua 60 **elegíveis para anotação**. Antes de qualquer uso
humano, um candidato tecnicamente inelegível pode ser substituído pelo próximo
candidato elegível na ordenação SHA-256 de seed/referência S15, da **mesma fonte e
mesmo estrato de aquisição**, respeitando todos os agrupamentos conhecidos. Os outros
59 (ou demais remanescentes) mantêm IDs, conteúdo e ordem. Sem candidato suficiente:
déficit explícito, nenhum manifesto parcial promovido a N=60.

Motivos fechados: INSUFFICIENT_RIGHTS, INACCESSIBLE, CORRUPT_ARTIFACT,
LANGUAGE_OUT_OF_SCOPE, PUBLICATION_OUT_OF_SCOPE, INVALID_IDENTITY, PREPARATION_ERROR,
CONFIRMED_DUPLICATE. Curador deve preservar evidência técnica que sustenta o código;
nenhum código representa julgamento de relevância. Nunca substituir por label,
score, desacordo, interesse ou para balancear classes desconhecidas.

API [replace_candidates](../src/aries/annotation/replacement.py) recebe manifesto,
pool, raw/prepared, plano, exclusions por example_id, histórico completo de annotations,
instante real e nova corpus_version. Mantém referências excluídas no pool para
preservar grupos transitivos; manifesto original/artefatos não são alterados.
Recibo registra candidato original, motivo, substituto, tempo, fonte/estrato,
sampler/plano/protocolo, pool hash e hashes dos manifestos. Novos pacotes só podem
ser exportados de novo manifesto válido em diretório privado novo. Não há CLI de
reposição nem reposição real executada nesta sessão.

Qualquer registro de uso humano, inclusive draft/needs_review, bloqueia esta API;
operador deve fornecer histórico completo — não existe descoberta automática de
respostas fora dos artefatos locais. Problema descoberto após anotação requer
tratamento metodológico versionado, não reposição por conveniência. No principal,
N≥600 significa documentos finais **adjudicados/elegíveis**, não quantidade sorteada;
nenhum corpus principal ou split foi construído em S16.

## Atualização de elegibilidade S17

A fronteira de relevant/irrelevant não mudou. S17 operacionaliza publicação PubMed
por **dp/pdat**, substituindo o gate local conservador S16 apenas para essa fonte;
precisão/datas originais e conflito ficam preservados. ECDC compara publicação da
página ao RSS, sem usar atualização/coleta. [Método e resultado](eligibility-reaudit-v1.md):
251 materializados, 27 elegíveis, 34 posições em déficit nas células S15.
Calibração/pacotes NOT CREATED; nenhuma execução do sampler sobre dados reais nesta
sessão. Primeiro resolver déficits e revisar S17; seleção futura deve consumir os
contratos auditados. Não reabrir decisões S15 nem iniciar anotação/modelo/P5.

## Adapter operacional S18

O [adapter auditado](governed-expansion-v1.md#vista-auditada-e-diagnóstico) implementa
a entrada requerida após S17. Manifest v3 referencia a vista de elegibilidade e
preserva algoritmo/seed/quotas/grupos/reposição. Formatos anteriores continuam
reproduzíveis. Diagnóstico não seleciona: N=60 real requer novo checkpoint humano.
Não há alteração semântica deste protocolo ou de relevance-guide-v1, nem primeira
rodada humana nesta etapa; guia READY FOR CALIBRATION / NOT FROZEN.

## Revisão prospectiva da calibração — S20

[ADR-028 / método v2](calibration-design-v2.md) supersede somente as quotas cartesianas
como hard constraints futuras; não altera recorte, guia relevance-guide-v1,
relevance-annotation-v1, reviewers A/B, consenso, reposição, metas ou relevance-ci-v1.
O desenho de seleção tem versão própria nova, calibration-design-v2; não reinterpreta
manifestos antigos. Revisão explícita antes de qualquer anotação, gold, agreement,
avaliação científica ou resultados de modelo, sem ajuste pós-hoc por desempenho.
Estratos são aquisição; não se exige a mesma proporção dentro de cada fonte.

Prova offline sobre vista S19: CALIBRATION_CAPACITY_FEASIBLE. Exige margens simultâneas
36/24 e 21/18/15/6 e no máximo um por componente transitivo, incluindo pontes via
inelegíveis. Precedência, seed/ranking e gates anteriores permanecem. ECDC_CAPACITY_UNRESOLVED
continua válido como limite histórico da fonte; zero boundary pode decorrer de
precedência, sem demonstrar ausência de conteúdo One Health.

Nenhuma amostra/pacote/rodada criada. Guia/protocolo READY FOR CALIBRATION / NOT FROZEN;
primeiro uso humano continua gatilho de imutabilidade. FEASIBLE não autoriza selecionar
automaticamente; futuro contrato/execução v2 requer novo checkpoint humano. Não usar
view.select ou historical select legados como seleção do desenho marginal.

## Seleção efetiva — S21

Checkpoint humano S21 autorizou apenas implementar/executar/verificar seleção privada.
[Resultado próprio v2](calibration-selection-v2.md): 60 documentos/60 componentes,
36/24 por fonte e margens globais 21/18/15/6. Sem alteração semântica de guide/task/
annotation-protocol, revisores, consenso, reposição, metas ou primeiro uso humano.
Manifests legados e reposição S16 não são conversores implícitos do novo resultado.
Pacotes/revisão pré-anotação dependem de incremento/checkpoint separado, assim como
uso humano real. Nenhum pacote A/B, resposta, agreement, freeze ou corpus gold existe.

## Preparação interna — S22

[ADR-030 / contrato de pacotes](annotation-packages-v1.md) integra a seleção v2 sem
reinterpretar CandidateManifest ou o exportador textual legado. A tarefa S22 autoriza
armazenar os pacotes **somente no ambiente privado interno**, com storage/display/
annotation_display confirmados para cada artefato; não autoriza distribuição pública.
O export legado continua exigindo redistribuição. O pacote novo é uma projeção de
consulta interna, sem UI, ACL ou entrega aos revisores nesta etapa.

Preserva os campos da apresentação já definida: example_id do candidato, referência
PreparedReference exata, idioma, normalized_title, prepared_text, attribution e
governance_reference opaca. Não acrescenta fonte/data/URL como novos campos visíveis;
atribuição e conteúdo podem conter esses elementos, como antes. Não remove referência
exata exigida pelo protocolo. Texto mantém offsets/NFC; sem novas fontes ou full text.
Mantém ordem da lista selecionada, assim como o exportador conserva a lista recebida,
igual para A/B; nenhuma randomização nova. Essa ordem e o contexto editorial podem
permitir inferências: não se promete cegamento absoluto, e revisão humana de pistas
continua necessária no checkpoint. Estratos, ranking e razões ficam no mapping privado.

example_id identifica o documento nos dois pacotes. annotation_id continua reservado
à futura resposta humana; nenhuma resposta vazia/draft é gerada. A preparação não
é primeiro uso humano nem freeze. HumanAnnotation e governança de respostas permanecem
intactos; a API legada de importação não aceita automaticamente o novo mapping.
Uso humano/entrega e integração de respostas exigem continuação explicitamente
autorizada. Ready for Human Annotation = NO — HUMAN CHECKPOINT REQUIRED.

## Infraestrutura posterior — S23

[ADR-031/checkpoint e integração](preannotation-checkpoint-and-response-integration-v1.md) implementa o gate explícito e a ponte
do mapping S22 para o HumanAnnotation existente. Este apêndice não altera semântica
de labels, evidências, revisores, primeiro uso humano, fechamento ou consenso.
S22 permanece ligado aos hashes documentais históricos de sua execução; a reabertura
usa esses snapshots do Git local, sem regenerar pacotes. A inspeção real S23 produz
PENDING; não aprova/entrega/anota. annotation_id continua recebido/validado, sem
novo gerador; import exige histórico explícito e APPROVED persistido. Novas rodadas
e fechamento científico não são executados por esta ponte round=1.

## Apresentação prospectiva e governança — S24

[ADR-032/política canônica](reviewer-presentation-and-human-governance-v1.md) mantém task/guide/protocol e round=1.
S22 produziu mesma ordem A/B; S23 registrou checkpoint PENDING; S24 rejeita sua
liberação nessa configuração e cria nova apresentação, sem mudar seleção/conteúdo.
Primeira passagem separada, sem discussão dos casos, respostas alheias ou assistência
de LLM/classifier/baseline/prediction. Orientação igual somente com guia/protocolo
e exemplos sintéticos/externos, nunca os 60 selecionados. Inglês técnico suficiente
é necessário; familiaridade de domínio desejável, sem certificação automática.
Designações S15 não comprovam confirmação operacional S24. Cada slot recebe apenas
seu pacote em futura entrega autorizada; mapping/plano coordinator-only, respostas
separadas. Confirmar independência, orientação e enquadramento institucional quando
aplicável; software não decide necessidade/dispensa de CEP/CONEP. Checkpoint novo
PENDING, sem entrega, resposta ou primeiro uso; needs_review/consenso/metas intactos.

## Continuidade prospectiva S25 — fora da rodada humana

[ADR-033/método machine-only](provisional-machine-labeling-v1.md) autoriza apenas
trilha provisória de desenvolvimento, não mudança da semântica deste protocolo.
B confirmado pelo coordenador; formalização institucional postergada no estágio
machine-only, exigida antes de entrega/coleta humana/uso externo ou operacional
conforme determinação aplicável. S24 continua PENDING, sem resposta ou primeiro uso.
LLM permanece proibido DURANTE a anotação humana. Labels/rationales de máquina não
entram nos pacotes/orientação nem são vistos na primeira passagem independente.
Os 60 são desenvolvimento/calibração; não holdout final, especialmente após ajustes.
Guia NOT FROZEN; nenhum agreement/consenso/evaluator/gold/split/freeze/P5.
