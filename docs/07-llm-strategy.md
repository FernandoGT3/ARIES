# Estratégia de LLM e PLN

## Contrato de referência contextual S49 v2

O prompt S49 apresenta `allowed_context_references` como pares exatos e ordena
copiá-los sem cálculo, abreviação ou substituição. `[]` continua válido quando
nenhum trecho foi consultado. Essa orientação reduz a ambiguidade comprovada na
sessão v4; não autoriza correção automática. O parser ainda rejeita qualquer par
fora da allowlist e o grafo interrompe dependentes. A eficácia com o modelo real
permanece pendente de nova sessão autorizada.

## Integração prospectiva S49

[S49](s49-generative-convergence-v1.md) conecta mensagens contextuais S43/S48 ao
transporte gpt-oss-20b e parser S37-v2, com validadores A06/A08 próprios. Mesmo
modelo/parâmetros, protocolo contextual prospectivo; A08 seleciona frases literais.
Supervisão S41 e controle S42/S43 reutilizados; SIMULATED validado. A tentativa
LIVE v3 de 24/10 falhou no worker A05 antes de resposta confirmada e encerrou em
`TERMINATED`; geração no grafo continua pendente.
Gravações S41 de classificação isolada não são replay compatível com esse envelope.

A correção interna não altera modelo, prompt, parser ou parâmetros. Um bootstrap
import safe elimina a reexecução do controlador em filhos `spawn`; o executor
offline de comprovação usa a mesma fronteira S41, mas cria somente respostas
SIMULATED, com `usage=null` e `endpoint_sent=false`. Ele não é fallback do caminho
LIVE e não pode ser citado como inferência do `gpt-oss-20b`.

## Encoder local S48 e fronteira generativa

[S48](s48-semantic-rag-v1.md) usa all-MiniLM-L6-v2/ONNX fixado para embeddings
reais locais de 384 dimensões. É encoder de sentenças, não chamada generativa.
Mensagens/parsers S43 são preservados; consumidores A05/A06/A08 SIMULATED têm
acesso ao texto comprovado por instrumentação. Isso não comprova compreensão por
LLM real nem desempenho. S49 deverá integrar executor generativo autorizado ao
mesmo grafo; modelos/runtime e recibos LIVE S37/S41 não foram alterados.

## S42-M — orquestração antes da convergência LLM

LangGraph passa a CONFIRMED no protótipo funcional offline, por ADR-045.
[Integração](functional-multiagent-graph-v1.md) usa baseline real e nenhum modelo.
langchain-core é dependência de LangGraph; nenhuma integração LangChain/LLM
adicional foi introduzida. LangSmith transitivo tem tracing desativado.
Consumir contexto FAISS ou substituir baseline/resumo exige extensão prospectiva,
validador compatível e autorização própria. Não confundir ponto de substituição
no código com executor LLM integrado, autorizado ou cientificamente validado.

## S39-P — integração comparativa offline

[Camada prospectiva](experimental-classifier-comparison-v1.md) reutiliza o adapter
v2 e a baseline sobre snapshots idênticos. SIMULATED é simulação de classificador
LLM com parser real; HISTORICAL_REPLAY reabre os três resultados anteriores quando
compatíveis. Configuração, prompt/parser, modelo/runtime esperados e observações
são separados. Zero inferência live, tuning, retries, mudança de allowlist ou uso
de documentos reais. Divergência descritiva não mede erro/acerto; OQ-002 permanece
decidida em S29, sem reinterpretar S28 ou promover S30.

## Estado e papéis

S1, pp.3–8, considera LLMs para classificação, extração, sumarização e apoio à priorização; S1 p.10 exige atenção a erros e validação humana. Llama 3 ou equivalente é candidato. BioBERT/SciBERT são candidatos especializados para representação/extração, não geradores conversacionais intercambiáveis. Modelo, variante, provedor, idioma e hardware são **TBD**.

A tabela abaixo é uma especificação **Proposed**. Na consolidação não existiam prompts/schemas LLM; S25/S26 implementaram contratos/prompt machine-only, naqueles incrementos sem chamadas a modelos reais; o contrato independente de classificação experimental está em S12/ADR-021. “Estruturada” descreve necessidade do contrato futuro, não suporte garantido de qualquer modelo.

## Tarefas candidatas

