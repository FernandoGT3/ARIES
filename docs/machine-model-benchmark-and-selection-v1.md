# S28 — benchmark local prospectivo e decisão de executor

Contrato: ADR-036 em [decisões](15-decisions.md). Predecessores:
[S26](machine-executor-and-model-selection-v1.md) e
[S27](machine-executor-candidate-provisioning-v1.md). Alcance: P4-01B,
FR-003/RR-006, rastreabilidade e reprodutibilidade; nenhuma validação científica.

## Método registrado antes das respostas

O baseline publicado é `68485602343ed2f275d23966f6d4590b680c75fd`.
S27 implementation `e7a6171` e plano externo
`c49402154b91508771eb0117d5d8c2c3081ce14ffc37b6549831ec914ee68c19`
permanecem imutáveis. A reabertura dos dois bundles S27 usa os bytes do software
original em cópia temporária; não regenera planos. Sua equivalência lógica não
implica igualdade histórica de bytes JSON.

O módulo novo `aries.model_benchmark` liga o software S28 à mesma lista S27 de
candidatos, configurações, prompt, schema, guia, protocolo e benchmark. O envelope
`machine-model-selection-execution-binding-v1` contém método S26/S27 com novo
binding de software, inventário local atualizado, probes, transporte e política de
escalada. O método interno continua `NOT_FROZEN` como tipo histórico; quem atesta o
congelamento concreto S28 é o envelope e sua âncora externa, nunca esse campo isolado.
Não reinterpreta os contratos antigos nem modifica sua aceitação.

O driver reutiliza o adapter do port MachineExecutor S27 para descriptor/configuração
e preflight de artefatos; a invocação dos casos fica encapsulada no transporte S28.
O método `infer` S27 continua restrito ao probe original. Não habilita import de
MachinePass nem altera o port histórico.

Dois candidatos oficiais Q4_K_M: SmolLM2-1.7B-Instruct e Qwen2.5-1.5B-Instruct;
llama.cpp b11429 CPU, mesmos digests S27. Cada um executa os 20 casos S26, sementes
11/29/47 e duas repetições: 120 tentativas, total 240. Ordem canônica dos candidatos
já congelada; um processo por tentativa, um candidato por vez. Sem retries, reparo,
novos exemplos, ajuste de prompt, busca de parâmetros ou consulta aos 60.

Antes dos casos: testes com processos mockados → probe técnico da esfera/cubo
(distinto dos 20 e dos 60) nos dois modelos → verificação → nova âncora → replay
canônico em outra pasta. Mudança do software vinculado exige nova versão/âncora
antes de executar; não se recalculam hashes para esconder uma alteração posterior.

## I/O, isolamento e limites de medição

Processos bubblewrap: namespaces novos, `/usr`, runtime, um GGUF e somente a entrada
sintética atual montados read-only; `/dev` e `/tmp` isolados. Sem mount do repositório,
`/home`, corpus ou saídas anteriores. Cada processo verifica interface `lo` e tentativa
externa bloqueada com ENETUNREACH; esta prova de bloqueio não envia documentos.
Timeout 300 s, encerramento do grupo em timeout/cancelamento, sem nova tentativa.
Falha de isolamento interrompe a operação; não autoriza fallback.

Cada `s28-process-evidence-v1` preserva stdout/stderr, hashes, argv, códigos de saída,
resposta após remoção exclusiva do terminador conhecido do CLI, proveniência S26,
CPU user/system e peak RSS medidos via rusage. JSON inválido permanece inválido.
Ausência de EOG é falha operacional, não uma resposta negativa. Tokens não medidos
ficam null. Nenhum raciocínio oculto é solicitado ou registrado como explicação.

**Limitação prévia:** a instrumentação CPU não mede VRAM. O campo permanece
`null / UNKNOWN`, nunca zero inferido. O método S26 já exclui candidato com evidência
de custo ausente; S28 preserva essa regra. Portanto, nesta instrumentação, erro de
medição pode impedir elegibilidade mesmo com respostas semanticamente corretas.
O relatório deve separar essa exclusão dos erros efetivamente observados nos casos;
não é demonstração de inferioridade científica ou de necessidade de modelo maior.
Agregados canônicos de custos permanecem null quando incompletos, embora as
observações individuais de RAM/tempo/CPU sejam conservadas.

## Aceitação, verificação e escalada prospectiva

Aceitação S27 precede ranking: zero critical/malformed/failures/classification_errors/
needs_review_mismatch_count/evidence_errors/rationale_errors e gates/proveniência
válidos. `needs_review_mismatch_count` compara predição com o esperado; abstenção
correta não é erro. Ranking lexicográfico e desempate por candidate_id permanecem
iguais. Nenhum elegível implica `NO_ELIGIBLE_WINNER`, winner=null; não se escolhe o
"menos ruim". Os testes de ranking/aceitação S27 continuam aplicáveis.

