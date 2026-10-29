# S49 — convergência generativa no grafo existente

## Contrato de evidência A06 após v16

A instrução prospectiva `s49-explicit-source-fields-v2` explicita `prepared_text`
e `normalized_title`, quotes literais únicas do documento e qualificadores
`explicit`/`not_detected`, nunca null. Não aceita nomes de entidades no lugar de
fields nem evidência proveniente do RAG. Parser S43/S37-v2, validação S32 e limites
permanecem inalterados. [RCA e verificação](s49-a06-contract-rca-v16.md).
Os resultados históricos não são reprocessados com o fingerprint novo.

## Admissão temporal e propriedade da sessão após v8

A execução concreta, distinta do preflight prospectivo somente leitura, exige
`start_not_before <= now < planned_stop` e reserva restante de boot antes de
qualquer claim ou scheduling. Não espera o relógio nem ajusta deadlines.
Uma reserva exclusiva local `execution-intent.json` precede a primeira mutação;
permanece append-only em caso de incerteza e não permite repetição. O supervisor
S41 revalida a admissão antes do preflight e imediatamente antes de criar output
e consumir a aprovação. O preflight S49 também verifica a janela antes de armar
seu watchdog. O start continua exigindo scheduling/lease válidos e START_INTENT
atômico; somente a sessão proprietária pode efetuar cleanup.

Rejeição antecipada não cria output, used-marker, audit/watchdog, START_INTENT ou
resultado. Falha posterior à reserva pode exigir revisão administrativa mesmo
sem start; não é autorização para retry. Após START_INTENT, timeout de start é
incerto e exige STOP/readback. `NOT_OPENED` exige aborto, zero chamadas e nenhum
resultado de grafo; não comprova shutdown de uma VM iniciada nem sucesso LIVE.
O recibo v8 é imutável e requer seu verificador/fingerprint original.
[A causa e as regressões](s49-final-readiness-audit.md) não alteram os contratos
do modelo, parser, evidência ou RAG.

## Resultado LIVE v5 e gate prospectivo do entrypoint

A sessão `s49-live-graph-20261025T160000Z-v5` chegou a VM `RUNNING`, validou
`terminationTimestamp`, SSH/IAP, 503 de loading, health/modelo 200 e Bearer. O
launcher usado pelo operador, contudo, foi um wrapper efêmero sem guarda de
entrypoint, não o módulo versionável previsto neste contrato. O filho `spawn`
reimportou o wrapper e encontrou o output já reivindicado; falhou fechado antes de
`HttpTransport`. A05=`OPERATIONAL_ERROR/EXECUTOR_FAILED`, A06/A08=`SKIPPED`, uma
chamada lógica, zero resposta/usage, zero retry/fallback. Shutdown e readback
independente confirmaram a VM exata `TERMINATED`.

A correção prospectiva exige `s49.operational_driver` como `__main__` na própria
fronteira `execute`, antes do preflight e de qualquer mutação. Ela não revalida a
sessão v5 nem comprova o protocolo contextual v2 LIVE. Nova execução exigiria
outros planos, fingerprints, recovery e autorizações; nenhum retry é permitido.

**CONTEXT REFERENCE FIX VERIFIED OFFLINE / READY FOR NEW LIVE AUTHORIZATION.**
ADR-049. A sessão v4 de 24/10 executou uma chamada A05 LIVE e transmitiu contexto,
mas rejeitou a resposta por `INVALID_CONTEXT_REFERENCE`; A06/A08 ficaram
`SKIPPED`, sem retry, e a VM retornou a `TERMINATED`. A correção prospectiva torna
a allowlist explícita no prompt e antes do POST, sem relaxar o parser. Worker
`spawn`, HTTP loopback, rota completa e falhas foram comprovados offline. A sessão
v4 não é revalidada; outra execução exige planos/fingerprints e aprovações novos.
Nenhum commit, push ou CI remoto ocorreu nesta correção.