| Tarefa / objetivo | Entrada | Saída esperada / estrutura | Validação | Risco de alucinação | Necessidade de RAG | Alternativa sem LLM generativo |
|---|---|---|---|---|---|---|
| Classificação: determinar pertinência | Texto, metadados, política de relevância | Rótulo, evidências, incerteza/abstenção; estruturada | Rótulo válido, suporte, avaliação em referência humana | Confundir contexto/menção com AMR relevante | Opcional; comparar com classificação só do documento | Regras, dicionário, classificador supervisionado |
| Extração: entidades/relações/eventos | Texto, ontologia, contexto necessário | Menções, atributos, relações e trechos; estruturada | Existência do trecho, tipos, negação, data/local/contagem | Inventar entidade ou completar campo ausente | Opcional para desambiguação; não para “preencher” fato ausente | Regex, parsers, NER com encoder especializado |
| Sumarização: síntese fiel | Documento, menções, fontes selecionadas | Resumo, evidências e limites; estrutura para integração | Factualidade, cobertura, números, qualificadores | Misturar fontes, extrapolar ou remover incerteza | Útil só se síntese precisa de contexto adicional | Resumo extrativo ou template |
| Revisão/validação: apontar problemas | Resultado, documento, evidências e regras | Problemas identificados e localização; estruturada | Conferência determinística/humana dos apontamentos | Revisor concordar com erro ou inventar inconsistência | Opcional; restringir ao suporte recuperado | Regras, schemas e revisão humana |
| Explicação: justificar resultado | Critérios, evidências e análise registrada | Justificativa breve com suporte; estruturada quando consumida por código | Cada motivo deve corresponder à evidência/regra | Racionalização posterior sem suporte | Não obrigatória | Template de critérios acionados |
| Apoio à prioridade: qualificar fatores | Fonte, contexto geográfico, patógeno, impacto | Fatores e suporte; prioridade final segue política explícita | Consistência com regras e avaliação humana | Confundir plausibilidade/gravidade com confirmação | Opcional e sujeito à análise temporal | Regras transparentes de priorização |

## Técnicas consideradas

| Técnica | Status no contexto | Uso possível / limite |
|---|---|---|
| Prompting | Compatível com uso conceitual de LLMs em S1; desenho Proposed | Instruções delimitadas por tarefa, domínio e contrato. |
| Few-shot | Proposed nesta consolidação a partir de S2 | Exemplos rotulados separados do conjunto de teste. |
| Structured output | Proposed; necessário quando saída alimentar lógica | Verificar sintaxe e semântica; suporte nativo depende do modelo escolhido. |
| RAG | Established concept em S1 | Contexto recuperado com evidência; estratégia e benefício ainda por avaliar. |
| Embeddings | Established concept em S1 | Recuperação semântica; modelo/versão/dimensão abertos. |
| QLoRA | Candidate / Future; não definida em S1 | Adaptação eficiente de modelo quantizado com adaptadores de baixa ordem; exige dataset, licença, hardware e experimento próprios. Não é condição de início. |

## Contratos e segurança de inferência

Separar instruções de sistema/tarefa do texto externo. Delimitar documentos como dados não confiáveis; nenhuma passagem coletada pode autorizar ferramentas, envio, alteração de configuração ou acesso a segredos.

Uma saída estruturada deve passar por validação de forma, enumerações, campos obrigatórios, evidências e coerência. A validade estrutural não prova verdade. Campos desconhecidos devem ser representados explicitamente; os rótulos e a sintaxe final dependem de OQ-008/OQ-020.

Limitar reparos de saída e registrar tentativas. Quando a evidência for insuficiente, abster-se ou encaminhar para revisão. Confiança declarada pelo modelo é um score não calibrado até avaliação específica; não representa probabilidade de um surto ser verdadeiro.

## Registro de execução proposto

Registrar documento/versão, IDs dos trechos, tarefa, versão do prompt e do schema, modelo/versão, provedor quando aplicável, parâmetros relevantes, resultado, validações, duração e custo/uso quando expostos. Não gravar segredos, documentos integrais em logs comuns ou raciocínio interno oculto. A justificativa auditável é evidência + critérios + resultado.

## Seleção e avaliação

Definir corpus e baseline antes de ajustar prompts. Comparar qualidade, abstenção, custo, latência e cobertura por idioma/tipo de documento. Não escolher o maior modelo por padrão. O benefício de RAG/fine-tuning deve ser demonstrado em comparação controlada; resultado negativo também é resultado de pesquisa. Ver [10-evaluation.md](10-evaluation.md), OQ-002 e OQ-007.

## Integração-alvo definida em S8

