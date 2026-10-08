# S30 — provisionamento integral e preflight local protegido

## Escopo e decisão prospectiva

Origem: tarefa S30 do coordenador, 2026-10-08. [ADR-038](15-decisions.md#adr-038--tentativa-local-protegida-e-prontidão-operacional-s30).
P4-01 permanece parcial. OQ-002 RESOLVED/DECIDED; gpt-oss-20b selecionado por decisão,
não por vitória S28. S19 UNRESOLVED, S28 NO_ELIGIBLE_WINNER e S29 BLOCKED_CAPACITY
continuam evidências históricas. S30 autoriza tentativa empírica protegida abaixo
do piso conservador S29; não modifica esse cálculo nem seus artefatos.

Estado de execução e números efetivamente observados pertencem ao
[registro S30](development.md#provisionamento-local-protegido--s30).
Este contrato fixa controles antes das tentativas, sem anunciar aprovação antecipada.

## Aquisição e identidade

A identidade integral é a [configuração S29](../config/initial-model-v1.json),
sem substituição por `main`: ggml-org/gpt-oss-20b-GGUF,
revisão ef9b12f2ff56c69cf32153a02784e7a3c88bf524, MXFP4, Apache-2.0,
12.109.566.624 bytes, SHA-256
`27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901`.
A lacuna da conversão ggml-org permanece: ferramenta/commit de origem exatos UNKNOWN.

`acquire_s30_model.py --confirm-download` solicita HTTPS/Range com revisão fixa,
confere Content-Range/tamanho e conserva `.part` privado em caso de interrupção.
Cada retomada registra novo recibo; zero retries automáticos. Somente tamanho e
hash integral corretos publicam o nome definitivo por criação exclusiva. Não existe
inferência com fragmentos. Reserva de disco: bytes restantes + 2 GiB. Diretórios
0700/arquivos 0600 ignorados pelo Git. Pesos nunca são publicados no repositório.

## Perfis prospectivos e limites

Runtime preservado: llama.cpp b11429 CPU, commit d81235049384534c167caea52b85a694f6103d14.
O help privado S29 documenta `--load-mode mmap`; não se presume uma flag antiga.
Usa-se o renderer Harmony e parser final S29 v2, sem reparo, gramática no analysis
ou alteração do prompt científico. Um único probe artificial fixo, distinto dos
20 canários e dos 60 documentos. O transporte recusa qualquer outro prompt de geração.

| Perfil S30 | Contexto | Reserva/limite de geração | batch/ubatch | Finalidade |
| --- | --- | --- | --- | --- |
| exploratory-2k | 2048 | 256 | 64/64 | EXPLORATORY TECHNICAL PREFLIGHT |
| exploratory-8k | 8192 | 1024 | 128/128 | EXPLORATORY TECHNICAL PREFLIGHT |
| operational-32k | 32768 | 4096 | 512/512 | Perfil operacional prospectivo S29 sob proteção S30 |

Demais parâmetros permanecem S29: medium, seed 11, temperature 0.2, top_p 0.9,
top_k 40, threads 8/8, CPU/offload 0, KV f16, min_p 0, repeat_penalty 1,
samplers top_k;top_p;temperature, timeout 1800 s, retries 0, sem context shift,
truncamento ou warmup. mmap explícito, concurrency/parallel=1. Cada tentativa tem
plano, software snapshot e configuração escritos antes do processo. Não sobrescrever
uma tentativa; repetir significa outro recibo, nunca substituir falha por sucesso.

A progressão 2k → 8k → 32k depende da estabilidade dos recursos. Falha de conteúdo
não é OOM; diagnóstico reduzido não valida 32k. Dois probes operacionais com mesma
configuração e final validado idêntico são necessários para repetibilidade local;
isso não promete determinismo entre máquinas nem qualidade AMR. Não ajustar
parâmetros em resposta ao conteúdo para forçar PASS.

Systemd user service + cgroup v2 limita memória, swap, CPU e tempo. MemoryMax é
`min(10 GiB, MemAvailable − 2 GiB, MemTotal − 4 GiB)`; recusar se menor que 2 GiB.
MemoryHigh=90% desse limite, MemorySwapMax=0, CPUQuota=600%, Nice=10, core dumps
zero, RuntimeMaxSec=timeout+15, KillMode=control-group. Guard verifica limites reais
antes do bubblewrap. Se MemAvailable cair abaixo de 1 GiB, cancelar a tentativa.
Timeout/cancelamento matam todos os processos da unidade. OOM não é desabilitado.
Somente cache limpo do arquivo de pesos é aconselhado para descarte (`posix_fadvise`)
após hash, antes de carregar; não há drop global de caches nem mudança de swap.

Bubblewrap conserva isolamento S29: sem rede externa ou repositório montado, input
finito read-only, ambiente limpo. stdout/stderr são pipes transitórios, nunca journal
ou arquivo com reasoning. Só JSON final permitido, códigos fixos e métricas por
allowlist são retidos; nenhuma cópia/hash de analysis. Resource Semantics v2 distingue
execução, limites observados e completude. RSS do processo e memory.peak do cgroup
são métricas diferentes; não comparar RSS diretamente com MemoryMax. VRAM física
UNKNOWN, requisito de VRAM NOT_APPLICABLE em CPU. Intel Arc compartilha RAM e não
soma capacidade; nenhum backend Vulkan novo é implicitamente habilitado.

## Contexto dos 60: exclusivamente tokenizer

Com arquivo integral e runtime verificados, `context_s30_model.py` reabre S20–S25,
direitos e as duas ordens S24/S25. Renderiza o prompt integral S29 e mede 120
apresentações via `llama-tokenize`, caminho `vocab_only` do runtime fixado. Nenhuma
chamada a inferência. Hashes dos inputs preservados; plano e contagens individuais
privados. A/B devem ter mesma contagem por documento e 60 identidades únicas.

`input_tokens + 4096 <= 32768` é a condição de encaixe. Excesso permanece FAIL,
sem truncar, dividir ou resumir. **Encaixe numérico não prova capacidade de execução**:
EFFECTIVE_CONTEXT_GATE_PASSED também exige o perfil operacional verificado. Mais
RAM numa VM não aumenta a janela 131072 do modelo ou os 32768 configurados.
Somente agregados seguros entram na documentação pública.

## Readiness e binding

Gates separados: MODEL_SELECTED, WEIGHTS_VERIFIED, RUNTIME_COMPATIBLE,
LOCAL_TECHNICAL_PREFLIGHT_PASSED, EFFECTIVE_CONTEXT_GATE_PASSED,
EXECUTION_ENVIRONMENT_APPROVED, EXECUTION_BINDING_FROZEN, READY_FOR_MACHINE_PASSES.
Qualquer pendência impede binding. Se todos os gates anteriores passarem, binding
privado liga artefato/runtime/host/configuração/software/inputs/probes/contexto e
recebe âncora externa ao diretório do binding, antes de passes. Seeds prospectivas
A/B 11/11, processos stateless independentes; sem acesso cruzado a outputs.
Hashes não autenticam pessoas ou tempo. Prontidão técnica não autoriza execução:
**Machine Pass A/B permanece proibido nesta tarefa**, mesmo com gates PASS.

Verificadores reabrem planos, resultados permitidos, software snapshots e contagens
sem regenerar respostas. Verificação sem raw reasoning não refaz a inferência nem
prova autenticidade criptográfica de uma declaração de execução.
Históricos mantêm bytes, software e semântica originais; auditor só adapta HEAD e
allowlist temporal em memória, excluindo pesos S30 das cópias históricas temporárias.

## VM privada parametrizável

Se o notebook não validar 32k, usar a [receita de VM](s30-private-vm-recipe.md).
Provider/região/SKU não bloqueiam preparação de código. Não há SDK cloud, SaaS,
API de modelos, fallback ou transmissão dos 60. Infraestrutura identificada,
autorizada e auditada será obrigatória antes da transferência real.

## Estado científico

S24 PENDING / Ready for Human Annotation=NO. Guia READY FOR CALIBRATION / NOT FROZEN.
Passes/labels reais, anotação humana, agreement, evaluator, Wilson, gold/splits/freeze
não executados/criados; P5 NOT STARTED. Probes técnicos não são avaliação científica.

### Correção observada do transporte antes do carregamento

A tentativa exploratory-2k-1 sob systemd **service** v1 falhou em 0,13 s antes do
runtime: bubblewrap não conseguiu configurar loopback (`RTM_NEWADDR: Operation not
permitted`). Um diagnóstico separado com `/usr/bin/true` reproduziu a falha;
bubblewrap direto e sob **scope** funcionaram. Não é evidência de falta de RAM.
A causa detalhada de política do host não foi inferida além desse contraste observado.

Transporte `s30-protected-harmony-v2` usa scope herdando o contexto do processo
chamador, preservando cgroup MemoryMax/High/SwapMax/CPUQuota/RuntimeMaxSec, guard e
namespaces. Nice=10 via executável `nice`; core dumps desabilitados no processo pai
(e herdados) e runner. Propriedades específicas de service são retiradas; kill/stop
atua na unidade scope inteira. Plano/snapshot/resultado v1 intactos, nova tentativa
v2 prospectiva; nenhuma alteração de modelo, prompt ou parâmetros de geração.

A tentativa scope v2 sofreu pressão sustentada de reclaim antes de concluir o probe
2k e foi cancelada de forma controlada, com contadores privados preservados. O
transporte/proteção **v3** mantém o mesmo cálculo de MemoryMax e reserva, mas fixa
MemoryHigh=MemoryMax, removendo somente o throttling antecipado em 90%. Swap zero,
OOM do cgroup, timeout, cancelamento e monitor de reserva permanecem ativos. A nova
tentativa é prospectiva; não altera o resultado v2 ou parâmetros do modelo.