## Auditoria e continuidade

Baseline local main/origin/main `1a339819383fab8bb90aa1146a2faec5859112ae`.
S48 publicado, Quality 40048511800 anteriormente confirmado. Histórico preservado:
S43-P resolveu SSH/IAP, readiness, autenticação e shutdown na sessão de 22/10 às
15:30 UTC; S41 executou três classificações LIVE isoladas às 20:15 UTC. Reabertura
S41 usa o verificador e fingerprints originais de `82c43d645bd8c413741b96c08a2357d68858ee19`.
Erros SSH anteriores são registros históricos, não novos impedimentos.

| Capacidade | Implementação reutilizada / contrato | Evidência anterior | Mudança S49 |
| --- | --- | --- | --- |
| Executor e supervisão | S37 HTTP/completion; S41 worker/workflow | S41 LIVE isolado | Porta tipada Generation; workload prospectivo no mesmo supervisor |
| A05 | S43 contextual_parse → S37-v2 → ClassificationResult | LIVE isolado; grafo SIMULATED | Mensagem contextual versionada, identidade S49 |
| A06 | S43 seleção literal → contratos S32 | SIMULATED | Chamada generativa, método e IDs próprios |
| A08 | S43 parser → contratos S33 | SIMULATED | Seleção LLM de frases completas; método próprio |
| Recuperação | S48 MiniLM/ONNX, FAISS, direitos/chunks | Embeddings reais locais | Porta generativa recebe as mesmas mensagens |
| A07/A09 | S47 normalização/encaminhamento | Determinístico | Reutilizados sem novo score |
| Persistência | S39 arquivos exclusivos; S48 validação do estado | Reabertura offline | Envelope S49 + recibo supervisor separado |
| Operação | S42 SessionControl e S43 guard/timer | S43/S41 operacional | Especialização de carregamento/autorização do plano |

## Arquitetura e contratos

`s49.workflow` usa `s48.graph.execute`, que usa o único `s42_m.graph.build`.
Admissão/preparação → recuperação → A05 → A06 → A07 → A08 → A09 → validação
mantém as rotas condicionais S44. Nenhum StateGraph, índice, classificador baseline,
banco, provisionador ou supervisor paralelo. Não há comandos GCP nos nós.

Hooks opcionais em S41 permitem workload e worker prospectivos. Defaults históricos
continuam inalterados. S42 permite carregar o plano prospectivo; S48 permite portas
de mensagem, execução, parsing e revalidação. Essas mudanças alteram fingerprints
de software: planos novos os incorporam; recibos antigos exigem software original,
nunca atualização retroativa de hashes. A comparação de PreparedDocument S48 usa
fingerprint canônico para aceitar a representação JSON de tuplas/listas sem relaxar
a identidade do conteúdo.

`s49.operational_driver` substitui o wrapper efêmero inseguro como bootstrap
versionável. O módulo só define parser/composição durante importação; `main()` roda
exclusivamente sob `if __name__ == "__main__"`. Diretório, hash do dossiê, grants,
aprovações, chaves e resultados não são embutidos no código. O modo padrão executa
somente o preflight existente; `--execute-live` apenas chama a fronteira hash-bound
`s49.operational.execute`, sem conceder autorização ou criar supervisor paralelo.

`Executor.invoke` retorna Generation com conteúdo final, proveniência, hash exato
da requisição, duração, usage quando observado e indicador de envio. LIVE reutiliza
HttpTransport e completion S37, o worker cancelável S41 e autenticação privada.
Não conserva reasoning/chain-of-thought. A autorização externa é conferida pelo
workload/controlador, não por conteúdo documental. O modo é explícito; não há
fallback. Chamadas incertas consomem a tentativa. API Python é fronteira de código
confiável, não sandbox contra um operador que altere o programa.

