# S51-B C1 — retomada governada em fronteira documental

Estado local: `C1_RESUMABILITY_READY_TEST_ONLY / C1_GENERATION_NOT_EXECUTED`.

O lote C1 pode ser dividido em incrementos contíguos na ordem congelada do E23.
Cada incremento TEST_ONLY reabre o manifesto, a autorização, todos os checkpoints
anteriores e o ledger SQLite antes de tocar o próximo documento. Um documento só
passa a compor o prefixo concluído depois que seu resultado e seus claims finais
são selados em um checkpoint encadeado ao anterior.

## Garantias de retomada

- A ordem documental é copiada do corpus congelado e não admite lacunas, saltos,
  substituições ou coexistência de versões.
- Resultados concluídos não são reexecutados. A sessão seguinte começa no primeiro
  rank sem checkpoint.
- O ledger continua sendo a fronteira exclusiva de tentativa e orçamento. Todo
  claim do ledger deve corresponder exatamente a um checkpoint selado.
- Claim sem checkpoint, checkpoint sem claim, estado não terminal, adulteração ou
  divergência de orçamento bloqueiam a retomada.
- A interrupção depois de `TRANSPORT_STARTED` não libera a tentativa e não cria
  retry. O documento afetado requer análise humana; o runner não repete a chamada.
- Checkpoints são feitos na fronteira de documento. Não existe retomada automática
  no meio de A05, A06 ou A08.
- O modo desta entrega é exclusivamente `SIMULATED`/TEST_ONLY. A função incremental
  não aceita autorização LIVE, evidência GCP ou executor real.

## Métricas da futura C1

O runner dispõe de uma observação sanitizada por tentativa: rank, identidade do
documento, agente, estado, duração retornada pelo executor, usage e `retry=0`.
Cada recibo incremental preserva essas observações. Na execução real, o envelope
operacional deverá registrar separadamente boot, readiness, túnel, transporte,
persistência, shutdown e confirmação independente. Esses tempos não devem ser
somados à latência de inferência como se fossem tempo de GPU.

## Base histórica e estimativa

As três medições LIVE existentes usam `gpt-oss-20b`, mas não são réplicas da C1:
S41-P executou somente A05 em três fixtures; S49 v18 e P0-B2 v8 executaram
A05→A06→A08 com entradas, prompts, contexto e versões de software diferentes.
As taxas agregadas observadas, calculadas como tokens totais divididos pelo
intervalo de request/response, variam de 24,73 a 41,78 tokens/s. Essa razão mistura
prefill e decode e serve apenas para planejamento.

Aplicada ao teto conservador de 1.575.382 tokens, a faixa produz 10,47–17,70 horas
de intervalos de inferência. Se cada um dos 23 documentos ocupar uma sessão GCP,
os envelopes observados acrescentariam aproximadamente 1,82–1,99 hora, totalizando
12,30–19,57 horas. À tarifa histórica não reconfirmada de US$ 0,26804568/h, isso
corresponde a aproximadamente US$ 3,30–5,24 de compute. Não inclui disco, rede,
impostos ou incidentes e não constitui preço, orçamento aprovado, SLA ou garantia.

O total real pode ser muito menor porque A06 e A08 são condicionais e o teto de
69 chamadas é conservador. Também pode divergir por comprimento dos prompts,
saída, cache, estado térmico, versão do runtime e envelope operacional. A primeira
execução C1 deverá recontar A06/A08 com upstream efetivo e atualizar a projeção
somente com observações do próprio lote.

## Pendências para LIVE

A retomada LIVE ainda requer planos temporais por sessão, autorizações próprias,
direitos vigentes, runtime físico, preflight exato, teto financeiro e integração
reviewada do coordenador incremental com os gates GCP. Esta entrega não cria
claims E23, não processa o corpus e não autoriza geração.
