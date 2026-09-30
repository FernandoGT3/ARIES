# Protocolo de anotação de relevância — v1

**annotation_protocol_version = relevance-annotation-v1.**
**PROVISIONAL / EXPERIMENTAL — NOT FROZEN**, S14/P4-01B.
Guia: **relevance-guide-v1 — PROVISIONAL / EXPERIMENTAL — NOT FROZEN**.
Task: relevance-task-v1, relevância temática documental AMR/One Health, não validada
cientificamente. [Definições de rótulos](classification-task-v1.md) são canônicas;
este documento organiza a obtenção independente de referência humana. Nenhuma
aprovação por orientador/especialista, pessoa participante ou anotação real foi obtida.

**Scientific Annotation = PENDING. Scientific Evaluation = NOT PERFORMED.
Agreement = NOT CALCULATED. Corpus científico = NOT AVAILABLE.**
Infraestrutura offline em [annotation/](../src/aries/annotation/__init__.py), ADR-022;
[comandos reproduzíveis](development.md#anotação-offline--p4-01b--s14).

## Objetivo e unidade

Preparar referência humana auditável para FR-003/RR-003/RR-007/AO-05, independente
do classificador avaliado. A unidade é **um PreparedDocument exato**, com
prepared_id, snapshot_sha256 do snapshot integral, source_document_id/version e
versões de transformação/configuração. Reutiliza PreparedReference de ADR-021;
URL/PMID/título isolados não bastam. Preservar raw, derivado e referências juntos.
A anotação registra task/guide/protocol version, rodada e fingerprint do manifesto.
Fonte, prestígio editorial, query e resultados computacionais não definem rótulo.

## Apresentação cega

O pacote JSON individual apresenta example_id opaco, referência exata, idioma
**declarado**, título e corpo preparados separados quando a redistribuição é
permitida. Atribuição e referência de permissão pública acompanham o texto quando
necessárias às condições de uso. A fonte pode ficar reconhecível por atribuição ou
pelo próprio documento; não se promete cegamento editorial absoluto.

O export usa allowlist. Não apresenta predictions, scores, labels sugeridos,
query, selection_reason, baseline behavior, group_id, train/validation/test,
anotações de colegas ou decisões de adjudicação. Recebe apenas manifesto e snapshots;
não chama Classifier. Dois revisores recebem pacotes separados, com o mesmo texto.
O coordenador não compartilha respostas antes da submissão independente. A futura
comparação com baseline/modelos ocorre depois. Não usar baseline→confirmação humana
como protocolo principal. Baseline e LLM nunca são anotadores/adjudicadores/gold.

IDs, nomes de versões e atribuições devem ser neutros: não codificar classe prevista,
query ou estrato. O software valida forma e campos; o coordenador revisa informação
sensível ou sugestiva no conteúdo livre. Pacotes são arquivos de dados, sem HTML,
JavaScript, shell, templates, links executáveis pelo ARIES ou visualizador web.

## Decisão, evidência e casos difíceis

Aplicar o guia provisório: relevant exige tema AMR sustentado; irrelevant exige
texto suficiente sobre assunto fora desse recorte. Ausência lexical isolada não
prova irrelevância. needs_review é ausência de decisão temática, label=null e motivo
obrigatório, nunca terceiro rótulo ou negativo. Erro de arquivo/schema é falha técnica.

Toda decisão binária exige EvidenceSpan: campo normalized_title ou prepared_text,
[start,end) em caracteres Python Unicode, não bytes/UTF-16. Registrar suporte ao tema
ou trecho que demonstra o assunto excluído. Para ausência, registrar trecho examinado
e justificativa quando necessária; um offset válido não prova correção científica.
Não mover offsets entre snapshots, nem normalizar novamente ao preencher o pacote.
Título isolado não basta; conflito título/corpo → needs_review e evidências dos dois.
Texto ausente, truncamento relevante, markup que impede compreensão ou metadado
incompatível → needs_review; não completar texto nem fazer fetch automático.

| Categoria de fronteira | Interpretação provisória / decisão pendente |
|---|---|
| AMR explícita sem One Health explícita | Guia v1 admite pertinência temática sem exigir múltiplos setores; validar cientificamente. |
| Resistência investigada, resultado negativo | Tema pode ser pertinente; conservar negação, sem afirmar resistência. |
| One Health sem AMR explícita | needs_review; OQ-008/011, sem exclusão automática. |
| Stewardship / surveillance / diagnóstico | Relação sustentada com AMR orienta leitura; termo isolado não decide. Fronteira sem relação explícita requer decisão científica. |
| Uso de antibiótico sem resistência | Não inferir AMR; examinar contexto, registrar dúvida. |
| Zoonoses / saúde animal / infecção sem resistência | Não inferir AMR; categorias candidatas de negativos difíceis, sem rótulo final por categoria. |
| Genes de resistência / estudos ambientais | AMR temática quando sustentada; não inferir fenótipo, infecção ou transmissão entre setores. |
| Revisões sistemáticas / laboratório / metodologia | Tipo editorial não exclui; considerar objeto temático e limites do texto disponível. |
| Políticas públicas / notícias institucionais / awareness campaigns | Instituição ou campanha não define rótulo; pertinência depende do texto. Limites de menção incidental precisam de decisão científica. |
| Resistência não antimicrobiana / uso não microbiológico de “resistance” | Categorias candidatas de hard negatives; confirmação individual humana. |

Idioma é decisão OQ-011: English only, PT+EN ou outros, competência dos revisores,
exclusão justificada/needs_review e eventual tradução futura. PT/EN são apenas limites
do baseline. Não descartar idioma, assumir inglês ou traduzir automaticamente.
Guardar idioma declarado; erro de metadata exige registro/curadoria, não mudança silenciosa.

## Candidato, amostragem e governança

CandidateManifest/corpus-manifest-v1 contém referências e metadata, sem textos:
example_id, prepared, source_id, language, group_id conhecido ou null,
selection_reason, governance_status/reference, attribution, annotation_status=candidate.
A procedência synthetic/human separa ensaio de engenharia de futura curadoria real;
human no manifesto **não afirma que o candidato já foi anotado**. source_id deve ser
conferido contra o raw pelo curador; PreparedDocument não carrega essa metadata.

O plano guarda target_sample_size, sampling_rationale e class_balance_strategy.
**Todos TBD/null para ciência.** Nenhum N, proporção de classes ou quota aprovada.
Amostragem futura deve registrar universo, critérios de inclusão/exclusão, seleção
reproduzível e dimensões disponíveis: fonte/categoria, PubMed versus RSS, idioma,
período de publicação com precisão preservada, tamanho/ausência do texto e presença
ou ausência de sinais lexicais. Comportamento do baseline pode ajudar a amostrar
casos difíceis em registro privado do coordenador, nunca no pacote de primeira leitura.
Não tornar score/keyword verdade de referência. Não colher só query positiva AMR.

Incluir positivos plausíveis, negativos plausíveis, categorias difíceis/limítrofes
e cobertura heterogênea, sem impor seus rótulos antecipadamente. Distribuição de
classes só é conhecida após humanos; documentar viés de seleção e lacunas por estrato.
Guardar decisões amostrais fora do pacote cego. O congelamento inicial do plano de
seleção não é congelamento científico do corpus adjudicado.

Inventário local S14, somente leitura: dois bancos de smoke, três identidades/três
snapshots/seis coletas em cada; nenhum banco preparado localizado em data/. Smokes
não têm anotação, amostragem balanceada ou direitos por item verificados para este
estudo. Nenhum foi promovido a corpus candidato científico. Negativos adequados,
representatividade e volume permanecem lacunas; coleção futura requer escopo próprio.
Apenas dois exemplos existentes foram referenciados nas [fixtures de engenharia](../tests/fixtures/annotation/README.md).
**Candidate Corpus = CREATED — ENGINEERING ONLY.** Não houve coleta/scraping/publicação.

| Estado de governança | Referência local | Anotação local autorizada | Texto no export |
|---|---|---|---|
| redistribution_unknown | Permitida no manifesto | Não habilitada pelo validador até registrar permissão | Não |
| allowed_internal | Permitida | Sim, conforme permissão registrada, fora do export textual | Não |
| redistributable | Permitida | Sim | Sim, com atribuição e registro de permissão |
| restricted / excluded | Pode conservar registro da exclusão/restrição | Não habilitada | Não |

allowed_internal/redistributable exigem governance_reference; redistributable exige
attribution. Esses campos são declaração documentada do curador, **não verificação
jurídica automática**. Conferir condições por fonte/item, direitos de terceiros,
texto transformado, finalidade, destinatários e atribuição no [catálogo](04-data-sources.md).
PubMed não confere licença uniforme; regra geral ECDC não resolve direitos de terceiros.
OQ-021 permanece OPEN para licença, retenção, remoção e redistribuição multi-fonte.
Governance_reference é código opaco para registro revisado, não caminho pessoal.
Atribuição pública deve incluir links/condições exigidos, sem segredos ou notas privadas.

**Acesso interno ≠ exibição local autorizada ≠ artefato redistribuível ≠ dataset
publicável.** O export exige permissão de redistribuição mesmo para título; não
oferece bypass para copiar conteúdo allowed_internal. Para esse caso, revisar no
ambiente autorizado já existente, com referência exata. O ARIES não implementa UI
local nem controle de acesso. Um arquivo redistributable não autoriza publicação:
a publicação do dataset requer decisão própria. Nada é publicado nesta tarefa.
Manifestos com restricted/excluded podem ser inventário; uma rodada importável deve
selecionar apenas itens com leitura autorizada, em nova versão de manifesto.

## Anotações independentes e controle de qualidade

HumanAnnotation separa decisões individuais de LabeledExample (uma referência final
por snapshot usada pelo evaluator). Contrato human-annotation-v1:

- annotation_id único, example_id, PreparedReference e manifest_sha256;
- annotator_id pseudônimo, annotation_round inteiro positivo;
- status draft/submitted; decision labeled/needs_review; label, evidence, rationale;
- created_at com timezone, provenance human/synthetic, task/guide/protocol versions.

Códigos começam por letra ASCII, até 64 caracteres alfanuméricos/._-. Não usar
CPF, email, nome real nem informação pessoal em rationale. O validador recusa forma
incompatível, mas não comprova pseudonimização, competência ou participação humana.
A chave por rodada é (example_id, annotator_id); duplicata é erro, não atualização.
annotation_id também deve ser único. Uma revisão usa nova rodada/ID e novo arquivo,
conservando anteriores e a motivação no registro do estudo. Não existe overwrite
nem seleção automática de “última resposta”. Draft não completa a rodada.

O coordenador define explicitamente lista de revisores e seleção antes da entrega;
quantidade e pessoas continuam OQ-012. Para dupla anotação, mesma seleção, leitura
independente e submissão sem ver o colega. Subconjunto duplamente anotado deve ser
manifesto próprio versionado; não inferir faltas como abstenções. O import exige
produto completo exemplos×revisores na rodada solicitada. Identifica ausentes,
extras, duplicatas, versão divergente, erro de evidência e revisores não atribuídos.
`validate_annotations(..., require_complete=False)` permite diagnóstico de draft/
ausentes; CLI validate/import exige completude. Arquivos inválidos nunca são importados.

QA proposto antes de primeira anotação real: validar protocolo/guia com responsáveis;
conferir pacote cego e permissões; orientar revisão de negadores/hipóteses/tempo/setores;
verificar interpretação de offsets em exemplos sintéticos; definir alcance de dupla
anotação e revisão de qualidade. Ensaio sintético não valida ciência. Acompanhar
missing/needs_review e justificativas, sem pressionar revisor a escolher rótulo.

## Adjudicação e agreement

Diagnóstico por item: missing_annotation, single_annotation, agreement, disagreement
ou needs_review. É comparação nominal para encaminhamento, **sem cálculo agregado
de agreement e sem conversão automática em gold**. Mesmo acordo exige aceitação
humana registrada no artefato de adjudicação; voto majoritário não é regra de ouro.
Adjudicador resolve discordância/incerteza ou mantém needs_review. Papel, competência
e possível acumulação com revisor precisam de decisão humana, não inferidos pelo código.

Adjudication/adjudication-v1 guarda ID, exemplo/ref/manifesto, hashes das anotações
integrais (incluem annotation_id), adjudicator_id pseudônimo, decisão/label/evidência,
justificativa obrigatória, instante e versões/procedência. O validador exige todos
os originais daquela rodada, referência coincidente e data posterior às anotações.
Originais permanecem separados e são incorporados integralmente no bundle congelado.
Nenhum algoritmo escolhe label, remove discordância ou substitui evidência anterior.

**Agreement = NOT CALCULATED.** Futuramente, com anotação humana independente e
população definida, reportar percent agreement (acordos/pares elegíveis, com
cobertura, ausentes e needs_review explícitos) e Cohen's kappa quando houver dois
revisores/classes compatíveis. Definir antecipadamente tratamento de abstenções,
design amostral e denominadores; não calcular só após adjudicação, que ocultaria
conflitos. Kappa não é verdade clínica; alternativas para outro desenho seguem OPEN.
Esta entrega documenta a capacidade futura, não implementa estimador estatístico.

## Ciclos e congelamento

```text
candidate → annotated (submissões completas) → adjudicated (aceitação humana)
          → frozen/versioned → grupos conhecidos verificados → splits
          → metas pré-declaradas + demais aprovações → elegível ao experimento futuro
```

CandidateManifest permanece snapshot candidate; o estado posterior é demonstrado
pelas anotações/adjudicações/bundle, sem editar status retroativamente. Mudanças de
membership, referência, guia, protocolo, governança ou plano geram nova versão de
manifesto. SHA-256 cobre todos os campos em JSON canônico; ordem também faz parte
do snapshot. Preservar todos os artefatos e PreparedDocuments originais.

freeze_corpus exige submissões completas, adjudicação válida/resolvida de todos os
itens, nova corpus_version e frozen_at explícito posterior às decisões. Não exclui
needs_review silenciosamente: definir exclusão justificada em nova seleção antes
da rodada/congelamento. Bundle frozen-annotation-corpus-v1 incorpora manifesto,
revisores/rodada, originais e adjudicações, com corpus_sha256. Leitura revalida hashes,
vínculos e condições. Não é aprovação científica nem cria gold ou split automaticamente.
Fixtures podem exercitar esse código, sempre provenance=synthetic.

write_artifact cria exclusivamente arquivo novo, com permissão local 0600 e limite
1 MiB, nunca overwrite/replay silencioso. Destino existente, inclusive symlink, falha;
correção requer nova versão/arquivo. Falha de disco pode deixar arquivo parcial para
inspeção, inválido até nova exportação em outro caminho. Fingerprints detectam alteração,
não são assinatura/autorização nem impedem adulteração intencional com todos os hashes
recalculados. Não existe registro global que impeça o operador de reutilizar token
em outro diretório; versionar, revisar e preservar o histórico é obrigação operacional.

**Primeira anotação humana real válida (inclusive draft/needs_review) congela
semanticamente guia e protocolo utilizados.** O próprio arquivo de anotação, seu
hash e created_at são evidência de primeiro uso; preservar também o registro/commit
correspondente. Não criar frozen_at fictício para guia/protocolo. O software não
atesta que uma pessoa anotou e não altera Markdown automaticamente. Fixtures synthetic
não acionam essa política. Mudança semântica posterior exige guia/protocolo novo e
migração/reanotação explícita; editorial exige justificativa e histórico sem mudar
rótulos. Versões desconhecidas são recusadas pelo loader até suporte explícito.
O ciclo preserva o primeiro uso mesmo se prematuro, sem inventar validação científica.

## Grupos e splits futuros

Registrar group_id quando relação for conhecida; null significa desconhecida, não
independência comprovada. Antes de split, revisar famílias de mesma identidade/todas
as versões, corpos duplicados exatos não vazios e vínculos conhecidos de publicação/
evento. Conectar relações transitivas num mesmo grupo; nunca criar eventos por
similaridade para preencher grupos. O corpus mantém documentos separados.

O validator Corpus de ADR-021 recusa identidade, corpo exato ou leakage_group_id
atravessando splits. Não detecta relação semântica desconhecida, cópia parcial ou
evento não informado. Curadoria humana dos grupos continua necessária. Nenhum
split científico é criado aqui, nem conversão automática do bundle em Corpus avaliado.

Só atribuir train/validation/test após anotação, adjudicação e membership congelado,
com grupos conhecidos definidos. Registrar split_version, política/configuração,
seed quando houver sorteio, algoritmo/versão e atribuição completa por grupo. Conferir
sobreposição e relatar distribuição de classe, fonte e idioma por partição.
Train/validation servem a desenvolvimento; preservar test para avaliação final
pré-declarada, sem tuning repetido. Anotadores não veem a partição.

Split temporal (passado→futuro) é alternativa OQ-007/011 para vigilância, não decisão
adotada: definir qual data de disponibilidade e tratamento dos desconhecidos/grupos
cruzando corte; não substituir publicação por coleta/evento. Proporções/seed final TBD.

## Metas pré-experimento e identidade de avaliação

Estrutura documental **proposta**, ainda sem meta ou aprovação. Cada registro futuro
exige estes campos; null significa TBD, não zero ou aceitação:

```json
{
  "metric": "recall_including_abstentions:relevant",
  "target": null,
  "justification": null,
  "approved_by": null,
  "date": null,
  "protocol_version": "relevance-evaluation-v2"
}
```

metric identifica métrica/população; target deverá incluir operador, valor e unidade;
justification fundamenta escolha/custo; approved_by é código do responsável;
date é data real da decisão anterior ao teste final. Registrar conforme decisão
recall, precision, coverage, abstention máxima e tolerância/custo de falsos negativos.
Não presumir que todas serão metas obrigatórias nem escolher valores. OQ-014 OPEN.

Artefato de avaliação preserva task_version, label_guide_version, evaluation_version
(equivalente a evaluation_protocol_version), classifier_version, configuration_version
(equivalente a classifier_configuration_version), corpus_version e split_version.
Sem campos duplicados. O report v2 ganhou somente split_version opcional; null marca
partição não versionada/inexistente em verificações antigas de engenharia e **não
satisfaz reprodução científica**. corpus_sha256 cobre a atribuição presente no Corpus.
O registro futuro do estudo deve ligar esse Corpus ao bundle anotado congelado,
ao protocolo/guia congelados, grupos, configuração de split e metas aprovadas.

Não executar benchmark científico até existir corpus humano permitido/adjudicado,
validação da tarefa, guia/protocolo semanticamente congelados, corpus congelado,
grupos/splits e metas anteriores ao teste. O evaluator é primitiva de engenharia;
completude técnica não verifica todos esses gates nem aprova um estudo. Métricas de
relevance-evaluation-v2, FN/abstenções, null/macro B e erros→incomplete permanecem iguais.

## Checkpoint humano

**Ready for Human Annotation? NO**, até registrar:

1. OQ-008: validar taxonomia, critérios de evidência e fronteira AMR/One Health,
   incluindo One Health sem AMR e demais casos limítrofes.
2. OQ-011: idiomas, competência linguística, temas, fontes e janela do piloto.
3. OQ-007: desenho amostral/N justificado, negativos/difíceis, alcance da dupla
   anotação e protocolo aceito para uso; não há candidato científico selecionado.
4. OQ-012: responsáveis científicos, revisores e adjudicador, pseudônimos e processo
   de revisão. Consentimento/processo institucional, **se aplicável**, permanece TBD;
   não há exigência ética específica ou aprovação institucional presumida.
5. OQ-021: direitos por item, acesso de revisores, retenção, atribuição e condições
   para pacotes; redistribuição desconhecida não habilita copiar texto.

Antes do experimento, também OQ-007 (grupos/splits congelados) e OQ-014 (metas/custo
de FN e responsável). Metas não são bloqueio técnico para escrever anotações, mas
precisam preceder teste final. P4-01 PARTIALLY IMPLEMENTED; P4-01B engineering
infrastructure IMPLEMENTED; scientific annotation PENDING. Próxima ação: decisões
humanas acima e curadoria permitida, depois anotação; modelo/P5 não iniciados.