S49 admite SIMULATED e LIVE autorizado. RULE_BASELINE é controle separado no mesmo
snapshot. HISTORICAL_REPLAY S41 não é compatível com as novas mensagens contextuais
ou tarefas A06/A08: é rejeitado, sem fabricar gravações. BLOCKED/NOT_EXECUTED são
ausência de execução; não representam uma resposta ou um rótulo. JSON inválido,
abstenção, irrelevância e falha operacional preservam estados distintos.

## Agentes e suporte documental

A05 reaproveita efetivamente o parser S37-v2, com field/quote e localização literal
única. Identidade `s49-contextual-llama`, versão `s49-generative-graph-v1`.
Esse identificador nomeia o adaptador/classificador ARIES, não a família de pesos:
o modelo é `gpt-oss-20b`, o backend é llama.cpp e o protocolo é S49 com parser
de classificação S37-v2. Modelo/GGUF/runtime/configuração possuem identificadores
separados no plano e observações próprias na sessão. Não renomear resultados
persistidos para resolver ambiguidade terminológica.
A06 usa `s49-llm-selection`: entidades, eventos, relações, offsets, negação e
incerteza são validados pelos contratos existentes, recalculando IDs do método.
Datas/localidades só existem quando sustentadas pelo documento.

A08 usa `s49-llm-evidence-summary`: seleção generativa de evidência literal,
**não paráfrase livre**. Cada trecho deve ser frase completa ou campo inteiro.
Trata-se de **sumarização extrativa orientada por modelo**: seleção LLM prospectiva,
distinta tanto de sumarização abstrativa quanto da seleção determinística S33.
Não pode retirar um prefixo de negação nem substituir texto pelo contexto RAG.
Essa restrição e os validadores de inglês não garantem cobertura linguística geral.
Não atribuir a saída ao método extrativo determinístico S33. Ausência de evidência
e resposta inválida permanecem observáveis; não reparar respostas silenciosamente.

A07 é lexical complementar. Resultados experimentais seguem para
NEEDS_HUMAN_REVIEW, score=null, alert_authorized=false. Nenhuma fórmula de risco.

## RAG e proveniência

Encoder MiniLM/ONNX, revisão/pesos, 384 dimensões/L2, FAISS IndexFlatIP, fragmentação,
top-k e grants são S48. Mensagens SystemMessage/HumanMessage são S43; documentos
e contexto continuam não confiáveis e não têm autoridade para mudar instruções.

O recibo distingue contexto recuperado, selecionado/incluído, enviado ao endpoint,
referências emitidas e referências validadas. Em SIMULATED, sent_to_endpoint=[] e
retrieval_consumed=false. Em LIVE, envio confirmado é consumo como entrada,
**não prova de influência causal, compreensão ou benefício**. Erro de transporte
incerto não é declarado como envio comprovado. Evidência do resultado deve estar
no documento original; similaridade/contexto não são evidência epidemiológica.

`retrieval_consumed` é um campo do envelope S49 com escopo restrito ao envio LIVE.
Não é um indicador universal compartilhado com S48. S48 registra `accessed`,
`characters_processed` e `effect_sha256` por varredura textual instrumentada.
S49 SIMULATED monta/lê a mensagem e emite referências sintéticas, mas não conserva
essa mesma medição de caracteres do InstrumentedConsumer S48. Não derivar nem
retropreencher tal instrumentação a partir de `included` ou das citações. Portanto,
false não nega acesso simulado; também não demonstra que esse acesso teve efeito
causal. Referências da demo são produzidas pelo SyntheticExecutor, nunca por
inferência real. Os recibos S48 e S49 anteriores permanecem inalterados.

## Persistência e reabertura

Plano/index/result/receipt privados usam criação exclusiva, hashes físicos e lógico.
Idempotência local reabre sem execução e exige plano idêntico. Não promete
exactly-once distribuído. Consulta verifica direitos, identidade, método, referências,
mensagens e saídas sem criar embeddings, FAISS, preparação, agentes ou rede.
Revogação precisa ser informada pela autoridade/chamador; não há serviço externo
de descoberta de revogação. Hashes não provam autoria contra adulteração de todos
os arquivos por um operador com acesso total.

