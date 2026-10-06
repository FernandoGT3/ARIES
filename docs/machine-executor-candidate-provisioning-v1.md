# S27 — Provisionamento prospectivo de candidatos

## Escopo e predecessor

S26 publicado em `77f46143d8cc170284726732c6531a4351abb55b`, registro
`643ce6ac0f44b52b0e14990b694a6c23f762520e`. S27 especializa
[ADR-034](15-decisions.md#adr-034--executor-local-machine-only-agnóstico-ao-modelo-e-seleção-prospectiva)
prospectivamente, sem reescrever contratos, fixtures ou artefatos privados S20–S26.
Resultados efetivos e bloqueios serão registrados no fechamento em development.

## Clarificação metodológica anterior à inspeção do host

A auditoria encontrou o cenário A: `benchmark.assess()` S26 calcula
`int(prediction.needs_review != expected.needs_review)`. `review_errors` sempre
significou mismatch, nunca frequência bruta de abstenção. Serialização histórica
v1 mantém esse nome. A projeção S27 usa `needs_review_mismatch_count`; abstenção
correta tem erro zero. Benchmark/guia/protocolo v1 permanecem byte a byte iguais.

`aries.candidate_provisioning.method` implementa um envelope metodológico v2,
distinto de plano concreto provisionado. `concrete_plan_status=NOT_FROZEN` impede
interpretar a construção desse envelope como preflight ou autorização real.
Verificação de runs reutiliza o contrato S26 de métricas/proveniência; verificação
da decisão recompõe a aceitação sem chamar selector nem avaliador de aceitação.

## Critérios mínimos de aceitação

Ordem: gates G1–G12 → aceitação mínima → ranking somente dos elegíveis.
Ausência de elegíveis: `NO_ELIGIBLE_WINNER`, `winner=null`. Uma lista ordenada
nunca torna elegível um candidato que falhou.

Limites por candidato, sobre **todas** as tentativas pré-especificadas:

| Contagem | Máximo |
|---|---:|
| critical | 0 |
| malformed | 0 |
| failures | 0 |
| classification_errors | 0 |
| needs_review_mismatch_count | 0 |
| evidence_errors | 0 |
| rationale_errors | 0 |

Os 20 fixtures são testes finitos de engenharia, com 18 classificações binárias
e dois casos que exigem revisão. Incluem AMR/AMU, negação, ausência de keyword
literal, One Health genérico, resistência não antimicrobiana, ambiguidade,
insuficiência e distração textual. Não são amostra aleatória nem justificam taxa
de acerto populacional. Zero erro exige satisfazer todos esses comportamentos
básicos deliberadamente construídos; nenhum percentual científico é alegado.
O oráculo de evidência é um conjunto exato de spans e o de rationale uma regra
enumerada, não avaliação de justificativa livre. Essa rigidez pode excluir todos
os candidatos e é aceita antecipadamente. Qualquer mudança futura exige nova
versão/âncora e justificativa; nunca relaxamento para promover o menos inadequado.

Gates, respostas inválidas, evidência fora do input, vazamento, rede/fallback e
proveniência inválida permanecem não compensáveis segundo S26. Não há score
ponderado adicional. Estabilidade e custos continuam critérios lexicográficos
apenas entre elegíveis. Frequência bruta de abstenção não participa do ranking.
Direitos reais continuam exigindo o gate S22/S25 antes de eventual uso dos 60.

A política foi ancorada privadamente **antes** do inventário do host, dos downloads
e de qualquer inferência; hash
`4a19060e515024830698b318a068a02caa54590a89d9435e5d9a943f243217ec`.
Isso é uma âncora de procedimento, não de plano concreto. Hash não autentica
pessoa, assinatura ou timestamp independente.

## Descoberta prospectiva

Inventário Linux por allowlist em `scripts/inventory_s27_host.py`: sem hostname,
usuário, serial, IP ou MAC; GPU não detectada/VRAM desconhecida não vira zero.
CPU, RAM disponível, disco, ferramentas e limites observáveis são registrados
privadamente. O host observado permite investigar pesos de aproximadamente 1,1 GB
em CPU, com carregamento sequencial; nenhuma aceleração GPU foi presumida.

Conjunto proposto antes de download/inferência: duas famílias, modelos instruct
de 1,5–1,7B, formato GGUF oficialmente distribuído, Q4_K_M já disponibilizado,
licença Apache-2.0 declarada pelos responsáveis. Não é busca exaustiva ou comparação
de qualidade. Modelos maiores não são necessários para este primeiro conjunto
limitado pela RAM disponível; modelos sem GGUF oficial exigiriam outra via de
provisionamento. Nenhuma conversão de pesos ou instalação de framework de agentes.

| Candidato potencial | Revisão GGUF | Tamanho |
|---|---|---:|
| SmolLM2-1.7B-Instruct Q4_K_M | `2d4a76a30b4af41ecd395c35725ac11688d4cfe4` | 1.055.609.536 bytes |
| Qwen2.5-1.5B-Instruct Q4_K_M | `91cad51170dc346986eccefdc2dd33a9da36ead9` | 1.117.320.736 bytes |

Fontes primárias: [GGUF SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF/tree/2d4a76a30b4af41ecd395c35725ac11688d4cfe4),
[card original SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct/blob/31b70e2e869a7173562077fd711b654946d38674/README.md),
[GGUF Qwen](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9),
[licença Qwen](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/LICENSE).
As capacidades declaradas são razões para investigação, não desempenho ARIES.
Apache-2.0 permite uso interno/acadêmico e comercial e redistribuição condicionada
à preservação de licença/avisos e indicação de alterações; não concede marcas nem
garantia. Não haverá redistribuição de pesos neste incremento. O repositório GGUF
SmolLM2 conserva atribuição histórica à conversão ngxson; publicação na organização
oficial não apaga essa origem. Sua licença está explicitamente declarada nas cards.

Runtime candidato: [llama.cpp b11429](https://github.com/ggml-org/llama.cpp/releases/tag/b11429),
commit `d81235049384534c167caea52b85a694f6103d14`, binário oficial Ubuntu x64 CPU,
MIT, distribuição de 17.693.462 bytes. Permite consumo GGUF via processo local e
parâmetros explícitos; não requer SDK Python ou servidor remoto. A escolha é adapter
de engenharia substituível, não fechamento de modelo vencedor/OQ-002.

## Limites obrigatórios

Rede de provisionamento separada de inferência. Preflight não lê os 60 nem os 20
casos; probes técnicos sintéticos separados não ordenam qualidade semântica.
Sem benchmark real, vencedor, passes A/B, labels, entrega humana, agreement,
avaliação, freeze do guia/gold/splits ou P5. S24 PENDING, Ready=NO; S19 UNRESOLVED.

## Configuração congelada e contrato de execução

Mesmo perfil para ambos: CPU/8 threads, 8.192 tokens de contexto, 512 de saída,
batch/ubatch 512, KV f16, temperature=0,2, top_p=0,9, top_k=40, min_p=0,
repeat_penalty=1, sampler chain top_k → top_p → temperature. GGUF Q4_K_M,
GPU layers=0, context shift desativado, warmup desativado, modo offline.
Reasoning=NOT_APPLICABLE; nenhuma cadeia de pensamento solicitada. Stop por EOG do
GGUF, sem stop string adicional; atingir limite sem EOG é falha. Timeout 300 s,
zero retries, JSON inválido não é reparado. Parâmetros permanecem idênticos aos
registrados antes do primeiro probe.

Seed de configuração=11. Benchmark futuro mantém S26: seeds 11/29/47, duas
repetições por seed. Preflight limitado a (11,0), (11,1), (29,0) em processos
separados, com unload/reload efetivo ao encerrar cada processo. Seed aceita e
registrada pelo runtime; igualdade nesses probes não prova efeito causal da seed,
determinismo universal ou estabilidade nos 20/60. Não foi testado replay no mesmo
processo nem entre hosts; não se presume que esses resultados seriam iguais.

`profile.benchmark_transport()` fixa antes do benchmark: ChatML com system explícito,
user=JSON canônico do input, prefixo assistant; sem system default específico de
modelo. Prompt/schema/guia/protocolo S26 continuam ancorados. JSON Schema estrutural
é fixado; acoplamento label/null/needs_review, bounds e comparação de evidência/regra
continuam responsabilidade de `assess()` S26. Esse schema completo não foi executado
no modelo neste incremento; o preflight usa outro schema mínimo de transporte.

O adapter atual implementa MachineExecutor para **S27_PREFLIGHT_ONLY**. Recusa
benchmark, Machine Pass e qualquer conteúdo diferente do probe constante antes de
ler pesos ou iniciar subprocesso. Driver S26 continua restrito a fixtures/descriptor
sintético. Integrar o driver real é tarefa posterior: alteração de src/config exige
nova versão/âncora antes dos resultados, preservando plano S27, candidatos, critérios
metodológicos e configurações. Plano concreto congelado não significa autorização
ou execução automática do benchmark.

## Artefatos, direitos e proveniência

| Artefato | SHA-256 conferido após download |
|---|---|
| SmolLM2 Q4_K_M | `decd2598bc2c8ed08c19adc3c8fdd461ee19ed5708679d1c54ef54a5a30d4f33` |
| Qwen2.5 Q4_K_M | `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |
| Arquivo runtime b11429 CPU | `f6d25dde8f51133143d1453da4fd5f73b145127177612a283bf7995957af3392` |

Tokenizer/special tokens são incorporados em cada GGUF e ligados ao mesmo digest;
configurações originais dos tokenizers/cards/licenças foram arquivadas de revisões
oficiais. Runtime MIT exige retenção de licença/avisos; [licença fixada](https://github.com/ggml-org/llama.cpp/blob/d81235049384534c167caea52b85a694f6103d14/LICENSE).
Modelos Apache-2.0: [termos oficiais](https://www.apache.org/licenses/LICENSE-2.0).
Nada disso altera direitos de documentos S21/S24/S25 ou licença OPEN do código ARIES.

Plano inclui árvore dos 60 arquivos/links internos do runtime, 15 arquivos de
sistema/bibliotecas ligados por ldd (incluindo bwrap e Python), inventário,
fontes/licenças, recibos de download e seis recibos finais de preflight.
Cada recibo vincula descriptor/configuração, input/prompt/schema/runner, src/config,
instantes, exit, stderr/stdout, memória, seed/repetição e evidência do namespace.
Os arquivos preliminares v1 foram preservados: faltava vínculo ao software no recibo.
A emissão v2 repetiu somente os mesmos probes, sem ajuste por qualidade, agora com
snapshot coletado antes da execução. São 12 inferências técnicas no total, zero
inferências sobre casos do benchmark ou documentos do estudo.

## Rede e limites do preflight observado

O sandbox do agente bloqueia o socket NETLINK necessário ao setup do bubblewrap;
o setup foi executado por ferramenta com permissão aprovada, mantendo o isolamento
próprio do processo. Isso não habilita rede no modelo. Em cada probe: somente lo,
conexão ao endereço reservado 192.0.2.1 falha com ENETUNREACH; `/home` e workspace
não existem no namespace. Montagens read-only: `/usr`, runtime, um modelo e probe;
`/proc` pertence ao namespace PID e `/tmp` é efêmero. Nenhum corpus é montado.

Esses controles são evidência local de isolamento, não atestação criptográfica ou
monitoramento externo de pacotes. Hashes demonstram integridade e não autoria/data
independente. RAM/disco são observações temporais. GPU Intel/i915 foi enumerada,
mas VRAM e APIs utilizáveis permanecem UNKNOWN; não foram necessários à execução
CPU. Não houve teste deliberado de OOM, crash real ou exaustão de contexto. Timeout,
cancelamento, schema inválido e crash são cobertos com mocks; somente o probe mínimo
é preflight real. Alocação n_ctx=8192 e EOG foram observados; não se afirma que todo
documento futuro dos 60 caberá sem validação de tokens. Truncamento é proibido.

## Plano e replay

Plano concreto `machine-model-selection-plan-v2`, plan_version
`s27-concrete-candidates-v1`, SHA-256 lógico:
`c49402154b91508771eb0117d5d8c2c3081ce14ffc37b6549831ec914ee68c19`.
Mesmo hash/membership/ordem no replay com ordem de candidatos invertida.
Pasta/timestamp/recibo são externos ao manifesto lógico. Os JSON físicos diferem
na ordem de chaves dos mapas de evidência; objetos e hash canônico são iguais.
Não há promessa de igualdade byte a byte da serialização não canônica dos bundles.
Ambos foram mantidos intactos; nenhuma regeneração para esconder essa diferença.

O verificador recompõe hashes, software, descriptors, profile, hardware, membership,
licenças e preflights antes de aceitar o plano. A verificação da decisão metodológica
recalcula critérios independentemente do selector/aceitação principal. Freeze e
verificação não chamam modelos, HumanAnnotation ou evaluator científico.
Reprodução e resultados finais em [development](development.md#provisionamento-prospectivo-de-candidatos--s27).
