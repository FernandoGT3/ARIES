# P0-B2 v8 — fechamento técnico, administrativo e continuidade do TCC II

**TECHNICALLY AND ADMINISTRATIVELY CLOSED / SCIENTIFIC EVALUATION NOT
PERFORMED.** A sessão privada `p0-b2-live-20261105T193000Z-v8` comprovou uma
execução governada de A05 → A06 → A08 sobre uma fixture autoral. A Recovery A v2
removeu depois o scheduling STOP expirado e restabeleceu a baseline administrativa.
Este marco amplia a evidência operacional do P0-B2; não substitui nem reclassifica
a [convergência S49 v18](s49-v18-technical-closure.md) de 29/10/2026.

## Evidências reabertas

A sessão foi reaberta com `s49.verification.inspect` do software produtor no
commit `96a6499dce86eb84f95a3edccffaabf211e2a695`. O verificador corrente rejeita
corretamente o plano histórico com `S49_PLAN_MISMATCH`, pois o fingerprint mudou;
isso não é evidência de adulteração. A reabertura pelo produtor confirmou recibo,
lineage, journal, lifecycle, checkpoints, resultado do grafo e shutdown.

| Evidência | Resultado observado |
| --- | --- |
| Sessão | `COMPLETE`, provenance `LIVE`, três chamadas |
| Grafo | `COMPLETE`; SHA lógico `aff525c56e3c73615b6512f0c9514af84c61fda3a1e2084e3ed1455496398f03` |
| A05 | `SUCCEEDED`; 3.699 entrada + 207 saída = 3.906 tokens |
| A06 | `SUCCEEDED`; 3.227 entrada + 435 saída = 3.662 tokens |
| A08 | `SUCCEEDED`; 3.986 entrada + 191 saída = 4.177 tokens |
| Total | 11.745 tokens; zero retry e zero fallback |
| Lifecycle | verificado; shutdown `TERMINATED` |
| Ciência | `scientific_evaluation=NOT_PERFORMED` |

O contrato `s49-explicit-source-fields-v3` foi satisfeito nessa fixture. A06
persistiu quatro menções e um evento `resistance_detection` com estado
`TEXTUAL_CANDIDATE_NOT_CONFIRMED`, negação explícita e incerteza `not_detected`.
A08 preservou a negação na unidade literal observada. Esses fatos demonstram
conformidade contratual do caso, não factualidade clínica, acurácia epidemiológica
ou superioridade do prompt v3.

A estratégia MultiQuery/RRF usou `rrf_k=60`, uma consulta efetiva, três hits e
três chunks incluídos. Com uma única consulta não houve fusão entre rankings de
consultas distintas. O contexto foi recuperado e consumido pelos três agentes,
mas este ensaio não identifica benefício causal do RAG.

## Encerramento administrativo

A Recovery A v2 foi executada uma única vez pelo executor independente publicado
no commit `6bc298a1ed7d458908cf615350f099564ca61cdf`.

| Gate | Evidência observada |
| --- | --- |
| Plano | `609c5fa155f16dcc4adb64fdb1dab20ae5b149c2f2f3e7771c93a5489a9e8fac` |
| Claim | persistido antes da intenção; máximo de uma mutação |
| Intent | `CLEAR_EXPIRED_SCHEDULING`, persistido antes do comando |
| Consumo | autorização A consumida antes da mutação |
| Comando | uma mutação, cliente `ACCEPTED`, zero retry |
| Resultado | `RECOVERED`; SHA lógico `accb52956e98d33729b49781b7fad5d3a350c87ea9ae404f968a31c93a09f420` |
| Manifesto | `d1ac040cf2d62865ba15916329668058ed1aa306f3eea9fa04b893c68ace4eb2` |
| Estado final | VM `TERMINATED`, zero operações pendentes |
| Scheduling | baseline limpa `b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373` |
| Firewall | preservado em `bb298e7033e7823aad0a8935524f7b750cc442d752057b821eea060472471254` |

Não houve START, STOP, SSH/IAP, inferência ou segunda tentativa durante a
recuperação. A autorização administrativa está consumida. Os pacotes privados da
v8 e das revisões anteriores permanecem imutáveis e fora do Git.

## S49 v18 e P0-B2 v8

| Dimensão | S49 v18 — 29/10/2026 | P0-B2 v8 — 05/11/2026 |
| --- | --- | --- |
| Papel histórico | primeira convergência LIVE A05 → A06 → A08 comprovada no ARIES | marco P0-B2 governado posterior |
| Entrada | uma entrada sintética autoral | fixture autoral com três fontes contextuais sintéticas |
| Software | commit `edaa757…`; fingerprint `ea17cb23…` | produtor `96a6499…`; contratos prospectivos posteriores próprios |
| Resultado | três agentes `SUCCEEDED`, grafo `COMPLETE` | três agentes `SUCCEEDED`, grafo `COMPLETE` |
| Tokens | 9.251 | 11.745 |
| Recuperação | contexto S48 com proveniência controlada | MultiQuery/RRF opt-in, uma consulta efetiva e três hits |
| A06 | contrato e prompt da v18 | `s49-explicit-source-fields-v3` |
| Administração | shutdown verificado; scheduling residual preservado no fechamento | shutdown verificado; Recovery A v2 concluiu baseline limpa |
| Ciência | `NOT_PERFORMED` | `NOT_PERFORMED` |

As sessões diferem em software, prompt, contrato, entrada, contexto e envelope
operacional. A diferença de tokens ou o sucesso único da v8 não permite concluir
superioridade, melhora de qualidade ou maior robustez científica.

## Limites científicos preservados