LangChain é **TARGET-CANDIDATE** preferencial para providers, prompts, structured
outputs, embeddings/retrievers e RAG quando útil. Confirmação prática permanece
OPEN; não há instalação ou chamada de LLM em Foundation. Modelos centrais são
Python próprio; adapters futuros convertem ARIES RawDocument/resultados em tipos
externos, preservando evidência. LangGraph é complementar para workflow/state,
CrewAI ALTERNATIVE e LangSmith OPTIONAL / OPEN. Modelo LLM/NLP/NER continua OPEN.
Ver [ADR-015](15-decisions.md#adr-015--dois-horizontes-e-fronteiras-tecnológicas).


## Baseline de classificação — S12

RuleBaselineClassifier é **ENGINEERING BASELINE**, sem LLM/SDK/score ou treinamento.
[Tarefa/guia](classification-task-v1.md) e protocolo de avaliação precedem seleção
de modelo. Corpus científico NOT AVAILABLE; avaliação científica NOT PERFORMED.
Não usar seus rótulos como ground truth ou sua lista lexical como query científica.
Comparação futura exige mesmo corpus humano/split/métricas/cobertura antes de confirmar
LLM, checkpoint, provider, prompting, framework ou fine-tuning. BioBERT/SciBERT,
spaCy/scispaCy/Transformers e LangChain/LangGraph mantêm seus status. QLoRA FUTURE/OPTIONAL.

## Política de executor decidida — S26

[ADR-034](machine-executor-and-model-selection-v1.md) decide somente port próprio,
local/self-hosted, sem fallback remoto e proveniência obrigatória; OQ-002 PARTIALLY
RESOLVED. Modelo/runtime/artefato continuam abertos. S25 implementou prompt/contratos
machine-only; S26 acrescenta prompt/schema do benchmark sintético e plano prospectivo,
sem chamadas reais a modelos. As propostas gerais da tabela inicial e tecnologias
candidatas não são promovidas a implementadas/confirmadas por esse incremento.

## S27 — candidatos definidos, vencedor ainda aberto

[Dois candidatos locais e plano prospectivo](machine-executor-candidate-provisioning-v1.md),
preflight técnico CPU e mínimos antes do ranking. SmolLM2/Qwen são candidatos,
não vencedores ou modelos cientificamente validados. Inferência restrita ao probe
artificial; nenhum uso dos 60, tuning, benchmark real ou passe A/B.

## S28 — execução prospectiva dos candidatos S27

[ADR-036/benchmark](machine-model-benchmark-and-selection-v1.md) implementa o
driver real CPU sem mudar prompt, schema, parâmetros, seeds ou aceitação mínima.
Métricas são de engenharia sobre 20 casos finitos; não estimam desempenho AMR
populacional. UNKNOWN de recursos não vira zero. Ausência de elegível não permite
promover o melhor entre os reprovados. Escalada exige viabilidade local e outro
plano/âncora prospectivos; os 60 permanecem fora da seleção de modelo.

## S29 — decisão do modelo e gates de prontidão

Modelo inicial gpt-oss-20b por decisão explícita, não vencedor S28. OQ-002 RESOLVED. Runtime b11429 CPU; perfil prospectivo VALIDATED_JSON final, analysis descartado, sem native grammar neste adapter. VM privada permitida sem API de modelo. Preflight real/context gate/binding pendentes; nenhuma evidência de qualidade nova.
[Contrato e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).

## S37-GCP — integração técnica separada

[Adaptador Classifier](experimental-gcp-classifier-v1.md) com prompt/parsing próprios
e HTTP stdlib para o runtime fixado em VM privada GCP. Especializa ADR-037 pela
tarefa explícita, não altera S27–S30 nem cria binding/passes do estudo.
Modelo continua gpt-oss-20b decidido; v1 live com três rejeições de contrato.
[Protocolo prospectivo v2](experimental-gcp-classifier-v2.md) reforça o formato
com exemplos e deriva offsets de field/quote literal único, sem reparo heurístico.
VERIFIED OFFLINE / LIVE EXECUTED / CONTRACT VALIDATION PASSED nos três casos da
[sessão v2](development.md#revalidação-live-controlada-v2--s37-gcp1); nenhuma alteração do guia científico.
Domínio do guia S15, evidência literal e identidade verificadas; estrutura válida
não é acerto científico. Somente três inputs artificiais, zero tuning/corpus real,
sem raciocínio persistido, retries/fallback de geração ou confiança calibrada.

## Complemento S43-M — integração contextual offline

S43-M reutiliza o parser v2 e localizador literal sem mudar o
adapter/allowlist GCP. LangChain estrutura mensagens consumidas pelo executor
SIMULATED; modelo/runtime/tokens observados são null. LOCAL_MODEL e
HISTORICAL_REPLAY sem executor compatível ficam BLOCKED.
[Contrato e limites](contextual-multiagent-offline-v1.md).