Verificador S28 não chama driver, builders, selectores, accepts ou evaluate_runs.
Reabre arquivos privados, confere stdout contra resposta, refaz parsing/erros,
proveniência, estabilidade, custos, aceitação e ordem. A execução do comando verify
bloqueia essas funções e rede. Recibo retém hashes externos dos arquivos de tentativa;
âncora externa protege o plano contra alteração com hash externo recalculado. Hash
não autentica pessoa nem constitui timestamp de terceiro.

Política pré-especificada `machine-model-escalation-policy-v1`: vencedor elegível
mantém o vencedor e **não** dispara escalada. `NO_ELIGIBLE_WINNER` dispara a necessidade
de avaliar viabilidade de uma segunda fase; não há critério alternativo pós-hoc.
Preferência autorizada por gpt-oss-20b não é seleção: exige distribuição oficial
fixada, licença compatível, capacidade local demonstrada, preflight isolado, novo
conjunto/plano/versão e nova âncora **antes** de respostas. Sem capacidade ou sem
proveniência suficiente: `ESCALATION_REQUIRED_NOT_EXECUTED_NO_FORCED_WINNER`.
Não baixar/executar modelo maior apenas para forçar um vencedor. Evidências da primeira
fase permanecem separadas; não relaxar critérios, alterar fixtures ou retunar candidatos.

## Serialização e reprodução

Novos JSON usam UTF-8, sort_keys=True, ensure_ascii=True, separators=(',',':'),
allow_nan=False. Diretórios exclusivos 0700, arquivos exclusivos 0600; sem overwrite.
Manifestos lógicos excluem pasta/timestamp/recibo. Recibos externos contêm instantes
e digests de arquivos. Reordenar mapas ou tentativas não altera bytes do manifesto.
Reexecução de inferência não é replay: replay usa respostas preservadas, sem modelo.
O comando run recusa diretório existente; execução interrompida não é resultado completo.

Comandos opt-in e evidências: [development](development.md#benchmark-local-prospectivo--s28).
Nenhuma dependência nova; runtime Python stdlib. Probes e benchmark requerem suporte
Linux/bubblewrap e os artefatos privados S27, não necessários à suíte offline.

## Gates humanos e próximos passos

OQ-002 permanece PARTIALLY RESOLVED até decisão sustentada de executor/modelo.
Context gate dos 60 = PENDING: futuramente usar tokenizer real sobre prompt renderizado,
documento, schema/template e reserva de saída, contra contexto efetivo; nunca truncar.
S24 PENDING/Ready for Human Annotation=NO; guia READY FOR CALIBRATION/NOT FROZEN;
passes A/B NOT EXECUTED, labels reais NOT CREATED; anotação humana, agreement,
avaliação científica, Wilson, gold/splits/freeze e P5 não executados. S19 UNRESOLVED.

## Resultado local observado

As 240 tentativas foram executadas, reabertas e reproduzidas offline. Resultado
`571bb3b7034d80453673526ce44fed131051e6c4d055eb72a2c39119d2783f44`:
**NO_ELIGIBLE_WINNER**, conjunto elegível vazio, winner=null. Qwen 44/120 respostas
válidas; SmolLM2 0/120. Todos os processos retornaram sem timeout/crash; as respostas
inválidas violaram acoplamento label/needs_review ou validação de evidência.
O nome histórico `malformed` abrange essas violações, mesmo quando a sintaxe JSON
é válida. Respostas inválidas não recebem pontuação semântica: zero nesses contadores
não significa acerto. Tabela completa, custos observados e auditoria em
[development](development.md#benchmark-local-prospectivo--s28).

O gatilho de escalada foi satisfeito; segunda fase NOT EXECUTED. A pesquisa pública
de viabilidade ocorreu separadamente dos processos de inferência. O guia oficial
recomenda ≥16 GB de VRAM/memória unificada para gpt-oss-20b e admite CPU mais lenta
([OpenAI Docs](https://developers.openai.com/cookbook/articles/gpt-oss/run-locally-ollama)).
O inventário registrou 7,27 GB de RAM disponível, GPU Intel integrada e VRAM UNKNOWN:
capacidade suficiente não demonstrada, não prova de impossibilidade em outro host.
A licença Apache-2.0 é declarada na
[página oficial](https://developers.openai.com/api/docs/models/gpt-oss-20b), mas nenhum
artefato exato maior foi provisionado, verificado ou testado. Não foi incluído Llama.
Também permanece necessário resolver a medição de custos para que uma nova execução
possa atender ao contrato, sem converter UNKNOWN em zero por conveniência.

OQ-002 = PARTIALLY RESOLVED / ESCALATION REQUIRED. Resultados não demonstram
superioridade de gpt-oss-20b nem inferioridade geral das famílias menores; demonstram
reprovação dos dois artefatos nas condições congeladas deste benchmark. Sem commit,
push ou CI S28. Os demais gates humanos/científicos acima permanecem inalterados.