- `scientific_evaluation=NOT_PERFORMED`.
- O evento A06 continua `TEXTUAL_CANDIDATE_NOT_CONFIRMED`.
- A preservação de negação por A08 foi observada somente nessa fixture.
- As quatro menções extraídas permanecem lexicais, com `normalized=null`.
- MultiQuery/RRF não fundiu consultas distintas nesse ensaio.
- Benefício causal do RAG e acurácia epidemiológica não foram avaliados.
- A09 não foi promovido, calibrado nem autorizado a emitir alertas.
- Não existem precision, recall, F1, métrica clínica ou conclusão epidemiológica
  deriváveis desta execução.

## Matriz funcional atualizada do TCC II

`IMPLEMENTED` descreve capacidade executável no alcance indicado; `PARTIAL`, uma
fatia real ainda sem a integração/abrangência requerida; `PLANNED`, contrato ou
roadmap sem fluxo funcional correspondente; `BLOCKED`, dependência externa ou
decisão ausente que impede a próxima demonstração.

| Frente | Estado | Evidência e limite atual |
| --- | --- | --- |
| Admissão e integração de documentos reais elegíveis | **PARTIAL** | O mecanismo de admissão, PREPARE, composição e reabertura é `IMPLEMENTED`; a execução funcional com fixtures autorais é `IMPLEMENTED`. A execução efetiva sobre documentos reais elegíveis não é demonstrada por este fechamento, e a validação científica permanece `NOT_PERFORMED`. P0-B1-D preserva preparos e artefatos privados, sem promover PROCESS/LIVE, transmissão ou generalização para novas fontes. |
| A09 consultivo | **PARTIAL** | Baseline e projeção conservadora existem, com `NEEDS_HUMAN_REVIEW`, score nulo e `alert_authorized=false`; falta integração de apresentação/revisão sobre os resultados consolidados e validação de critérios. |
| Monitoramento temporal | **PLANNED** | Metadados temporais e controles operacionais S41/S43 existem, mas não há scheduler funcional de coleta, comparação longitudinal ou detecção temporal. Scheduling de segurança da VM não é monitoramento epidemiológico. |
| S50-A — consulta e portal | **PARTIAL** | Frontend e projeções read-only existem separadamente; falta adapter para a projeção persistida P0-B1/P0-B2, aplicação integral de direitos de exibição e consulta sem reprocessamento. |
| S50-B — feedback humano auditável | **PARTIAL** | Contratos e pacotes privados de anotação existem; faltam identidade/autenticação, endpoint append-only, vínculo UI e auditoria funcional de escrita. |
| S51-A — preparação metodológica | **PARTIAL** | Protocolo A e limites estão documentados e verificados offline; S51 permanece `NOT_CONSTITUTED`, sem manifesto congelado, conjunto admitido e referências elegíveis. |
| S51-B — avaliação exploratória | **BLOCKED** | Depende do fechamento de S51-A, direitos, referências compatíveis e autorização própria. Nenhuma avaliação científica foi executada. |

## Sequência mínima priorizada

1. **S50-A — adapter read-only.** Consumir a projeção persistida existente sem
   reprocessar, aplicar direitos de exibição e mostrar status, evidências, RAG,
   limitações e A09 consultivo. É local, reutiliza componentes prontos e torna a
   integração demonstrável para banca/usuários.
2. **A09 consultivo no portal.** Expor critérios e justificativas com score nulo,
   revisão obrigatória e `alert_authorized=false`. Depende da projeção S50-A, não
   de nova inferência LIVE.
3. **S50-B — feedback append-only autenticado.** Vincular identidade, decisão,
   versão e resultado persistido. Feedback não altera automaticamente prompt,
   modelo, resultado ou gold.
4. **Monitoramento temporal mínimo.** Implementar coleta/entrada agendada local
   apenas para fontes e direitos já definidos, com idempotência, versões e
   observações de mudança. Não acoplar ao scheduler administrativo da VM.
5. **S51-A — constituir o Protocolo A.** Congelar manifesto, referências, direitos,
   exclusões, software e denominadores. Separar fixtures controladas de documentos
   reais sem referência.
6. **S51-B — executar avaliação exploratória.** Calcular métricas somente onde a
   referência for válida; nos demais itens, relatar cobertura operacional,
   conformidade, falhas, latência e análise qualitativa limitada.

S50-A, A09 e a maior parte de S50-B podem avançar localmente sem GCP. O
monitoramento temporal depende de fontes/direitos, mas não exige inferência LIVE.
S51-B permanece o último incremento porque depende da constituição metodológica e
dos dados, não apenas de código.

## Gates antes de novos dados ou geração

Antes de processar outro documento real: identidade e versão da fonte, direitos por
operação/finalidade, hash do snapshot, escopo textual, grupo de duplicidade,
inventários e isolamento, manifesto congelado, software/configuração e decisão
humana da fase. PREPARE, INDEX, PROCESS_SIMULATED, DISPLAY e TRANSMIT continuam
permissões independentes.

Antes de nova geração LIVE: direitos `PROCESS_LIVE` e `TRANSMIT` por artefato e
destino, projeção governada, contador exato, limites de tokens/caracteres/tempo,
dossiê temporal novo, quatro autorizações B, preflight canônico, baseline cloud
limpa, scheduling/watchdog, autorização LIVE exclusiva e shutdown independente.
Nenhuma evidência ou autorização consumida da v8 pode ser reutilizada.

Antes de S51: protocolo/manifesto congelados, referência compatível, direitos,
separação de grupos, denominadores definidos e autorização própria. Documentos
reais sem rótulo não sustentam precision, recall ou F1.
