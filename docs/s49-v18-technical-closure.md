# S49 v18 — fechamento técnico e limites científicos

**LIVE CONVERGENCE VERIFIED / GRAPH COMPLETE / VM TERMINATED / SCIENTIFIC
EVALUATION NOT PERFORMED.** Evidência restrita a uma entrada sintética autoral,
em 29/10/2026. A05, A06 e A08 executaram no mesmo LangGraph S42/S48, com
supervisão S41/S42/S43 e parser estrito. Não conclui a arquitetura inteira do TCC.

## Baseline e reabertura independente

Software executado: commit `edaa7574215439937a13e4a43772b398140a14fa`, fingerprint
S49 `ea17cb23e441fc5939d1c6dd719d3faac89b3b11c612fb99a0b2973ece001083`.
Modelo `gpt-oss-20b`, temperatura 0, seed 37, saída máxima de 1.024 tokens por
chamada, HTTP 180 s, worker 185 s e teto total de 60.000 tokens. Nenhum parâmetro,
parser, prompt ou componente de produção foi alterado neste fechamento.

`s49.verification.inspect` reabriu o recibo S41, lineage, hashes, grafo e journals.
`s49.workflow.reopen` revalidou o resultado; `s49.checkpoints.reopen` usou o plano
materializado do grafo, vinculado ao prospectivo; `s49.observer.verify` confirmou
o registro final. O campo histórico `session.shutdown=PENDING` do plano do grafo
não é a conclusão operacional: esta depende do recibo S41 e do readback GCP.

| Evidência | SHA-256 lógico verificado |
| --- | --- |
| Grafo | `a3589742202bca16a81e37ed68086a12c9646ae2ad1e7dc66ab1b70de271bbc9` |
| Recibo S41 | `b740a97f52d59eb568f8e98cbce6b0f52899cf7dbb8a42b87d1b6134ce0e2b24` |
| Checkpoint A05 | `da2fca50db66cd611968c19c88fb8bd017992c3bb174aef3fb361953713ae469` |
| Checkpoint A06 | `506ac5781322c10040e79b0d8cc1d1671754a16326e5d900c2a3330cd6aec02e` |
| Checkpoint A08 | `668580bc5502abc9e10dc26c1681b016368d9743cac86b76f7e498942c90ec8c` |
| Verificação independente original | `8db58623c7f26ec85c5d4d1cbfa902606cc79caed3d8c45c860d4d40ab27723b` |

Os quatro recibos reais foram serializados e validados antes da execução; o
marcador de consumo permanece preservado. Revalidar sua vinculação histórica
não os torna reutilizáveis. O inventário deste fechamento cobre 259 arquivos
originais v18; os inventários de 208 arquivos v16 e 24 v17 também foram conferidos.
Recibos, completions, checkpoints, journals e textos permanecem privados.

## Observações da sessão

| Agente | Resultado contratual | Tokens entrada/saída | Latência observada |
| --- | --- | --- | --- |
| A05 | SUCCEEDED, relevant/classified, uma evidência | 2.897 / 262 | 132,242252 s |
| A06 | SUCCEEDED, quatro menções, um evento | 2.314 / 396 | 109,946758 s |
| A08 | SUCCEEDED, resumo extrativo com uma evidência | 3.182 / 200 | 131,937766 s |

Três chamadas LIVE, 8.393 tokens de entrada e 858 de saída: **9.251 tokens**.
Latência acima é o intervalo registrado entre `request_sent` e `response_body`,
não tempo puro de GPU. Usage foi contado uma vez por chamada, sem somar novamente
os eventos `worker_result`. Zero retry de geração e zero fallback. A prontidão
SSH teve sondagens transitórias dentro do contrato, distintas de retries de geração.

START_INTENT às 13:00:45 UTC, RUNNING às 13:01:04, SSH/HTTP verificados às
13:02:47 e guest às 13:03:08. Grafo persistido às 13:09:26. O recibo S41 encerrou
às 13:11:49, com duração de 666,428511 s; o readback independente ocorreu às
13:12:23. Ambos antecedem o teto de 13:40. Essa duração inclui o envelope S41,
não representa exclusivamente inferência nem carregamento do modelo.