Bundle do grafo mantém session.shutdown=PENDING, pois é gravado antes do fechamento.
O estado final pertence ao recibo de `s41_p.workflow.run`, reaberto por
`s49.verification.inspect`; não interpretar o bundle sozinho como prova de STOP.
Consulta simples retorna `graph_status`, estados/proveniências por nó e
`operational_shutdown_verified=false`. `--session` exige recibo do supervisor,
hashes/lineage, autorização, observações de identidade/orçamento, temporalidade,
contagem e coerência status/shutdown. Mesmo TERMINATED em SIMULATED não é prova
de encerramento real. Em sessão interrompida sem bundle completo, os estados por
nó ficam indisponíveis explicitamente; não inferir SKIPPED ou sucesso. Em bundle
válido, SKIPPED, falha e resposta observada permanecem distintos. Essa consulta não
faz novo readback GCP: valida a evidência fornecida pela fronteira operacional
confiável, com os limites de autoria dos hashes acima.
Runtime/modelo no plano são expectativas; observações guest pertencem à auditoria
S42/S43 da sessão correspondente. Não copiar observação histórica como atual.

## Reprodução offline

Com ambiente S48 e pesos privados já verificados:

```bash
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s49.demo data/s48-model-minilm-1110a243 data/s49-demo-new
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s49 data/s49-demo-new/semantic-rag
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s49 data/authorized-session-output --session
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/test_s49.py
```

