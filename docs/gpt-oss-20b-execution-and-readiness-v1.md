# S29 — modelo inicial, execução e prontidão

**Decisão:** gpt-oss-20b = SELECTED AS INITIAL ARIES MODEL BY PROJECT DECISION.
**OQ-002: RESOLVED / DECIDED. Execution Environment: PENDING.**
Origem: instrução explícita do coordenador S29, 2026-10-07; [ADR-037](15-decisions.md#adr-037--seleção-do-gpt-oss-20b-como-modelo-inicial-e-política-de-execução).
Não é decisão atribuída ao TCC original nem resultado científico.

## Decisão e precedência histórica

Os candidatos pequenos avaliados sob o procedimento prospectivo S28 não
satisfizeram os critérios mínimos, produzindo **NO_ELIGIBLE_WINNER**. Diante desse
resultado e por decisão explícita do projeto, o gpt-oss-20b foi selecionado
prospectivamente como modelo inicial do ARIES. Ele não é o vencedor do benchmark
S28 e sua adoção não altera os resultados históricos daquele incremento.
A capacidade superior é pretendida; não foi demonstrada no ARIES. Não haverá nova
competição exploratória, repetição das 240 tentativas ou relaxamento pós-hoc.
A exigência histórica de um novo plano comparativo maior em S28 permanece como
registro daquele momento; a tarefa S29 a substitui prospectivamente por decisão
do projeto e validação técnica do único modelo escolhido.

## Estado efetivo local

| Controle | Estado S29 |
|---|---|
| Modelo inicial / OQ-002 | gpt-oss-20b / RESOLVED, DECIDED |
| S28 | NO_ELIGIBLE_WINNER; winner=null; gpt-oss não participou |
| Identidade esperada do artefato | PINNED; metadados consultados; pesos completos NOT PROVISIONED / NOT VERIFIED |
| Runtime | llama.cpp b11429 CPU SELECTED; binários históricos verificados; execução gpt-oss NOT VERIFIED |
| Capacidade local | BLOCKED_CAPACITY antes de carregar pesos |
| Preflight real de geração | NOT EXECUTED; nenhum carregamento forçado |
| VM privada | Necessária para continuar neste estado; referência/provider/região não fornecidos; NOT PROVISIONED |
| Ambiente efetivo | PENDING; nenhum endpoint externo usado |
| Configuração | Perfil prospectivo fixado em código; NOT EXECUTION VALIDATED |
| Context gate dos 60 | NOT EXECUTED; sem tokenizer de artefato integralmente verificado |
| Binding/âncora para A/B | NOT CREATED; gates anteriores pendentes |
| Passes A/B / labels reais | NOT EXECUTED / NOT CREATED |

O encerramento é o **fail-safe autorizado**, não uma declaração de prontidão.
O gate de capacidade foi executado; isso não equivale a preflight de geração PASS.
Não foi necessário tentar alocar pesos para constatar a falta de margem.

## Artefato e fontes primárias

A identidade pública está em [initial-model-v1.json](../config/initial-model-v1.json):

- Origem do modelo: [openai/gpt-oss-20b](https://huggingface.co/openai/gpt-oss-20b),
  revisão consultada `6cee5e81ee83917806bbde320786a8fb61efebee`, Apache-2.0.
- Distribuição escolhida: [ggml-org/gpt-oss-20b-GGUF](https://huggingface.co/ggml-org/gpt-oss-20b-GGUF/tree/ef9b12f2ff56c69cf32153a02784e7a3c88bf524),
  revisão `ef9b12f2ff56c69cf32153a02784e7a3c88bf524`, arquivo
  `gpt-oss-20b-MXFP4.gguf`, **12.109.566.624 bytes**, SHA-256 esperado
  `27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901`.
- GGUF v3, MXFP4 nos pesos MoE, tipos mistos nas demais matrizes.
  **Conversão do publicador ggml-org, não GGUF oficial da OpenAI.** O README aponta
  [ggml-org/convert](https://github.com/ggml-org/convert); versão exata da ferramenta
  e commit original convertido não são informados: UNKNOWN/null. Não se atribui a
  revisão oficial consultada como revisão comprovadamente usada na conversão.
- Motivo: distribuição do mantenedor do runtime, rastreável por digest, sem conversão
  local nem dependência Python adicional. A lacuna de proveniência da conversão
  permanece explícita; não pode desaparecer em um futuro binding.
- Somente metadados e um range público de 32 MiB foram baixados para conferir
  tokenizer/template; esse fragmento **não é um modelo provisionado nem prova do
  digest integral**. Evidência privada preserva os bytes recebidos.

O cabeçalho observado identifica `gpt2 / gpt-4o`, contexto do modelo 131072 e tokens
Harmony `<|start|>`, `<|end|>`, `<|message|>`, `<|channel|>`, `<|return|>`.
O tokenizer será exclusivamente o embutido no GGUF de digest integral conferido.
Não substituir por tokenizer externo ou estimativa por caracteres. O hash do
chat template observado consta no perfil; não se executa Jinja nem data dinâmica.
O renderer explícito usa os delimitadores desse artefato, uma mensagem de sistema
com `Reasoning: medium`, developer com tarefa e user com JSON do item/schema.
JSON escapa `<` no conteúdo não confiável, preservando exatamente os valores
após decoding e impedindo injeção de delimitadores de controle.
Referência conceitual: [Harmony oficial](https://developers.openai.com/cookbook/articles/openai-harmony).

## Runtime e configuração prospectiva

Reutiliza **llama.cpp b11429**, commit
`d81235049384534c167caea52b85a694f6103d14`, MIT, árvore SHA-256
`9c4cc8eeaf5828fabc5e0a57be56bd6f09488016bb387103c7caecd995ebfd60`.
Nenhuma instalação/atualização do runtime histórico. O
[código fixado do tokenizer](https://github.com/ggml-org/llama.cpp/blob/d81235049384534c167caea52b85a694f6103d14/tools/tokenize/tokenize.cpp)
usa `vocab_only`; a
[implementação de vocabulário](https://github.com/ggml-org/llama.cpp/blob/d81235049384534c167caea52b85a694f6103d14/src/llama-vocab.cpp)
reconhece os delimitadores Harmony observados. Isso sustenta a escolha técnica,
mas não substitui o preflight real do gpt-oss.

Perfil em `aries.initial_model.control.configuration()`:

| Parâmetro | Valor prospectivo |
|---|---|
| Contexto efetivo / reserva de saída | 32768 / 4096 tokens; reserva inclui reasoning e final |
| Reasoning | medium por system header; orçamento separado UNSUPPORTED |
| temperature / top_p / top_k | 0.2 / 0.9 / 40 |
| Seed | 11; nenhum par de seeds A/B congelado enquanto não houver binding |
| CPU threads / batch threads | 8 / 8 |
| GPU/offload | 0 camadas; CPU; VRAM UNKNOWN/null |
| batch / ubatch / KV | 512 / 512 / f16 K e V |
| samplers / min_p / repeat penalty | top_k;top_p;temperature / 0 / 1 |
| Timeout / retries | 1800 segundos / 0 |
| Structured output | VALIDATED_JSON_FINAL_ONLY_NO_REPAIR |
| Gramática nativa no adapter | UNSUPPORTED; não impor JSON no canal analysis |
| Renderização | Harmony explícito; completion sem conversation/Jinja; special tokens visíveis ao parser |
| Escape/context shift/warmup | desativados; nenhum truncamento |
| Rede/fallback | offline + namespace sem rede; nenhuma API de inferência |

Todo parâmetro adicional ou diferente é rejeitado, inclusive bool no lugar de int.
Mudança exige nova versão prospectiva e teste; seed não promete determinismo de
inferência entre máquinas. Byte-identidade refere-se aos manifestos de controle.

## Host, capacidade e VM

Inventário privado em 2026-10-07T18:45:06.777743+00:00: Ubuntu 24.04.5 LTS,
Python 3.12.3, Intel Core Ultra 9 185H, 16 cores/22 CPUs lógicas, x86_64;
RAM física **16.090.456.064 bytes**, disponível **8.108.929.024 bytes**;
disco livre **49.005.391.872 bytes**. Intel PCI 8086:7d55/i915; API de aceleração
não testada, VRAM desconhecida. Swap não conta como RAM disponível para o gate.
Limites cgroup não observáveis permanecem UNKNOWN; não presumir limite ilimitado.

Gate conservador: tamanho integral do artefato + **8 GiB** de reserva de engenharia
para contexto/buffers/host = **20.699.501.216 bytes** disponíveis. Não é uma previsão
medida de RSS nem requisito universal do modelo. Mesmo apenas os pesos superam a
RAM disponível observada. Um futuro PASS de capacidade ainda exige medição real.

Nenhuma VM foi criada: faltam referência de acesso/conta controlada, provider e
região. Não houve busca de credenciais nem escolha arbitrária de provedor.
Perfil inicial sugerido para provisionamento posterior: Linux x86_64, CPU e RAM
com folga acima desse piso (por exemplo 32 GiB físicos, sujeitos a inventário e
preflight), disco privado suficiente; isso **não é uma especificação implantada**.
Não reabrir OQ-002 por insuficiência de hardware.

A política S29 permite executar o processo **dentro** de VM privada controlada
pelo projeto; não implementa cliente SSH/cloud ou fallback automático. IaaS envolve
terceiro e deve registrar provider, região, máquina, imagem, CPU/RAM/GPU, discos,
drivers, software e política de retenção no dossiê privado. Exigir transporte
cifrado, autenticação, firewall, ausência de endpoint público, storage privado,
logs mínimos e egress negado durante inferência. Os campos identificadores de
acesso e segredos nunca entram no Git. Após transferência controlada/verificada
dos resultados, remover temporários e destruir recursos conforme decisão do projeto;
nenhuma limpeza de evidência histórica é automática.

## Adapter, privacidade e contratos

`aries.initial_model.executor.GptOssExecutor` implementa os métodos do
port **MachineExecutor**, sem editar schemas S25/S26. Seu descriptor S29 tem versão
própria e não é apresentado ao validador de política local S26 como compatível.
A política de VM é prospectiva; ADR-034 permanece intacto.

O caminho `infer` S29 aceita **somente** um probe artificial fixo, com opt-in;
requests S25 reais e benchmark S28 são rejeitados antes de subprocesso. Renderer,
validador de campos finais e context gate preparam a integração por item futura.
A composição/importação do envelope S25 de 60 respostas exige incremento posterior;
não há execução real parcialmente liberada por esta infraestrutura.
O prompt S25/guia/protocolo são preservados; uma instrução de transporte explícita
limita a chamada a um item, deixando identidade/envelope ao futuro coordenador.
Isso não altera labels, needs_review, EvidenceSpan ou significado do protocolo.

Bubblewrap cria namespaces, ambiente limpo, mounts somente runtime/modelo/input
finito; nenhum repositório, corpus completo ou saída do outro passe é montado.
O processo verifica interface lo, falha ENETUNREACH e ausência de workspace.
Timeout mata o grupo de processos; sem retries, reparos ou substituição de modelo.
O probe é artificial, distinto dos 20 casos e dos 60 documentos; não mede qualidade.

**Chain-of-thought não é persistido.** stdout/stderr existem transitoriamente em
pipes/RAM e não são gravados nem devolvidos. O parser exige um canal final único
com terminador EOG, descarta analysis, rejeita tool calls/framing inválido e valida
JSON estrito. Registros contêm somente campos finais validados/medidas/proveniência;
erros usam códigos constantes. Core dump do subprocesso é desativado. Rationale
é a justificativa curta final pedida pelo protocolo, nunca analysis bruto.
Schema inválido não vira irrelevant nem needs_review científico.

## Context gate e binding futuro

`check_context` revalida direitos e requests S25 contra sua Source; exige os mesmos
60 IDs únicos em ordens A/B distintas. Usa `llama-tokenize --ids --no-escape` do
runtime/artifact fixados sobre a renderização **integral** (policy/prompt,
guia/protocolo, documento/metadados, schema e Harmony), com BOS/especiais conforme
runtime. Não chama inferência. Conta 120 apresentações e agrega 60 documentos;
input + 4096 deve caber em 32768. Qualquer excesso é FAIL, sem sumarização/truncamento.

**Execução real pendente**: documents_checked/max input/max total/over-limit ainda
não são números observados e não devem ser preenchidos com mocks. Testes de fronteira
validam a implementação, não os 60 reais. Apenas agregados poderão ser públicos.

Binding real e replay de binding: **NOT CREATED / NOT APPLICABLE neste fechamento**.
Não gerar um manifesto executável com gates falsos. Após ambiente, pesos, preflight
e context PASS, vincular artefato/tokenizer/runtime/hardware/configuração,
prompt/schema/guia/protocolo, inputs S25/ordens S24, snapshot de código e proveniência;
criar âncora externa antes de inferir os 60. A/B terão mesma versão/configuração e
política, processos/stateless separados e outputs inacessíveis entre si. Seeds
iguais ou distintas precisarão constar explicitamente. Dois passes não são dois humanos.

## Serialização, auditoria e verificação

S26 teve replay byte-identical; S27 igualdade lógica/hash com possível diferença
de ordem JSON. Isso não invalida S27. S28 já introduziu controles canônicos;
S29 mantém prospectivamente `sort_keys=True`, `ensure_ascii=True`, separadores
compactos, UTF-8, `allow_nan=False`, sem newline. Não reserializa predecessores.
Novos controles privados têm escrita exclusiva 0600 em pasta 0700, sem symlinks.
Dossiê e replay invertendo mapas aninhados têm bytes iguais, inclusive em outro
processo. Isso **não é replay de um binding A/B inexistente**.

`verify_readiness` reabre o estado pendente independentemente do preparador.
`scripts/verify_s29_readiness.py` verifica 2294 arquivos/10 symlinks históricos,
SQLite somente leitura e código anterior. `reopen_s29_predecessors.py` reaplica
S20–S28 com verificadores originais e snapshots temporários das fontes exatas,
sem builders/inferência. Adapta apenas HEAD/allowlist temporal no auditor S26,
em memória; não altera arquivos históricos. Scan legado inclui IDs/textos privados,
segredos e arquivos novos não ignorados. Pesos/dados permanecem ignorados.
[Comandos e resultados](development.md#modelo-inicial-e-prontidão--s29).

## Estado científico e próximos gates

S24 PENDING, Ready for Human Annotation=NO; A preservado, B confirmado para futura
rodada, formalização institucional deferred somente durante protótipo machine-only,
sem waiver/dispensa/aprovação inventada. Outputs machine-only futuros não serão
visíveis a A/B antes da primeira passagem humana independente.
Guia READY FOR CALIBRATION / NOT FROZEN. Anotação/evaluation NOT PERFORMED,
agreement NOT CALCULATED, Wilson DECIDED/PRE-SPECIFIED/NOT APPLIED,
gold/splits/freeze NOT CREATED. P4-01 PARTIALLY IMPLEMENTED; P5-01 NOT STARTED;
S19 ECDC_CAPACITY_UNRESOLVED preservado.

Próximo incremento: fornecer ambiente privado, provisionar/verificar integralmente
os pesos, resolver/registrar a limitação da conversão, medir o probe real, executar
context gate e somente então congelar binding/âncora. **S30 não está pronto para
ser exclusivamente execução A/B** enquanto esses gates estiverem pendentes.

## Complementação cirúrgica S29 — semânticas prospectivas v2

Não é S30 nem nova seleção. `model_selection=RESOLVED`,
`selected_model=gpt-oss-20b`, `oq_002=RESOLVED_DECIDED` e
`execution_readiness=PENDING` são campos separados no descriptor S29 v2.
Problemas de ambiente/pesos/preflight/tokenizer/contexto/binding bloqueiam execução,
nunca reabrem OQ-002. Gates unitários PASS não promovem prontidão global.

### Resource Semantics v2

`resource-semantics-v2` separa `execution_status`/`execution_failure`,
`resource_limit_exceeded`, `resource_evidence_status` e status de cada métrica.
Um processo pode terminar com sucesso e possuir evidência incompleta; uma execução
falha pode ter telemetria completa. Ausência de telemetria não prova OOM ou excesso.
Excesso requer medição acima de limite explícito ou evidência direta (como timeout).
Não se introduz novo limite de RAM; o gate de capacidade S29 permanece inalterado.

Cada métrica tem `applicability`, `measurement_status` e `value`:
APPLICABLE → MEASURED, MISSING (campo ausente), UNAVAILABLE (null declarado) ou
INVALID. Uma métrica aplicável sem medida válida bloqueia o gate de recursos como
INCOMPLETE, sem fabricar execution failure. NOT_APPLICABLE usa status próprio e
value=null, não zero; não reprova o gate. NOT_EXECUTED nunca gera PASS.

Aplicabilidade depende de device/offload efetivos: CPU com GPU layers=0 exige RAM
e tempo de CPU; necessidade de VRAM = **NOT_APPLICABLE**. Observabilidade física
host VRAM=UNKNOWN permanece verdadeira, mas é outra dimensão. GPU/offload ativo
torna VRAM aplicável; isso não habilita GPU no perfil CPU fixado. O transporte
registra a avaliação explícita, sem reinterpretar o `peak_vram_bytes=null` antigo.

### Categorias de saída final

`OutputValidationError.counts` contém três contadores exclusivos por tentativa,
na primeira etapa inválida, sem payload bruto nem CoT:

- `syntax_malformed_count`: JSON final não parseável, incluindo NaN/Infinity;
- `schema_validation_failure_count`: JSON válido com tipo raiz/campos/tipos/schema
  esperado inválidos;
- `contract_invalid_count`: framing/EOG/canal proibido, tool-call, chave duplicada,
  acoplamento label/needs_review/review_reason ou evidência/rationale contratual inválidos.

Ordem: framing → JSON estrito → schema → regras semânticas. Framing inválido impede
avaliar sintaxe; não há dupla contagem. Chaves duplicadas são violação contratual,
não erro gramatical JSON. Não existe novo agregado `malformed`; o campo histórico
S28 continua intacto e não é convertido/recalculado com essas categorias.
Falhas de processo/recursos continuam separadas de falhas de conteúdo.

### Evidências e compatibilidade

Descriptor e proveniência do probe futuros recebem versão v2 porque seus campos e
fingerprints mudaram. O dossiê privado S29 v1, seus replays e fechamento anterior
não são sobrescritos; continuam evidências daquele software. A complementação
privada `s29-semantics-v2` referencia seus hashes e registra o novo snapshot, sem
fingir continuidade de hash/âncora. Não é binding A/B nem nova execução de readiness.
Nenhuma inferência, tokenização real dos 60 ou benchmark ocorreu entre as versões.
