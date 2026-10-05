# Executor local e seleção prospectiva — S26

**ADR-034.** Machine Executor Architecture IMPLEMENTED / VERIFIED LOCALLY no alcance
contratual e sintético. Model Selection Procedure PRE-SPECIFIED / FROZEN BEFORE REAL
BENCHMARK. Backend/modelo concretos NOT SELECTED; benchmark real NOT EXECUTED.
OQ-002 PARTIALLY RESOLVED: política decidida, modelo/runtime/artefato ainda abertos.
Resultados e comandos efetivamente executados em [development](development.md#executor-local-e-seleção-prospectiva--s26).

## Fronteiras e alcance

[MachineExecutor](../src/aries/machine_executor/executor.py) é Protocol próprio com
`describe`, `preflight`, `infer`. MachineInferenceRequest transporta input exato,
hash, prompt, parâmetros e binding da execução; RawMachineResponse preserva saída
bruta e proveniência. Não importa SDK, provider, família ou framework. Nenhum adapter
concreto foi implementado; FixtureExecutor existe **somente nos testes**, identificado
SYNTHETIC / ENGINEERING ONLY / CANNOT PROCESS REAL S21 DATA.

Fluxo futuro: input/prompt → executor → resposta bruta/proveniência →
[validação/import S25](provisional-machine-labeling-v1.md) → anotação provisória.
Não há conversão para HumanAnnotation. Label e EvidenceSpan existentes são reutilizados;
CandidateManifest, bancos ARIE/1/ARIP/1, evaluator v2 e guia permanecem intactos.
O driver `execute_synthetic` aceita somente os 20 inputs canônicos e descriptor
synthetic_only=true; recusa modo real, candidato real e input diferente antes de infer.
Ele verifica descriptor/preflight/binding/configuração e proveniência recebida.
Nenhuma CLI executa inferência, instala runtime ou baixa artefatos.

## Política local e direitos

Política executável única `LOCAL_POLICY`:
LOCAL_SELF_HOSTED; local_only=true; NETWORK_DURING_INFERENCE=DENIED;
REMOTE_CONTENT_TRANSMISSION=DENIED; CLOUD_FALLBACK=DENIED;
HUMAN_VISIBILITY=DENIED; DEVELOPMENT_ONLY; ground_truth=false.
Executor ausente → EXECUTOR_UNAVAILABLE / NOT_EXECUTED; não existe caminho de fallback.
O processo local sozinho não atesta privacidade: evidências do bloqueio de rede e do
isolamento precisam ser verificadas no futuro provisionamento. Hash de declaração
não prova a implantação de sandbox/firewall. S26 não fornece esse adapter/sandbox.
Aquisição autorizada de pesos é etapa separada da inferência com rede bloqueada.

`check_real_rights` reabre o contrato S25 e chama o gate S22 de permissões por
artefato, sem inferir direitos pelo nome da fonte. Storage/internal_display e
annotation_display desconhecidos ou negados impedem a execução futura; o executor
não pode conceder direitos nem autorização de rodada. O scope de processamento deve
ser confirmado nas evidências existentes antes do adapter real. Passar nesse helper
não autoriza inferir: o driver S26 continua recusando todos os dados reais.

## Descriptor e configuração

`machine-executor-descriptor-v1` em [contracts.py](../src/aries/machine_executor/contracts.py):

| Grupo | Identidade/semântica |
| --- | --- |
| backend | kind, name, version e digest do artefato/runtime; nome não basta |
| model | family nullable, name, revision, artifact/origem, SHA-256 e size_bytes |
| tokenizer | IDENTIFIED com nome/revisão/digest, ou NOT_APPLICABLE com campos null |
| license | identifier, reference, evidence_sha256; declaração não é parecer jurídico |
| policy / endpoint_class | política exata; IN_PROCESS/LOCAL_PROCESS/LOOPBACK/PRIVATE_SELF_HOSTED |
| context / structured output | janela positiva; NATIVE/VALIDATED_JSON/NONE |
| capabilities | SUPPORTED/UNSUPPORTED/NOT_APPLICABLE para cada categoria |
| runtime_requirements | RAM/VRAM/disco observados ou null desconhecido, notas explícitas |
| provenance_capabilities | parâmetros efetivos, isolamento, rede e identidade do runtime |
| synthetic_only | bool obrigatório; não promove fixtures a candidato real |

Configuração exige todas as categorias: temperature, top_p, top_k, seed,
max_output_tokens, context_tokens, reasoning, stop, grammar, batch, quantization,
precision, device, threads e gpu_layers. Sem suporte/aplicabilidade → null;
SUPPORTED exige valor explícito válido, não default silencioso. backend_options e
model_options guardam extras JSON finitos, participando integralmente do fingerprint.
Não são kwargs arbitrários no core. O adapter futuro deve comprovar que os valores
foram efetivamente aplicados; sem isso G8 falha.

`descriptor_sha256` cobre o descriptor completo, exceto o próprio hash.
`candidate_id = SHA256({descriptor, configuration})` canônico. Origem e evidências de
gates integram o plano congelado. Alterar peso/revisão/runtime/quantização/configuração
altera identidade; não reutilizar resultados de outra configuração.

## Hard gates prospectivos

Todos exigem PASS com razão e hash de evidência; UNKNOWN equivale a inelegível.
Nenhum score compensa uma falha. Validação estrutural de descriptor não significa
runtime testado ou evidência autenticada.

| Gate | Exigência |
| --- | --- |
| G1 | Execução local/self-hosted |
| G2 | Sem transmissão do conteúdo a terceiros |
| G3 | Sem fallback remoto |
| G4 | Termos permitem uso acadêmico interno pretendido |
| G5 | Artefato e runtime fixáveis por revisão/digest |
| G6 | Contexto comporta input autorizado, sem truncamento silencioso |
| G7 | Saída estruturada validável |
| G8 | Parâmetros efetivos registráveis |
| G9 | Processo isolado/stateless |
| G10 | Rede bloqueável após provisionamento |
| G11 | Nenhuma exposição ao fluxo humano |
| G12 | Proveniência mínima coletável |

Gates G7/8/9/10/12 também são confrontados com capabilities declaradas. Candidatos
inelegíveis permanecem registrados no plano com motivos, mas não podem ter runs.
G4/G6 e controles operacionais exigem evidências concretas antes do benchmark real;
S26 não certifica licenças, contextos ou runtimes que ainda não foram escolhidos.

## Preflight

`machine-executor-preflight-v1`: OS/arquitetura/CPU, identificador de host por hash,
RAM/disco disponíveis, GPUs e VRAM quando verificáveis, versão runtime, carregamento,
contexto, smoke sintético, conformance, tempo, memória, hash de saída/erro e limitações.
Estados NOT_TESTED, AVAILABLE, AVAILABLE_WITH_LIMITATIONS, UNAVAILABLE e INCOMPLETE.
AVAILABLE exige carga/smoke/conformance positivos e medições; limitations distingue
AVAILABLE_WITH_LIMITATIONS. Falta de GPU não significa baixa qualidade semântica.

Inventário stdlib não instala ferramenta nem consulta fornecedor: GPU/VRAM não
sondadas ficam null, nunca zero inventado. VRAM=0 só pode ser medida/declarada
explicitamente como nenhuma alocação em execução CPU. CLI atual reporta UNAVAILABLE
porque não há adapter. Hardware completo está na API/artefato privado; stdout agregado.

## Freeze prospectivo em dois níveis

1. **Procedimento agora:** gates, benchmark, prompt/schema, métricas, ordem,
   seeds/repetições e política de falhas fixados em código/config e ADR-034.
2. **Plano executável antes de observar resultados reais:** preencher conjunto de
   candidatos, origens, descriptors/configurações/evidências, hardware alvo,
   commit/snapshot do executor. `create-plan` cria bundle privado exclusivo.

O registro S26 sem candidatos tem status **PRE_SPECIFIED_NO_CANDIDATES**. Congela o
procedimento, não inventa um plano executável ou candidato testado. Um plano futuro
com candidatos recebe FROZEN_BEFORE_BENCHMARK. Nova escolha/revisão → nova plan_version,
novo diretório e novo hash; conservar a âncora externa anterior. Não reescrever após
benchmark. O sistema não possui registry global nem autenticação de cronologia.

`machine-model-selection-plan-v1` liga PROCEDURE/benchmark e hashes de prompt/schema/
guia/protocolo, candidatos ordenados por identidade, hardware, commit e code snapshot.
Recibo exclusivo separado registra instante e hashes de bytes. Verificador exige
`expected_plan_sha256` retido externamente: recomputar todos os hashes internos não
legitima uma alteração. Não obter a âncora de um plano suspeito durante verificação.
`verify-result` em disco exige freeze ≤ início ≤ fim ≤ recibo do resultado.
API pura verifica conteúdo; a prova cronológica adicional pertence ao bundle.

## Benchmark independente e limites do oráculo

[model-selection-benchmark-v1.json](../config/model-selection-benchmark-v1.json) contém
20 casos **SYNTHETIC / ENGINEERING ONLY**, sem IDs/textos/adaptações dos 60 reais.
Cada expected behavior aponta uma regra do [guia](classification-task-v1.md), cuja
versão e hash são conferidos. Não são gold humano nem julgamentos gerados por um
modelo candidato. A autoria dos exemplos sintéticos de software não constitui
validação científica ou anotação humana.

Casos: AMR claro, fora de domínio, AMU material versus medicamento incidental,
stewardship, genes, vigilância, outbreak com/sem AMR, animal, ambiente, One Health
genérico, insuficiência, ambiguidade, negação, instrução adversarial/keyword,
resistência mecânica, resistência sem sigla literal, distração de evidência e limite
da inferência de infecção. Os testes corrompem outputs para spans inválidos,
justificativa sem suporte, campos proibidos, leakage e parsing malformado.

Schema de resposta **de benchmark**, separado de S25: label/needs_review,
EvidenceSpan e rationale_rule. A justificativa é um código de regra controlado,
sem prose livre/chain-of-thought. O catálogo fornecido ao candidato tem regras,
nunca expected labels específicos. O oráculo finito compara região de evidência
pré-definida e regra esperada; uma paráfrase ou span alternativo pode ser penalizado
mesmo se defensável. Portanto mede conformidade/qualidade nesses exemplos, não
compreensão semântica universal. Extensão para rationale livre requer protocolo
prospectivo próprio antes dos resultados; não alterar S25 ou guia para favorecer modelo.

Expected outcomes nunca são inputs do executor: recebe apenas o input canônico,
prompt, configuração e binding. Sem fontes externas/adquiridas nesta sessão.

## Ranking exato e falhas

Pré-condições: plano/âncora válidos; todos os candidatos contabilizados; para os
que passam gates, exatamente casos × seeds × repetições, sem omissões/duplicações.
Denominador fixo: 20×3×2=120 tentativas com seed; 20×1×2=40 sem seed.
Seeds de desenho 11/29/47; dois replays por seed; são fatores de experimento,
não presets de amostragem para um modelo ainda inexistente.

1. Eliminar candidato com qualquer gate não PASS.
2. Exigir zero violações críticas: schema/campo extra, leakage declarado,
   evidência fora do input, proveniência, truncamento ou uso de rede.
3. Minimizar, nesta ordem: erros de label, needs_review, evidência dentro do input
   mas incompatível com a região canônica, rationale_rule sem suporte/contraditória.
4. Minimizar: divergências same-seed, cross-seed, malformed, falhas.
5. Minimizar: peak RAM, peak VRAM, média aritmética de latência, negativo do
   throughput (outputs/segundo), tamanho do artefato em bytes.
6. Menor candidate_id canônico desempata tudo o que restar igual.

Sem pesos. Same-seed conta pares distintos por caso/seed; cross-seed compara a
primeira repetição de cada seed adicional com a primeira seed, por caso. Se qualquer
candidato do plano não suporta seed, o critério cross-seed fica **desativado para
todo o ranking antes do benchmark**, mantendo diagnósticos separados. Replays sem
seed são identificados como tal; não fingem garantia de seed controlada.

Sem reparos/retries silenciosos. Erro operacional explícito ou custo RAM/VRAM ausente
exclui candidato; tentativa ausente/duplicada invalida o resultado inteiro e impede
seleção. Schema inválido já exclui na fase crítica; malformed/falhas ficam registrados
na posição pré-especificada, ainda que sejam zero nos candidatos remanescentes.
Null não vira custo zero. Latência e throughput por resposta completa são redundantes
neste workload serial, registrados por transparência; não são tokens/s presumidos.

Reordenação de candidatos/runs não muda resultado lógico: agregação usa schedule
canônico. Seleção sintética não autoriza passes reais nem cria decisão de modelo real.
Resultados privados versionados: runs + `machine-model-selection-result-v1` + software
+ receipt. JSON conserva limite local de 1 MiB por arquivo; workloads maiores exigem
I/O particionado/versionado em tarefa futura, antes de observar resultados.

## Proveniência e verificação independente

`machine-run-provenance-v1` liga plano, candidate_id, descriptor/config, benchmark,
prompt/schema/guia/protocolo (versões e hashes), commit e snapshot de código.
O descriptor referenciado preserva modelo/revisão/peso/tokenizer/licença/runtime;
a configuração preserva quantização/precision e demais parâmetros efetivos.
Inclui input hash, pass/seed/repetição, hardware completo/hash, OS/arquitetura,
início/fim com timezone, wall time, tokens nullable, RAM/VRAM, hashes raw/parsed,
status/erro e evidências de isolamento/rede. Campos humanos/CoT são recusados.

Proveniência real futura é EXECUTOR_DECLARED_NOT_ATTESTED; teste é
SYNTHETIC_ENGINEERING_ONLY. Hash comprova integridade relativa à âncora, não autoria,
causalidade, autenticidade operacional ou validade científica. Logs/CLI não imprimem
input, saída, rationale, IDs privados ou exceção bruta.

[verify_plan](../src/aries/machine_executor/selection.py) não chama create_plan.
[verify_result](../src/aries/machine_executor/verification.py) não chama select:
revalida plano/candidatos, gates, schedule, raw outputs/provenance, recompõe métricas,
confere conjunto e prova ordem lexicográfica par a par. Helpers contratuais de métricas
são compartilhados; não são duas implementações científicas independentes. Testes
usam resultados esperados externos e bloqueiam builders durante a reabertura.

## Determinismo e estado humano

REPRODUCIBLE_CONFIGURATION: mesmas identidades/configurações/proveniência.
SAME-HOST REPLAY: mesma identidade OS/arquitetura/CPU/GPU/host no plano.
CROSS-HOST REPLAY: diagnóstico separado, requer plano próprio; não misturar ranking.
MODEL OUTPUT STABILITY: propriedade observada, nunca garantia universal de bytes.
Recibo/pasta não mudam manifesto lógico; divergências de outputs não são ocultadas.
A/B machine passes não são reviewers; estabilidade não é correção nem agreement humano.

S24=PENDING, Ready for Human Annotation=NO. B continua CONFIRMED BY COORDINATOR INPUT;
isso não é assinatura/autenticação/primeiro uso. A preservado; independência/orientação/
segregação decididas, não declaradas realizadas. Formalização institucional DEFERRED
DURING MACHINE-ONLY PROTOTYPE DEVELOPMENT, sem waiver; bloqueadora antes de entrega/
coleta humana ou uso externo/operacional conforme determinação aplicável. LLM proibido
DURANTE anotação; outputs não visíveis antes da primeira passagem independente.

Passes A/B NOT EXECUTED; labels reais NOT CREATED; anotação/consenso/avaliação NOT
PERFORMED, agreement NOT CALCULATED; corpus humano/gold/splits/freeze NOT CREATED.
Guia READY FOR CALIBRATION / NOT FROZEN; Wilson NOT APPLIED, P4 parcial/P5 não iniciado,
S19 ECDC_CAPACITY_UNRESOLVED. Freeze do procedimento não é freeze do guia/corpus.

## Continuidade autorizável

S25 harness → S26 port/procedimento → provisionamento/preflight autorizado de candidatos
→ plano concreto congelado/ancorado → benchmark prospectivo → seleção determinística
→ novo ADR de backend/modelo/revisão vencedores → passes privados A/B dos 60 → labels
provisórios → diagnóstico de estabilidade. A numeração futura segue o roadmap;
não presume que todas as etapas pertençam ao mesmo incremento. Nenhuma delas é
executada automaticamente pela conclusão local S26 ou pelo futuro versionamento.