Observador íntegro, `SUPERVISOR_REPORTED_FINISH`; supervisor `COMPLETE` e
`TERMINATED`. O readback pós-v18 voltou a confirmar TERMINATED, zero operações
pendentes e firewall esperado. Scheduling residual de 13:36 UTC/STOP preservado:
fingerprint `f62368ad7550503d34c86abdac9cd2ab885c9f1b30e348082b5ffdbc3bfc2a65`.
Recuperação depende de plano S43 e autorização A própria; este fechamento não a executa.

Readback de 29/10 às 13:39:57 UTC confirmou novamente esses gates após expiração
do prazo residual. Recovery Plan canônico preparado e reaberto, sem aprovação
efetiva ou mutação. Antes de executá-lo, identidade, concorrência, scheduling e
firewall exigem nova observação. A validação histórica do bundle, no instante
original de início S41, passou pelos vínculos das quatro aprovações e rejeitou
corretamente sua reutilização com `S49_AUTHORIZATION_ALREADY_CONSUMED`.

Custo faturado não observado. A tarifa histórica registrada de US$ 0,26804568/h,
não reconfirmada, aplicada aos 666,428511 s resulta em aproximadamente US$ 0,04962
de compute. Não inclui disco/rede/impostos nem comprova custo incremental total.
O orçamento planejado de US$ 1 não é corte automático de faturamento.

## RCA do resumo CLI

Em `s49.operational_driver.run`, `execute()` devolve o recibo S41. A CLI lê
`result.get("result_sha256")`, mas esse campo não pertence ao schema do recibo;
o resultado é inevitavelmente `null`. `GraphWorkload` já persistiu o fingerprint
do grafo em `graph-reference.json → result.result_sha256`. O verificador confirma
essa referência contra `fingerprint(reopen(output / "graph"))` e confirma o hash
do arquivo de referência dentro do recibo S41. Portanto, o hash estava disponível
antes da apresentação; o defeito é de projeção do resumo, sem perda de evidência.

Reprodução offline: a fronteira `execute` foi substituída somente pelo recibo
original selado; `run` retornou COMPLETE/3/TERMINATED/null, enquanto o grafo e
sua referência concordaram no hash acima. Nenhuma operação LIVE foi repetida.
Fingerprint lógico serializa o conteúdo canônico; SHA-256 dos bytes do arquivo
selado inclui envelope/formatação. Não são intercambiáveis, e o `logical_sha256`
do recibo S41 tampouco é o fingerprint do resultado do grafo.

Correção mínima proposta para tarefa própria: depois da verificação canônica,
projetar explicitamente o hash do grafo da referência validada, mantendo `null`
somente quando nenhum grafo tiver sido produzido. Testes deverão cobrir COMPLETE,
aborto pré-grafo, grafo parcial validado, referência ausente/adulterada e distinção
entre hash lógico e hash de arquivo. Ausência inesperada ou corrupção em COMPLETE
deve falhar, nunca fabricar hash. Não se alterou produção para corrigir o resumo
nesta tarefa; assim os verificadores e fingerprints originais permanecem iguais.

## Alcance do marco e continuidade

Execução real, conformidade contratual e conclusão end-to-end foram demonstradas
para uma entrada. Isso não estima precision/recall, factualidade humana, benefício
causal do RAG ou utilidade epidemiológica. A08 é seleção extrativa orientada por
modelo, não paráfrase abstrativa nem simples repetição do método histórico S33.

RAG forneceu contexto com proveniência controlada; evidência primária continua
literal no documento preparado. A09 continua pendente de validação e revisão
humana; a v18 não calibra prioridades nem autoriza alertas. Coleta, preparação,
normalização, persistência, interface e governança têm escopos próprios.

Próximos gates: autorização A para recuperar o scheduling consumido; revisão da
[proposta de avaliação pós-v18](scientific-evaluation-post-v18-proposal.md);
checkpoint humano S45 e direitos individuais; autorização operacional separada
para qualquer experimento. Publicação deste fechamento requer autorização Git/CI.
