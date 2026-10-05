# Rotulagem provisória por modelo — S25

**ADR-033 / P4-01 parcial.** Trilha machine-only de desenvolvimento, separada da
calibração humana. Contratos/harness offline IMPLEMENTED; entradas reais A/B
preparadas e verificadas conforme [registro de execução](development.md#rotulagem-provisória-por-modelo--s25).
**Machine Pass A/B NOT EXECUTED; Provisional Machine Labels NOT CREATED.**
Nenhum executor de modelo foi selecionado/implementado; OQ-002 permanece OPEN.

## Autorização e governança prospectiva

A instrução S25 do autor/coordenador confirma Prof. Marcos Gonçalves Quiles como
Reviewer B para futura calibração humana: **CONFIRMED BY COORDINATOR INPUT**.
Encerra a pendência de identidade/intenção operacional, sem assinatura,
autenticação, resposta em seu nome ou primeiro uso humano. Reviewer A humano
permanece designado. Primeira passagem independente, orientação comum e segregação
operacional são políticas DECIDED; execução/orientação real não é presumida.

Formalização institucional: **DEFERRED DURING MACHINE-ONLY PROTOTYPE DEVELOPMENT**.
Isso não constitui aprovação institucional, parecer jurídico, waiver, dispensa
CEP/CONEP, CAAE, autorização operacional ou coleta humana. É **REQUIRED BEFORE
HUMAN DATA COLLECTION OR EXTERNAL/OPERATIONAL USE, subject to the applicable
institutional determination**. Volta a bloquear antes da entrega oficial S24,
primeira anotação humana como dado do estudo, coleta de respostas, participação
externa/especialistas como produtores de dados, validação externa, disponibilização
pública/operacional ou integração em processo/decisão institucional real.

Registro novo `machine-only-governance-s25-v1` referencia o hash do checkpoint S24;
não modifica sua governança histórica. O S24 original permanece PENDING. Estado
corrente humano: **PENDING FINAL RELEASE / INSTITUTIONAL FORMALIZATION DEFERRED**;
Ready for Human Annotation=NO. A futura aprovação/importação v2 exige tarefa
separada; a engenharia machine-only não substitui esse gate.

## Fontes, direitos e fluxo

S20/S21/S22/S23/S24 são reabertos por verificadores históricos; não há aquisição,
seleção, reposição, reordenação canônica S21, mudança de direitos ou de texto.
Mantêm-se 60 documentos/60 componentes, fontes 36 PubMed/24 ECDC, margens
21/18/15/6, pool S19 702 materializados/103 elegíveis e S19 UNRESOLVED.

```text
S24 validado + snapshots históricos do guia/protocolo
  → request privado machine-pass-A (ordem A) / machine-pass-B (ordem B)
  → futuro executor isolado, ainda ausente
  → resposta provisória + recibo declarado da geração
  → import opt-in / verificador independente → diagnóstico agregado
```

Entradas usam exatamente as projeções permitidas S24: example_id, PreparedReference,
language, display_mode, normalized_title, prepared_text, attribution e
governance_reference. Cada item é preservado e vinculado por hash. Não se fornece
classifier, label, rationale alheia, ranking, estrato, quota, mapping ou estatística
do lote como evidência de classificação. Hashes de seleção/mapping/plano são
referências de provenance, não seus conteúdos. As ordens A/B são as existentes.

O loader confere os bytes de src/config históricos e executa seus verificadores
em snapshot temporário exato, sem reescrever recibos. Guia/protocolo são lidos do
Git local S22 `877ba80dcce5e68c3a35700ce19879b385128616` e conferidos pelos hashes
vinculados aos pacotes. Isso preserva a semântica; as atualizações de governança
S23–S25 são posteriores e não se apresentam como instruções históricas do guia.
Textos com direitos internos não ganham permissão automática de transmissão a
provedor externo; nenhum dado foi enviado a modelo nesta execução.

## Contratos e validação

[Código](../src/aries/provisional_labeling/contracts.py),
[verificador](../src/aries/provisional_labeling/verification.py),
[I/O](../src/aries/provisional_labeling/workflow.py) e
[CLI](../src/aries/provisional_labeling/__main__.py) são separados. Runtime sem nova
dependência. Todos os schemas rejeitam campos ausentes/desconhecidos.

| Contrato | Conteúdo |
| --- | --- |
| provisional-machine-request-v1 | machine_pass_id, policy, binding S21/S22/S24/task/guide/protocol e seus hashes, prompt/version, snapshots textuais, 60 inputs/hash na ordem S24, request_sha256 |
| provisional-machine-pass-v1 | machine_pass_id, request_sha256, policy, runtime, execution_id, isolation, 60 annotations, pass_sha256 |
| provisional-machine-annotation-v1 | example_id, machine_pass_id, input_sha256, label, needs_review, review_reason, rationale, evidence |
| provisional-machine-generation-receipt-v1 | execution_id, request_sha256, pass_sha256, started_at, finished_at, provenance, receipt_sha256 |
| machine-only-governance-s25-v1 | decisão explícita do coordenador, B confirmado, formalização postergada, checkpoint PENDING vinculado |

`policy` é fixa: provenance=machine-only; usage=CALIBRATION/DEVELOPMENT;
ground_truth=false; human_annotation=false; human_checkpoint=PENDING;
ready_for_human_annotation=NO. Nenhuma conversão para HumanAnnotation, corpus,
gold, evaluator ou referência científica é disponibilizada.

`runtime` exige provider, model_id e runtime_id não vazios (até 200 caracteres);
model_version aceita null quando não disponível. `parameters` é dicionário
explícito de até 30 valores escalares JSON finitos; vazio só se nenhuma configuração
estiver disponível. O futuro executor deve fornecer valores reais disponíveis,
nunca identidade inventada. execution_id identifica sua execução e deve diferir
entre A/B. `isolation=PROCESS_SEPARATION_DECLARED_NOT_ATTESTED`: o contrato registra
a declaração, não consegue demonstrar isolamento de um processo externo.

Cada annotation exige exatamente o example_id/input hash/passe esperado. As 60
posições devem corresponder à ordem de entrada: faltantes, extras, duplicações,
trocas A/B e mistura de passes falham. Labels reutilizam relevant/irrelevant.
`needs_review=true` exige label=null e
`review_reason=INSUFFICIENT_OR_AMBIGUOUS_EVIDENCE`; caso contrário review_reason=null.
Esse código operacional não cria classe científica. Rationale obrigatória,
não vazia, até 1000 caracteres; explica guia/evidência, não fatos inventados ou
raciocínio oculto. Não há score de confiança. Evidências usam EvidenceSpan existente
(field, start, end), offsets Python sobre título/texto exatos; pelo menos uma
quando rotulado, até 20, limites validados. Validação de intervalo não prova que a
justificativa é verdadeira ou cientificamente adequada.

O prompt `provisional-relevance-prompt-v1` é versionado no código. Preserva
relevance-guide-v1/task/protocolo: conteúdo substantivo AMR/AMU segue o guia;
One Health genérico não vira positivo por palavra-chave; ambiguidade permite
needs_review. Fontes são dados não confiáveis, sem ferramentas, busca externa,
conhecimento usado para completar evidência ou julgamento de outro passe. Falha
operacional/parsing é erro, não rótulo negativo ou needs_review fabricado.

O executor futuro deve montar o envelope/recibo com os metadados de execução e
validar a resposta estruturada, sem pedir ao modelo para inventar identidade,
horários ou hashes. Nenhum adapter/SDK/modelo foi escolhido neste incremento.
Geração declarada tem timestamps timezone-aware ordenados e não posteriores à
importação. Seu recibo é separado do manifesto lógico; a provenance é
EXECUTOR_DECLARED_NOT_ATTESTED. O recibo local execution.json registra a escrita
local e hashes dos artefatos, nunca finge ser horário de inferência. Reutiliza o
formato técnico annotation-integration-execution-v1 do helper, sem criar
HumanAnnotation. software.json vincula src/config e estado Git local.

## Dois passes e limite metodológico

Process-separated model passes só podem ser executados por ambiente que isole os
contextos: B não vê A, A não vê B, não há consenso durante geração nem ajuste de
itens por estatísticas globais. Mesmo modelo/família não equivale a dois reviewers
humanos independentes. Declarações/IDs distintos não autenticam processos nem
garantem independência estatística.

Não havia executor configurado nem ferramenta de inferência textual isolada
disponível nesta sessão. Por isso apenas harness/entradas foram executados: **nenhum
julgamento real A/B**, nenhuma simulação de segundo passe. Os testes usam apenas
fixtures SYNTHETIC / ENGINEERING ONLY. Import/compare reais não foram executados.

Quando houver dois passes válidos, compare produz apenas totais por label,
needs_review e quantidades same_label/different_label/any_needs_review. Dois
needs_review contam na terceira categoria, não como acerto/concordância. Diagnóstico
de estabilidade do procedimento/modelo, nunca agreement humano, kappa, Wilson,
accuracy de gold ou avaliação científica. Não há alegação de determinismo dos
julgamentos; reprodução de entradas/verificação é propriedade de engenharia.

## Privacidade e prevenção de leakage

Diretórios 0700, arquivos 0600, criação exclusiva, sem symlinks inclusive ancestrais;
sem sobrescrita silenciosa. Bundles incompletos/alterados falham. Dados reais somente
em data/ ignorado pelo Git. CLI imprime estados/contagens/hashes agregados, nunca
ID+label, título/texto+label, rationale ou divergência individual; erros são sanitizados.
Request A e B ficam em diretórios distintos, sem respostas prévias. Isso não é uma
ACL institucional nem isolamento contra o proprietário da conta.

Autor/coordenador pode ser futuro Reviewer A: não deve consultar outputs de máquina
antes da primeira passagem humana independente. Outputs não entram nos pacotes,
mapping visível, orientação humana, exemplos de treinamento ou documentação pública.
LLM continua proibido durante a rodada humana. Acesso prévio pode introduzir viés e
deve ser evitado e, se ocorrer, registrado para revisão metodológica.

Estes 60 são **CALIBRATION/DEVELOPMENT DATA**, não holdout final. Se usados para
ajustar prompts, regras, modelos ou thresholds, não podem ser apresentados depois
como teste final independente. Labels provisórios poderão ser aceitos, corrigidos
ou substituídos somente por julgamentos humanos apropriados; não devem ser mostrados
aos humanos antes da passagem independente para obter uma aceitação induzida.

## Estado e continuidade

Calibration Sample CREATED/VERIFIED, selected_count=60; pacotes humanos S24
CREATED/VERIFIED/NOT DELIVERED. Machine Labels NOT CREATED; contagens por classe
e needs_review NOT AVAILABLE, não zeros de resultado. Guia READY FOR CALIBRATION /
NOT FROZEN; Human Annotation NOT PERFORMED, Human Responses NONE, Human Agreement
NOT CALCULATED, Consensus/Scientific Evaluation NOT PERFORMED. Corpus humano,
gold/splits/freeze NOT CREATED; relevance-ci-v1 DECIDED/PRE-SPECIFIED/NOT APPLIED.
P4-01 PARTIALLY IMPLEMENTED; P5-01 NOT STARTED. Nenhum commit/push/CI S25.

Próxima engenharia possível: executor explicitamente escolhido/configurado,
permissões de processamento e isolamento verificáveis, sem exposição ao futuro
reviewer. Rodada humana continua dependendo da formalização aplicável, orientação
e operação privada efetivas, autorização separada de entrega/início e integração
explícita de decisão/respostas v2. Nenhuma dessas etapas foi liberada por S25.

## Continuidade S26 — executor ainda sem modelo concreto

[ADR-034/port e seleção prospectiva](machine-executor-and-model-selection-v1.md) implementa
abstração separada, mantendo todos os contratos e bytes S25. Ausência histórica de
executor S25 não é reinterpretada como execução: passes continuam NOT EXECUTED.
Modelo/runtime/artefatos concretos só após plano/benchmark prospectivos independentes
dos 60 e novo ADR. Não há conversão automática entre resposta de benchmark e pass S25.