Uma entrada autoral com negação e um contexto autoral; baseline determinística no
mesmo PreparedDocument. Casos: sem RAG, RAG semântico, índice vazio, contexto
indisponível, resposta inválida e repetição. Embeddings reais locais; geração
SIMULATED. Consulta em outro processo bloqueia todos os componentes de análise.
Repetição exige hash lógico idêntico, preservando timestamps físicos independentes.
Adulteração, direitos, modos, Unicode, incerteza, falhas por nó, timeout, interrupção
e concorrência são exercitados nos testes. Resultados em [development](development.md#s49--convergência-generativa-offline).

### Prova real do boundary `spawn`

`SpawnSimulatedExecutor` é opt-in e exclusivo da validação offline. Cada chamada
passa por `s41_p.supervision.attempt`, `multiprocessing.get_context("spawn")`, Pipe,
guard, timeout e cleanup reais. O filho usa target de módulo importável e recebe
somente requisição, `PreparedDocument` e configuração sintética serializáveis.
Três PIDs distintos executaram A05/A06/A08; respostas conservaram
`provenance=SIMULATED`, `usage=null` e `endpoint_sent=false`. O mesmo StateGraph
executou A07/A09, persistiu em diretório novo e foi reaberto por outro processo.

Regressões instrumentam importação segura e um módulo deliberadamente inseguro,
preflight único, audit preexistente, target não serializável, morte sem IPC, EOF,
payload IPC inválido, timeout, cancelamento, resposta inválida, falha A05 com
downstream `SKIPPED`, irrelevância, abstenção, sessão consumida e hashes divergentes.
O gate `OUTPUT_MUST_BE_NEW_AND_INDEPENDENT` não foi relaxado.

## Sessão v4, causa raiz e contrato de referência v2

A sessão privada `s49-live-graph-20261024T183500Z-v4` percorreu o entrypoint
versionável, S41/S42/S43, o único grafo S42/S48, retrieval semântico e A05. Foram
enviados dois chunks ao endpoint; uma resposta LIVE foi recebida com usage e
latência válidos. O modelo retornou um único par contextual que não correspondia
a nenhum par permitido nem a outro hash/campo dos chunks enviados. Identidade do
documento e estrutura externa estavam presentes. A validação estrita de S43
rejeitou `INVALID_CONTEXT_REFERENCE`; o estado persistido foi
`INVALID_RESPONSE/RESPONSE_REJECTED`, A06/A08 `SKIPPED`, sessão `ABORTED /
GRAPH_INCOMPLETE`. STOP e readback confirmaram `TERMINATED`.

Fato comprovado: o par foi inventado ou recalculado pelo modelo e não sofreu erro
de serialização no transporte. O formato anterior mantinha os pares dentro de
objetos extensos de chunk e apenas instruía listar referências fornecidas; não é
possível demonstrar por que o modelo escolheu novos valores. Essa ambiguidade de
apresentação é a hipótese operacional tratada, sem afirmar mecanismo interno.

O contrato `s49-exact-context-reference-v2` acrescenta ao mesmo envelope:

```json
{"allowed_context_references": [{"id": "<exact>", "sha256": "<exact>"}]}
```

O system prompt exige copiar cada par literalmente, proíbe cálculo, abreviação,
substituição e invenção, e permite `[]` quando nenhum chunk foi consultado.
`GraphPorts` recompõe a projeção canônica a partir de `retrieved_context.chunks` e
a confere antes da geração. O parser continua aceitando somente subconjunto exato,
sem fuzzy matching, reparo, descarte ou substituição. Referência contextual nunca
substitui evidência literal do documento.

Testes cobrem pares válidos; ID/hash divergentes; desconhecidos; duplicados;
ausentes; campos incompletos e tipos malformados. Um servidor exclusivamente
loopback percorre `LiveExecutor → S41 spawn/IPC → HttpTransport → completion →
parser` com allowlist não vazia. A rota offline completa preserva A05/A06/A08,
offsets, negação, paradas por irrelevância/abstenção, dependentes `SKIPPED`,
persistência exclusiva e reabertura. Respostas são controladas e não constituem
inferência real. A correção altera fingerprints de software/prompt e invalida os
planos v4 prospectivamente; recibos v4 permanecem intactos.

## Sessão LIVE v3 consumida e continuidade histórica

A janela v3 iniciou às 16:30 UTC de 24/10. Recuperação, scheduling, watchdog,
start, SSH/IAP, readiness, guest e shutdown foram governados por S41/S42/S43.
Preparação e retrieval tiveram sucesso, e dois trechos foram incluídos na mensagem
A05. O wrapper operacional privado não possuía guarda de entrypoint; o processo
`spawn` o reimportou e falhou fechado ao reencontrar o audit já criado. Um slot foi
consumido, sem resposta, usage, citação ou envio ao endpoint confirmados. Estados:
A05 `OPERATIONAL_ERROR/EXECUTOR_FAILED`; A06/A08 `SKIPPED`; sessão `ABORTED /
GRAPH_INCOMPLETE`; shutdown `TERMINATED` confirmado também por readback externo.

Os marcos abaixo documentam o plano anterior consumido e não constituem nova
autorização.

Proposta anterior do responsável: **24/10/2026 às 14h BRT (17:00 UTC)**,
até 40 minutos/US$ 1,00, até três chamadas A05/A06/A08 sobre **uma** entrada
autoral, zero retry/fallback. Três slots de tarefa não são três documentos.
Irrelevância, abstenção ou falha podem impedir os nós seguintes: registrar alcance
parcial, nunca inventar três sucessos. O grant novo abrange documento, contexto e
saídas intermediárias; o grant histórico de classificação isolada não é reutilizado.

Configuração candidata: gpt-oss-20b, GGUF/runtime históricos fixados em S37/S41;
temperatura 0, seed 37, saída máxima 1024 tokens/chamada, contexto esperado 32768,
JSON object, reasoning low/deepseek conforme adapter existente. Timeout HTTP 180 s,
worker até 185 s, três chamadas, teto total 60000 tokens; reserva conservadora por
bytes antes de chamar e usage validado depois. Sem tokenize remoto adicional.
Porta local 8080 → guest 8080 por SSH/IAP/loopback, Bearer privado.

| Marco proposto UTC | Função |
| --- | --- |
| 17:00:00 | Início mínimo; nenhuma antecipação automática |
| 17:33:30 | STOP principal; reserva de 300 s até terminationTime |
| 17:38:30 | Deadline S41 / GCE STOP / watchdog independente |
| 17:40:00 | Teto rígido administrativo, 2310+30+60=2400 s |
| 17:45:00 | Só acompanhamento de incidente, nunca extensão de sucesso |

S41 é conservador: seu COMPLETE exige fechamento dentro de seu próprio deadline,
anterior ao teto administrativo de 17:40. Isso não amplia a janela. Antes de cada
chamada exige tempo suficiente; shutdown pertence ao finally de S41. Timer guest
de 55 min é complementar, não substitui GCE STOP. Perda do host/rede e falha guest
continuam riscos residuais; readback de TERMINATED é obrigatório.

Dois atos humanos independentes: recuperação do scheduling consumido, e sessão
gerativa com adoção do grant/plano/hash. Aprovação da sessão projeta S49, S42 e S43
sem ampliar escopo. `s49.operational.preflight` é leitura, exige aprovações efetivas,
output/audit irmãos novos, software/firewall/identidade/concorrência/credenciais e
lease. `execute(enable_live=True)` usa guard S43 e workflow S41; o bootstrap
versionável exige flag explícita e todos os mesmos artefatos/autorizações.
Recuperação usa exclusivamente o guard S43 e seus recibos. Dossiê não é aprovação.

Tarifa atual não foi consultada nem faturamento alterado. Limite prospectivo de
compute/outros US$ 0,70 + margem US$ 0,30 é proposta para aprovação, não cotação nem
custo observado. Estimativa monetária permanece incompleta sem tarifa vigente.
Custo = horas faturáveis × tarifa aplicável + custos incrementais de disco/rede;
tokens não são cobrança de API comercial. Orçamento GCP não é corte instantâneo.

## Aceite AC01–AC17 e fronteiras acadêmicas

| AC | Escopo | Evidência atual | Estado | Limitação / dependência final |
| --- | --- | --- | --- | --- |
| AC01 | Mesmo StateGraph | `s48.graph.execute`/S42 e testes S49 | PASS offline | Não comprova LIVE |
| AC02 | Contratos A05/A06/A08 | parsers S37-v2/S43/S49 | PASS offline | Qualidade científica pendente |
| AC03 | Recuperação S48 | índice/refs/contexto reabertos | PASS offline | Benefício RAG não medido |
| AC04 | A05 | uma chamada LIVE v4; saída rejeitada; contrato v2 passa spawn/loopback | PASS offline da correção | Resultado A05 LIVE válido pendente |
| AC05 | A06 | extração SIMULATED validada em filho `spawn` | PASS offline | Pode ficar SKIPPED por rota legítima |
| AC06 | A08 | frases literais completas em filho `spawn` | PASS offline | Não é paráfrase nem S33 |
| AC07 | A07/A09 | normalização e revisão sem score/alerta | PASS offline | Sem score científico |
| AC08 | Proveniência RAG | v4 comprova envio; contrato v2 separa allowlist/citado/validado | PASS instrumental | Citação v4 inválida; benefício não medido |
| AC09 | Persistência | criação exclusiva, hashes físico/lógico | PASS offline | Sem exactly-once distribuído |
| AC10 | Reabertura | processo independente sem agentes | PASS offline | Direitos/revogação ainda exigidos |
| AC11 | Rotas/falhas | inválido, timeout, cancelamento, morte e IPC | PASS offline | Falha continua fail closed |
| AC12 | Lifecycle S41 | três PIDs reais, Pipe, guard e cleanup | PASS offline | Não abre VM/endpoint |
| AC13 | Plano/grant/autorização | gates exercitados com TEST ONLY | PASS estrutural | Nova aprovação real PENDING |
| AC14 | Geração no grafo | v4 A05 respondeu, mas referência foi rejeitada | PARTIAL LIVE | A05 válido e A06/A08 pendentes |
| AC15 | Encerramento da sessão v4 | recibo e readback `TERMINATED` | PASS operacional v4 | Não convalida conteúdo |
| AC16 | Privacidade/integridade | `data/*` ignorado; segredos fora do diff | PASS offline | Repetir auditoria antes de publicar |
| AC17 | Fronteira científica | estados/gates preservados | PASS | Avaliação científica NOT PERFORMED |

S43-P operacional resolvido; S41 LIVE isolado comprovado; nenhum desses resultados
antecipa LIVE S49. Protocolo A autorizado metodologicamente, não executado;
Protocolo B condicional, guia NOT FROZEN, validação humana pendente, SCI-Q01–Q09
preservadas, avaliação científica NOT PERFORMED. Nenhum ganho RAG demonstrado.

Autorizações v3 e v4: `CONSUMED`. Estado de qualquer autorização futura:
`PENDING`. Estado consolidado: **S49 CONTEXT REFERENCE FIX VERIFIED OFFLINE /
READY FOR NEW LIVE AUTHORIZATION**, nunca `S49 LIVE VERIFIED`.

S50 poderá consumir a consulta do novo envelope em tarefa própria; S51 depende
dos gates humanos/direitos/referência. Demonstração com documentos reais continua
dependente de admissão e autorização específicas, sem usar os oito/60 históricos.

[Auditoria final direcionada e matriz de gates](s49-final-readiness-audit.md).

## Diagnóstico prospectivo pós-v10

A v10 encerrou com uma tentativa lógica A05 e `ContractError/EXECUTOR_FAILED`,
A06/A08 SKIPPED, shutdown confirmado. O erro específico não foi preservado; não
há comprovação individual de spawn, POST ou resposta. A investigação e seus
limites estão na [auditoria pós-v10](s49-final-readiness-audit.md#pós-v10--investigação-forense-e-diagnóstico-prospectivo).

Novas sessões utilizam `diagnostics/` privado no output do supervisor: eventos
append-only com plano, tentativa, agente, etapas, PID/exit code, erros permitidos,
status HTTP e usage observado. O recibo é independente do bundle de resultado;
sua presença não comprova sucesso. `s49.diagnostics.verify()` reabre os hashes
sem executar agentes. `s49.verification.inspect()` exige diagnóstico íntegro e
vinculado para resultados LIVE novos. Nenhum evento contém mensagens livres,
credenciais, prompts ou respostas. Estados do transporte representam observações,
nunca inferências de recebimento no backend. Os defaults S37/S41 permanecem sem
observer; modelos, prompts, parâmetros, parser e rotas científicas não mudam.

Falha de armazenamento pode deixar journal parcial; isso é limite explícito e
não permite sucesso ou retry. A autorização permanece consumida. Fingerprints
novos exigem planos novos; a v10 é reaberta somente com software original.

## Diagnóstico prospectivo pré-grafo após v11

O executor habilita o suplemento privado S41 `lifecycle.json`, vinculado ao plano
e ao recibo, distinguindo primeira falha e encerramento. A auditoria S42 existente
registra marcos limitados antes do grafo. Ausência do suplemento significa
NOT_RECORDED; nunca comprova causa ou integridade completa. Recibos históricos
continuam exigindo seus verificadores originais. TERMINATED observado depois do
deadline não é sucesso dentro da janela. A reserva GCE de 90 s foi insuficiente
na v11; a [análise e proposta de margem](s49-pregraph-forensic-v11.md) devem ser
revisadas antes de novos planos e autorizações. Não há retry nem promoção científica.
