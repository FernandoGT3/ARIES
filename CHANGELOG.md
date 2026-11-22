# Changelog

## Unreleased — TCC II E3-D, documentos reais do piloto no Briefing

- `extensions/briefing_catalog/pilot.py`: população `PILOT_DOCUMENT` em registro selado próprio,
  a partir da execução E3-C2 reaberta pelo leitor original; vínculos às fontes ChatGPT só por
  DOI/PMID observados (`identity_keys` e `_match` do E1, sem alteração); conflitos registrados;
  T3 e R2 só em diagnóstico operacional; verificação de equivalência do replay.
- `extensions/briefing_catalog/pilot_rights.py`: política privada de exibição com revogação,
  expiração, fundamento, finalidade, escopo e identidade conferidos na leitura; falha fechada.
- `demo/briefing/pilot.py`, `presentation.py`, `demo/s38/server.py`: rotas `/api/briefing/pilot` e
  `/api/briefing/pilot/document`; vínculos e contagens do piloto em campos próprios, sem mudar o
  significado dos indicadores E23; regra de vínculos ocultos estendida ao piloto.
- Frontend: aba "Piloto E3-B" com o rótulo obrigatório, análise por agente, botão a partir do
  reporte, filtro e cartão próprio; origem de consulta isolada.
- Testes: `tests/test_briefing_pilot.py` (27), 8 do frontend e 1 do proxy; fixture sintético
  `PhraseNotFound` documentando o comportamento atual do T3. Documento:
  `docs/tcc2-e3d-pilot-briefing-integration-v1.md`.

## Unreleased — TCC II E3-C1, prontidão da primeira execução real (offline)

- Preflight offline do piloto E3-B: perfil `22a33cb1…`, exclusões 23/79 sem coincidência,
  ambiente e ensaio REPLAY sintético com rede bloqueada (reabertura e replay determinístico).
- `e3_pilot`: status `COMPLETED_WITH_REJECTIONS` quando algum alvo tentado foi recusado, para que
  resultado parcial não apareça como execução integral.
- Procedimento E3-C2, modelo de autorização não executável, formato do relatório E3-C3 e matriz
  GO/NO-GO em `docs/tcc2-e3c-live-readiness-v1.md`. Nenhuma coleta LIVE.

## Unreleased — TCC II E3-B, estrutura do piloto PubMed (offline)

- `extensions/e3_pilot/`: coordenação mínima do piloto sobre o coletor PubMed A02, a ingestão
  ARIE/1, o grafo S42-M e o livro de análises da D4, sem coletor, parser ou grafo novos. Perfil
  versionado `e3b-pilot-v1` (lista fechada de 4 primários + 2 reservas, até 5 documentos,
  direitos por alvo e finalidade, só título/resumo/metadados, sem texto integral nem
  redistribuição); respostas brutas com SHA-256; conferência de PMID/DOI; deduplicação contra
  E23, inventário S51-A e o próprio piloto; reservas com motivo registrado; registro de escrita
  única, reabertura independente e detecção de adulteração. REPLAY por padrão; LIVE só com
  autorização vinculada ao hash do perfil, janela, teto de requisições e uso único.
- `tests/test_e3_pilot.py`: 40 casos com respostas autorais e rede bloqueada; consumo da
  autorização LIVE registrado no estado privado e identificação NCBI validada antes dele.
- Nenhuma coleta real, LLM, GCP ou alteração de D4/D4-S; desenho da população `PILOT_DOCUMENT`
  (só projetada) e diagnóstico da falha D4-S na CI em `docs/tcc2-e3-analytic-evidence-and-pilot-v1.md`.
- D4-S (`fdf66f4`): `systemd_calendar` lê a saída do `systemd-analyze` também em ambiente UTC
  e recusa saída vazia ou incompleta; corrige as 3 falhas do Quality.

## Unreleased — TCC II E3-A, evidências analíticas no Briefing

- Análise ARIES do documento no Briefing (`frontend/src/features/BriefingAnalysis.tsx`): A06
  com menções, eventos candidatos, negação, incerteza e trechos literais; A08 por condição (C0,
  C1-v2, variantes C1-v3) agrupado em aceito, vazio, rejeitado, incompleto, abstenção e não
  executado, sem exibir resposta rejeitada como resumo; A09 com motivo, critérios, suporte, score
  S34 e revisão não realizada. Reusa as rotas S51 e A09 existentes, que revalidam direitos;
  documento não exibível não dispara consulta.
- Temas por período (`period_themes`): dimensões de Saúde Única registradas pelo ChatGPT,
  destaque editorial e pertinência AMR do A05 só de documentos exibíveis, sem rótulo novo.
- Correção de rolagem horizontal no celular com termos longos do texto importado.
- E3-B: levantamento das 33 fontes e proposta de piloto PubMed (4 + 2 reservas), sem execução.
- Status de E1/E2 corrigidos para publicados (`2d0aa4c`…`0823349`).
- Documento: `docs/tcc2-e3-analytic-evidence-and-pilot-v1.md`.

## Unreleased — TCC II E1/E2, acervo ChatGPT consolidado e Briefing ARIES

- E1, `extensions/briefing_catalog/`: auditoria do pacote exportado do ChatGPT (checksums,
  manifesto, esquemas, IDs, chaves estrangeiras e contagens reproduzidas), catálogo SQLite de
  acréscimo com reportes, achados, fontes, documentos E23 e inventário S51-A, proveniência por
  registro e vínculos só por identidade exata (DOI, PMID, URL normalizada) ou `candidate_id`.
  Importação idempotente. Documento: `docs/tcc2-e1-acervo-catalog-v1.md`.
- E2, `demo/briefing/`: registro Briefing selado e determinístico que junta o catálogo às vistas
  existentes do portal (C0, C1-v2, C1-v3, A09), sem LLM e sem síntese global; rotas somente
  leitura `/api/briefing/*` em `demo/s38/server.py` e no proxy de desenvolvimento; página
  `/briefing` no frontend, reutilizando o detalhe S51. Documento: `docs/tcc2-e2-briefing-v1.md`.
- E2-F1: regra única de cobertura (`extensions/briefing_catalog/metrics.py`; 33 de 35 fontes
  citadas em reportes sem processamento ARIES, reconciliando o 32 da primeira leitura do E1);
  direitos de exibição do E23 revalidados a cada leitura do Briefing pela vista C0 do S51, com
  falha fechada; referências internas fora da API; pertinência AMR do A05 e dimensões de Saúde
  Única exibidas de forma descritiva; `SafeText` para Markdown importado sem HTML; avisos de
  completude. Registro regenerado em diretório novo.
- Auditoria de direitos nas três rotas `/api/briefing/*`: para documento E23 não exibível, a
  fonte pública ligada a ele fica indistinguível de uma fonte sem documento ARIES (política S51,
  seção 7) e as contagens públicas são recalculadas só com vínculos exibíveis; a referência
  externa pública continua exibível; testes de regressão e de igualdade com as contagens seladas.
- Testes: `tests/test_briefing_catalog.py` (16 + 1), `tests/test_briefing.py` (10 + 3),
  `frontend/tests/briefing.test.tsx` (9 + 6) e caso novo em `frontend/tests/security.test.ts`.

## Unreleased — TCC II D4-S, agendamento semanal em modo desativado

- `extensions/d4_scheduling/` (ADR-054): perfil `d4-schedule-profile-v1` (só replay da
  fixture autoral D4, `LIVE_COLLECT` recusado, um ciclo por disparo), slots de segunda,
  quarta e sexta pela manhã no fuso do perfil, diário de agendamento SQLite de acréscimo,
  trava `flock` não bloqueante, recuperação só do slot mais recente (`MISSED` para os
  anteriores, `ABANDONED` para execução morta), diretório exclusivo por execução e
  `d4_monitoring.cycle.run` com `max_cycles = 1` sobre o mesmo ARIE/1 e livro. CLI `run`,
  `status`, `next`, `check-calendar`, `render-units`.
- Modelos `aries-d4s.service`/`aries-d4s.timer` (`systemd --user`, `OnCalendar` com fuso,
  `Persistent=true`, `RestrictAddressFamilies=AF_UNIX`) apenas gerados em diretório privado;
  nada instalado, habilitado ou alterado no `loginctl`. `render-units` recusa o
  `profile.example.json`: a instalação exige perfil dedicado.
- `tests/test_d4_scheduling.py` (39), com comparação ao `systemd-analyze calendar`.
- Documentação: D4 seção 13 (arquitetura, `Persistent=true`, exclusão mútua, manual de
  instalação e remoção, critérios do teste real), FR-012, roadmap, rastreabilidade, estrutura
  acadêmica, ADR-054 e AGENTS. FR-012 segue parcial até disparo real comprovado.

## Unreleased — CI: gatilhos do Quality e workflow Docs

- `Quality`: `push` só na `main`; numa branch com PR aberta, o `pull_request` cobre cada
  push (antes, cada push gerava dois runs). Acrescenta `workflow_dispatch` para execução
  manual.
- `Quality` deixa de rodar quando a mudança é só em Markdown, exceto `frontend/**.md`
  (formatado pelo prettier) e os sete documentos congelados cujo hash o código e os
  testes conferem (guia e protocolo de classificação, Protocolo A v1/v2, pré-registro E1,
  protocolo e instruções Q-v2).
- Novo workflow `Docs` (até 5 min) para mudanças em Markdown: verificador de links e
  `git diff --check`. Jobs, testes e critérios do `Quality` inalterados.

## Unreleased — CI: timeout do job Quality em 60 min

- Job `quality`: `timeout-minutes` 45 → 60. O run `44102433636` (`1026bd0`, merge da PR #12)
  teve o `quality` cancelado duas vezes aos 45 min com o pytest em cerca de 97%, sem falha;
  o mesmo código passou duas vezes no `71dc202` (35 e 38 min). Job `frontend` inalterado.
- `pytest --durations=20`: só acrescenta o relatório dos 20 testes mais lentos; nenhum
  teste, verificação ou critério de aprovação foi alterado ou removido.
## Unreleased — TCC II D4, ciclo de monitoramento orquestrado em LangGraph

- `extensions/d4_monitoring/`: grafo LangGraph de ciclos (`start_cycle → acquire → admit →
  analyze → persist → wait | finalize`) com repetição limitada; coleta RSS por replay com
  hash fixado (ou coleta real opt-in), ingestão idempotente no ARIE/1, admissão por
  direitos, análise determinística pelo grafo S42-M inalterado como subgrafo, livro de
  análises SQLite de acréscimo, registro `d4-monitoring-cycle-v1` de escrita única,
  reabertura e CLI `run`/`reopen`. Sem LLM, GCP, notificações ou agendador.
- Auditoria pré-commit (18/11): ordem de persistência corrigida para resultados → recibo →
  livro (uma queda entre recibo e livro não confirma análise; a execução seguinte
  reanalisa — ao menos uma vez, nunca exatamente uma vez); documentados direitos (só replay
  de fixture autoral), saída S34 × A09 consultiva e semântica de persistência; demonstração
  repetida em diretório novo com os mesmos números, a anterior preservada.
- Consolidação (18/11): autorização demonstrada restrita à fixture autoral; critério de
  aceitação corrigido para o comportamento real do S42-M (irrelevante pode percorrer A06/A08
  e receber score S34 0); requisito de monitoramento às segundas, quartas e sextas pela
  manhã (`America/Sao_Paulo`) registrado e frente D4-S especificada (requisitos, comparação
  `systemd timer` × cron, critérios de aceitação), sem implementar nem ativar agendador.
- `tests/test_d4_monitoring.py` (23) e fixture autoral `tests/fixtures/d4/amr-news.xml`.
- ADR-053 em `docs/15-decisions.md`; contrato e demonstração em
  `docs/tcc2-d4-monitoring-cycle-proposal-v1.md`; estrutura acadêmica em
  `docs/tcc2-academic-structure-v1.md`. Requisitos (FR-001/012), roadmap,
  rastreabilidade e AGENTS atualizados.

## Unreleased — TCC II D3, demonstração funcional reproduzível

- D3-F1: `demo/s51/source_link.py` acrescenta `identity.original_url` ao detalhe S51
  (C0, C1-v2 e C1-v3) só quando o detalhe é exibível, depois de reabrir o corpus,
  conferir hash, identidade preparada e direito corrente; aceita só URL http(s) absoluta
  sem credenciais, devolvida como gravada. Fica fora das projeções assinadas pela A09-P2
  (`presentation.py`, `c1v2.py`, `comparison.py` inalterados). `demo/s38/server.py` aplica o
  enriquecimento na rota de documento; o frontend mostra "Abrir publicação original"
  (`safeUrl`, nova aba, `noopener noreferrer`) e o contrato rejeita URL em detalhe redigido.
- D3-F2: `data-label` na tabela-resumo da fila A09 (rótulos nos cartões do mobile).
- Testes: `tests/test_s51_source_link.py` (8); frontend em `s51.test.tsx`,
  `s51-c1v3.test.tsx` e `a09-queue.test.tsx`.
- `docs/tcc2-d3-demonstration-v1.md`: roteiro, comandos com variáveis de ambiente,
  verificações em navegador e limitações. Roadmap, requisitos, síntese e AGENTS
  atualizados: a regressão A09-P2 está corrigida pela ponte estrita (`321e00e`).

## Unreleased — A09-P2, compatibilidade histórica estrita de leitura

- Regressão: o PR #12 alterou `demo/s51/presentation.py`, parte da assinatura A09-P2,
  e o registro real `1bdbe092…` deixou de reabrir no `main` (fila A09-P3 bloqueada).
- `extensions/a09_consultative_compat/`: tabela `HISTORICAL_SOFTWARE` de trocas exatas
  aprovadas por manifesto; `derived.reopen_derived` aceita igualdade exata ou só essas
  trocas. Única entrada: `1bdbe092…` (arquivo do PR #12 e `derived.py`). Sem curinga;
  novas derivações inalteradas; registro e selos intactos.
- `tests/test_a09_p2_compat.py` (9 testes): regra pura, fixação da tabela, inércia de
  `SERVED_CONDITIONS`, deriva bloqueada sem aprovação, hash/manifesto/produtor errados,
  adulteração, direitos correntes e fila, novas derivações e registro real somente
  leitura (ignorado sem `data/`).

## Unreleased — TCC II, consolidação documental após a C1-v3

- `docs/s51-protocol-a-results-synthesis-v1.md`: síntese do Protocolo A no E23
  (C0, C1-v2, C1-v3), só por leitura dos registros publicados; conclusões separadas
  em sustentadas, exploratórias e dependentes de evidência adicional. Registra a
  derivação consultiva A09-P1/P2/P3 como evidência funcional posterior às condições.
- `docs/03-requirements.md`: status de FR-001/003/004/006/007/008/009/012 e
  RR-003/004/005/006 atualizados ao estado real, inclusive A09-P2 executada offline
  sobre C0 e C1-v2 e fila P3 no portal; decisões H2 (sem revisão humana, limitação
  declarada) e D4 (ciclo agendável mínimo) registradas.
- `docs/traceability.md`, `docs/14-roadmap.md` e `AGENTS.md`: linhas da C1-v3 e da
  síntese; plano de conclusão do TCC II reconciliado com a A09-P1/P2/P3 (PR #11) e a
  vista C1-v3 do portal (PR #12). Nenhum código, execução A09 ou resultado selado
  alterado.

## Unreleased — S51-PORTAL C1-v3, consulta read-only da r1 encerrada

- `demo/s51/c1v3.py` (`s51-c1v3-presentation-v1`): reabre o fechamento r1 (`e0c6dc5c…`),
  os fechamentos P·r1/A08-iso, as decisões e a revelação Q-v2 por hash. Reconstrói o
  conteúdo com `scripts/s51_c1v3_analysis.py::c1v3_conditions` sobre as respostas
  retidas e só mostra menções, eventos e trechos quando status e `result_sha256`
  coincidem com o selado; caso contrário, mostra só a estrutura. Sem inferência, GCP ou
  escrita nos pacotes privados.
- `demo/s38/server.py`: opções `--s51-c1v3-*` e condição `C1-v3` nos endpoints S51.
- Portal: vista "C1-v3 · r1 encerrada" em `/experiments`, com conclusão
  `NONE_ELIGIBLE_AND_SATISFACTORY`/`selected = null`, critérios, desenho P13/P10/P7,
  Q-v2 marcado como exploratório e não gold, e detalhe por documento e variante.
- Testes: `tests/test_s51_portal_c1v3.py` (6) e `frontend/tests/s51-c1v3.test.tsx` (9);
  layout em 204 combinações. Contrato em `docs/s51-portal-c1v3-integration-v1.md`.

## Unreleased — S51-B C1-v3, encerramento da r1 sob o E1 v1

- `docs/s51-c1v3-r1-results-v1.md`: relatório da primeira rodada (P·r1, A08-iso, Q-v2 A,
  B1-r1, B2-r1 e revelação). Resultado pré-registrado `NONE_ELIGIBLE_AND_SATISFACTORY`,
  `selected = null`; C1-v3 relatada como não bem-sucedida no E23; sem congelamento de
  configuração e r2 não executável sob o E1 v1. Registro canônico privado
  `data/s51-c1v3-r1-closure-v1/closure.json` (`e0c6dc5c…`), fora do Git.
- Notas de atualização nos registros A06, P·r1 e A08-iso apontando a avaliação concluída;
  AGENTS.md sincronizado. Nenhum código, protocolo, julgamento ou critério alterado.

## Unreleased — S51-B C1-v3, Q-v2 B1 sem itens A06 vazios

- `scripts/s51_c1v3_qv2.py` (`prepare_b1`): documento sem nenhum elemento A06 aceito em
  nenhuma condição deixa de virar item de julgamento B1, como manda a seção 5 do
  protocolo Q-v2 congelado. O documento continua nas condições (denominadores e classes
  do E1); A08, identidades, deduplicação, cegamento, validadores e selagem inalterados.
  Assinatura do motor: `bc318ee7…` → `436376bb…`; protocolo, instruções, script de
  análise e estágio A selado inalterados.
- Teste novo em `tests/test_s51_c1v3_qv2.py`: exclusão do documento vazio, elementos e
  resumos idênticos, denominadores preservados, pacotes cegos, preparação determinística
  e check/selo compatíveis.

## Unreleased — A09-P3, homologação

- Suíte Python integral: 3.267 aprovados, 5 ignorados, 0 falhas, `pytest_exit=0`
  (1.682,53 s, porta 8080 livre). Frontend: 342 testes, `vitest_exit=0`, com três testes
  novos de direitos e cache (remoção após nova consulta 409, não revogação instantânea).
- UI/UX real em 1366×900 e 375×812: teclado, foco visível, contraste medido (mínimo
  5,54:1) e reorganização em cartões. Leitor de tela `NOT_PERFORMED`, sem declarar WCAG
  integral. Nenhuma alteração de código de produção; P2, P1, S51 e C1-v3 preservados.
  [Adendo](docs/a09-p3-consultative-queue-v1.md#13-adendo-de-homologação--16112026).

## Unreleased — A09-P3, fila consultiva no portal

- `demo/a09/presentation.py`: projeção read-only da saída A09-P2 (`reopen_derived`, manifesto
  fixado, `availability` a cada consulta) por allowlist; áreas revisão indicada, pendência
  técnica e sem indicação; S34 por score e `prepared_id`, sem score pela posição E23.
- `demo/s38/server.py`: `/api/a09/overview`, `/api/a09/queue`, `/api/a09/document`, com
  parâmetros estritos e `--a09-output`/`--a09-manifest-sha256` (importação tardia).
- Frontend: visão "Priorização consultiva · A09" em Experimentos (`A09Queue.tsx`, contratos
  Zod, vocabulário próprio), abrindo o detalhe S51 existente; `S51DocumentView` ganha
  `initialEvidence`. P2, S51, S34 e C1-v3 intocados.
- Testes: backend 6 novos, 283 regressões, `pytest_exit=0`; frontend 8 novos, 339 no
  total, `vitest_exit=0`. Verificação offline real: C0 11/7/5 e C1-v2 9/7/6/1; 34 links
  de evidência resolvidos no S51; saída P2 e fontes inalteradas. Suíte integral ainda
  pendente. [Documento](docs/a09-p3-consultative-queue-v1.md).

## Unreleased — A09-P2, avaliações consultivas derivadas de C0/C1-v2

- `extensions/a09_consultative/sources.py`, `derived.py` e `__main__.py`: reabertura
  read-only de E23/C0/C1-v2 pelas projeções S51 existentes (ledger C1-v2 em `mode=ro` e
  cópia), pareamento pelas chaves S51, desfechos por `outcome()`, evidências por
  identidade exata (mesmos `evidence_id` do portal) e uma avaliação
  `a09-consultative-assessment-v1` por documento e condição. Assessments S34 novos só
  para C0 elegível, com `ConservativePrioritizer` inalterado, após
  `validate_processing_authorization` no instante da derivação; C1-v2 sempre com
  `score=null`.
- Saída privada nova sob `data/` (`s39_p.storage`): S34 derivados, registros por
  condição, índice em ordem condição/posição (não prioridade), manifesto e recibo;
  `reopen`, `verify` (rederivação) e `availability` (direitos correntes).
- `tests/test_a09_p2.py` (15 testes autorais) e regressões seguras: 211 aprovados,
  `pytest_exit=0`. Isolamento P1 restrito ao núcleo P1. Assinaturas C1-v2/C1/F/C1-v3/S51
  idênticas.
- Execução real offline no E23: 46 avaliações (C0 11 `S34_COMPATIBLE` score 1, 7
  `NOT_RELEVANT`, 5 `ABSTAINED`; C1-v2 9 `NOT_RELEVANT`, 7 `PROCESSING_ERROR`, 6
  `INCOMPLETE`, 1 `NEEDS_HUMAN_REVIEW`), 11 assessments S34, `manifest_sha256`
  `1bdbe092…`, 203 arquivos de origem inalterados. Suíte completa ainda pendente
  (porta 8080). [Documento](docs/a09-p2-derived-assessments-v1.md).

## Unreleased — A09-P1, contrato e política consultiva

- `extensions/a09_consultative/`: contrato `a09-consultative-assessment-v1` e política
  determinística `a09-consultative-routing/a09-p1-v1`. Preserva score S34 0/1/2 somente
  de assessment canônico, sem `decide()`/`assess()`; extrações sem política numérica
  validada recebem `score=null`. Estados `S34_COMPATIBLE`, `NEEDS_HUMAN_REVIEW`,
  `ABSTAINED`, `NOT_RELEVANT`, `INCOMPLETE`, `PROCESSING_ERROR`, `NOT_OBSERVED`, com
  motivo, critérios, limitações, referências por identidade exata, revisão indicada ×
  registrada e `alert_authorized=false` invariável.
- `VALID_EMPTY` é evidência insuficiente (`INCOMPLETE/GENERATIVE_EXTRACTION_EMPTY`,
  hash preservado), nunca `PROCESSING_ERROR`. `ReviewRecordRef` é referência opaca
  não autenticada, com limitação `REVIEW_RECORD_NOT_SCIENTIFIC_VALIDATION`.
- `tests/test_a09_consultative.py` (38 testes, fixtures autorais), ruff e mypy aprovados;
  162 regressões S34/S47/S50/extração/sumarização aprovadas. Assinaturas C1-v2, C1, F,
  C1-v3 e S51 idênticas à base `4dca253`. S34, S47, S50, S51, C1-v2/C1-v3 e E1
  inalterados; nenhuma rede, GCP, inferência ou artefato E23.
- Suíte completa **não aprovada / pendente**: execução com `-x` parou com 1 falha,
  2.551 aprovados e 4 ignorados; `test_s49.py` não abriu `127.0.0.1:8080`
  (`EADDRINUSE`), ocupada pelo túnel IAP de uma sessão C1-v3 LIVE independente. O
  `0` observado era do `tail`. Repetir sem `-x`, com `pipefail`, após a campanha.
  Porta fixa do teste S49 registrada como dívida técnica separada.
- [Contrato](docs/a09-p1-consultative-contract-v1.md) com a decisão proposta para a
  A09-P2 (assessments S34 independentes para C0 elegível; generativos sem score).

## Unreleased — S51-B C1-v3, continuação de grupo interrompido

- `session.pending_selection`: a sessão C1-v3 seleciona o primeiro grupo da decisão com
  itens nunca reivindicados e envia só esses itens; itens reivindicados nunca voltam e
  grupos consumidos nunca são reabertos. Campanha e prontidão usam a mesma seleção.
  Corrige o bloqueio do r22 (`C1V3_GROUP_NOT_PENDING`) depois do erro do r21.
- Nova assinatura do produtor C1-v3 `9eabc416…`; `b7f6c0c1…` continua a referência das
  campanhas `a06-v1`/`a06-v2`/`a06-v3`. `Registry` do F, E1, prompts, validadores e
  limites inalterados.
- `tests/test_s51_c1v3_selection.py` (6 testes) e teste operacional atualizado: a nova
  campanha continua o grupo interrompido só com o item nunca reivindicado.

## Unreleased — S51-B C1-v3, auditoria do envio remoto, vagas autorizadas e emissão do escopo

- `reconcile` acrescenta `remote_execution` (`NOT_SENT`, `UNKNOWN`, `RESPONSE_RETAINED`):
  transporte iniciado sem resposta retida passa a ser desfecho remoto desconhecido
  (`OPERATIONAL_ERROR_REMOTE_UNKNOWN` ou `UNCERTAIN`), nunca inferência não executada.
  Resumo com `not_sent`, `remote_outcome_unknown` e `outcome_not_recorded`; débito
  conservador e zero retry inalterados.
- Escopo com `authorized_slots` (≤ 36), aplicado na reserva das vagas; a autorização
  inicial só da A06 usa 6.
- CLI `python -m s51_b_c1v3.scope` (`--dry-run` só pré-visualiza) deriva 43/69/12/55 dos
  registros selados. Nada emitido: nenhum escopo, decisão A06, operação GCP ou inferência.

## Unreleased — S51-B C1-v3, escopo de execução e ledger agregado

- `extensions/s51_b_c1v3/scope.py`: escopo único da C1-v3 vinculado ao E1, à ADR-052, aos
  produtores, ao E23/P13/P7, ao estágio A selado e à autorização GCP v2 por hash; tetos
  85 (A06 13, A08 39, A08-iso 7, r2 26), 36 vagas e 435.200 tokens; fases autorizadas
  explícitas; débito exclusivo (`flock`) antes de cada claim, sem estorno; `reconcile`
  separa débito, claim, transporte, resposta e desfecho.
- Decisão, sessão e campanha vinculadas ao escopo; 8 testes do ledger (incluindo
  concorrência com `spawn`) e testes operacionais atualizados.
- [Proposta de escopo](docs/s51-c1v3-execution-scope-proposal-v1.md) com a reconciliação
  histórica (C1-v2 43 no `BatchAttemptLedger`, teto 69; F3 12 fora dele; 55 no total) e
  o instrumento de autorização adicional; [proposta A06](docs/s51-c1v3-e5-a06-decision-proposal-v1.md)
  publicada como planejamento não autorizado.
- Nada emitido: nenhum escopo, decisão, autorização GCP, operação na nuvem ou inferência.
## Unreleased — S50-B, corrida do journal SQLite em `connect()`

- `demo/s50_b/core.py`: um arquivo auxiliar do SQLite (`-journal`, `-wal`,
  `-shm`) apagado por outra transação entre a verificação de existência e o
  `stat` passa a ser tratado como ausente, em vez de levantar
  `FileNotFoundError`. Quando o arquivo existe, todas as regras de `private()`
  (dono, modo, tipo, symlink, hardlink) continuam valendo. Corrige a falha
  intermitente de `tests/test_s50_b.py::test_concurrency_and_conflict` no CI.
- Teste determinístico novo simula o desaparecimento entre as duas chamadas e
  confirma que um auxiliar presente com modo inseguro segue rejeitado. Contrato,
  schema, idempotência e append-only do S50-B inalterados.

## Unreleased — S51-PORTAL C1-v2, consulta read-only e comparação C0 × C1-v2

- `demo/s51/c1v2.py` (`s51-experiment-presentation-v2`): reabre o lote C1-v2 por
  `reopen_gcp_live_resumable()` a cada consulta, exige ledger byte a byte
  inalterado, manifesto configurado, lote `COMPLETE`, sessões `TERMINATED`,
  autorização ativa e ausência de RAG; aplica os direitos por documento e projeta
  desfechos (válido, válido vazio, rejeitado, erro operacional, não executado) e
  indicadores operacionais sem payload.
- `demo/s51/comparison.py` (`s51-condition-comparison-v1`): pareamento exato
  pelo E23, tabela cruzada A05, κ descritivo, estratos e contagens A06/A08 só dos
  resultados primários selados; concordância não é acurácia.
- Servidor S38: `GET /api/s51/comparison` e opções `--s51-c1v2-batch`,
  `--s51-c1v2-ledger`, `--s51-c1v2-manifest-sha256`; C1-v3 reconhecida e
  indisponível; contrato C0 inalterado.
- Portal: `/experiments` com vistas C0, C1-v2 e Comparação; contratos Zod
  discriminados por condição; filtros por desfecho; detalhe com indicadores por
  etapa; lista pareada com abertura em qualquer condição.
- Testes: `tests/test_s51_portal_c1v2.py` (13, lote autoral do produtor
  canônico com rejeições e erro operacional), `frontend/tests/s51-c1v2.test.tsx`
  (15), layout Chrome em 180 combinações. Homologação real somente leitura com os
  pacotes privados: contagens iguais aos documentos selados, zero rede, pacotes
  inalterados. [Documento](docs/s51-portal-c1v2-integration-v1.md).

## Unreleased — S51-B C1-v3, Q-v2 estágio A selado

- [Registro do estágio A](docs/s51-c1v3-q-v2-stage-a-results-v1.md): 13 documentos de P13,
  3 lotes válidos na 1ª tentativa (A-1 Sonnet; A-2 e A-3 Opus), selo `442e8678…`,
  inventário `d136c7ff…`; 205 itens (95 centrais), C\* = 58, I_nr = 37 (30 fora do
  contrato, 7 sem ocorrência única), 69 unidades essenciais. Referência exploratória,
  não gold; interrupções registradas sem causa atribuída. Inventário, pacotes e
  respostas permanecem privados.


## Unreleased — S51-B C1-v3, E4 Q-v2 implementado e congelado

- [Protocolo Q-v2](docs/s51-c1v3-q-v2-protocol-v1.md) congelado em 14/11/2026, SHA-256
  `5527d212f31b89c490877235f505f22d1dbf87b48cf23d9314edc1a96885c14a`;
  [instruções](docs/s51-c1v3-q-v2-instructions-v1.md) SHA-256
  `4189acf09d65857ba8bbf4604b9b3abd118f54ad6b59be20fde88b2d2e0e90a8`. Os hashes ficam
  fora dos documentos (aqui, no `AGENTS.md` e nas constantes do motor).
- Operacionaliza o E1, seção 9, sem mudá-lo: estágio A (inventário), B1 (vereditos cegos
  sobre a união deduplicada, rubrica A08), B2 (pareamento), revelação (conjuntos,
  classes, cobertura literal das evidências do A08, C1–C3, seleção).
- Identidade de evento do E1 preservada; negação e incerteza vão como representações
  mostradas ao avaliador; colisão de representações bloqueia o B1 antes do selo, para
  decisão humana.
- Motor `scripts/s51_c1v3_qv2.py` e subcomandos `qv2-*` em
  `scripts/s51_c1v3_analysis.py`; 17 testes sintéticos em `tests/test_s51_c1v3_qv2.py`.
- Nenhum julgamento, sessão de avaliação, inferência ou operação GCP.

## Unreleased — CI: timeout do job Quality em 45 min

- `f68586e`: 30 → 45 min só no job Quality; o run `43605879905` (`0c148aa`) foi
  cancelado aos 30 min no pytest (95%), sem falha. Nenhum teste ou verificação removido.


## Unreleased — S51-B C1-v3, E2 operacional offline

- `extensions/s51_b_c1v3/`: `decision` (decisão por fase A06/A08/A08_ISO, derivada
  e vinculada ao E1 e ao produtor; pares A08 do passo offline; bloqueio
  `A08_BLOCKED_INPUT_LIMIT` antes do claim; corte por orçamento; variantes
  inelegíveis; teto derivado), `session` (executor sobre F/C1 importados),
  `campaign` (montagem ADR-050 e prontidão) e `driver` (entrypoint versionado).
- 12 testes offline em `tests/test_s51_c1v3_operational.py`; assinaturas C1-v2, C1 e
  F inalteradas. [Contrato](docs/s51-c1v3-e2-operational-executor-v1.md).
- Nenhuma decisão real, inferência, operação GCP, Q-v2 ou campanha executada.
- Publicado em `a97d0c8`; Quality `43603656183` success (quality 14:12–14:37Z, cerca de
  24 min, abaixo do timeout de 30 min). E2 implementada e testada offline; isso não
  autoriza nenhuma campanha.

## Unreleased — S51-B C1-v3, E3 (regressão V-F offline)

- `scripts/s51_c1v3_analysis.py e3`: reabre o F3 pelo `f4_integrity`, confere E1,
  produtor C1-v2, produtor C1-v3 igual ao `00f88f5`, F4 v2 e registry; aplica P, V2, V1
  e V1+V2 (A06) e original/V2 (A08) por elemento; checa a interação V1/V2; monta e
  conta (sem enviar) as requisições A08; escreve uma vez saída privada com manifesto.
- [Resultados](docs/s51-c1v3-e3-vf-regression-v1.md): P reproduz 11/11; A06 P+V1 e
  P+V1+V2 com 5 PARC/1 REJ (21 menções e 1 evento); A08 V2 com 1 INT/4 REJ; 0
  checagens falhas; 5 pares A08, 1.897–3.239 tokens, nenhum bloqueio; teto de 52 do E1
  mantido, 39 como propriedade derivada.
- Teste offline E3 de ponta a ponta com fixture sintética (escrita única, determinismo,
  F4 alterado recusado).

## Unreleased — S51-B C1-v3, E2 — núcleo científico e infraestrutura offline

- `extensions/s51_b_c1v3/`: vínculo ao E1 por hash e conferência das assinaturas
  (`binding`); prompts H1/H3 acrescentados à requisição C1-v2 inalterada (`prompts`);
  P, V1 (cascata, ordem original, `REJECTED_ALL_DISCARDED`) e V2 (só U+2010/U+2011,
  ocorrência única, auditoria fora do resultado) como funções puras sobre o parser
  C1-v2 (`validation`); populações, itens A06/A08-iso, passo offline, pares A08
  deduplicados por `request_sha256`, teto e orçamento (`phases`), com o `Registry` do
  F reutilizado por importação.
- `scripts/s51_c1v3_analysis.py` (`check`, `plan`, `regression-f3`), importando o
  script C1-v2 sem alterá-lo.
- 36 testes offline em `tests/test_s51_c1v3.py`. Regressão F3: 11 respostas,
  34 avaliações de variante, 63 checagens H0, 0 violações (resultados V-F ficam para
  a E3). Tokens exatos: A06 2.078–2.478 e A08-iso 1.650–1.962 (teto 4.096).
- CI Quality `43533785467` do `e160fbb`: tentativa 1 cancelada pelo timeout de 30 min,
  tentativa 2 `success` (job quality 00:54:32–01:23:19Z).
- **E2 não concluída:** executor LIVE da C1-v3, controles de campanha e entrypoint
  versionado ainda não implementados.
- Nenhuma inferência, operação GCP, sessão LIVE, Q-v2 ou E3 formal.

## Unreleased — S51-B C1-v3, pré-registro E1 congelado e ADR-052 aceita

- [Pré-registro E1](docs/s51-c1v3-preregistration-e1-v1.md) congelado em
  2026-11-14T00:21Z. SHA-256: `dcd3087d2a3bd0852deac481b288f52e29006d55d96235e39ee5fd6ff80e6254`. O hash é registrado fora do arquivo.
- Conteúdo do E1:
  - E23 como conjunto de desenvolvimento, com o A05 fixo;
  - braços P, P+V, A08-iso e r2;
  - hipóteses H0, H1, H2a-V1, H2a-V2 e H3;
  - Q-v2 em dois estágios;
  - cobertura contratual como critério e cobertura semântica como complemento;
  - execução A06/A08 em duas fases, com deduplicação por hash exato (teto de 52
    chamadas na P·r1, condicionado à E2);
  - seleção P → P+V2 → P+V1 → P+V1+V2;
  - quatro níveis de recursos, sem orçamento autorizado.
- [ADR-052](docs/15-decisions.md#adr-052--produtor-c1-v3-em-pacote-próprio-com-fases-a06a08-e-variantes-de-validação) aceita: produtor em `extensions/s51_b_c1v3/`,
  análise em script próprio, reutilização de S41/S42/S43/S49 e dos padrões do F,
  variantes V1/V2 como funções puras, retenção privada, zero retry e C1-v2 preservada.
- [Discussão E0](docs/s51-c1v3-design-proposal-v1.md) mantida como histórico.
- Alteração só documental: nada implementado nem executado.

## Unreleased — S51-B C1-v2, diagnóstico F3/F4 e síntese Q+F

- F3 executado em 13/11/2026 (campanha `f3-v1`): 12 requisições seladas com falha
  enviadas uma vez cada, 4 sessões `TERMINATED` com scheduling limpo, sem retry,
  25.024 tokens; respostas brutas retidas em privado.
- `scripts/s51_c1v2_offline_analysis.py`: subcomando `f4`. Reabre o registry, as
  sessões, o executor, o lote e o selo Q; reaplica o parser C1-v2 e o `failure()`; faz
  a análise descritiva por elemento (A06 e A08); classifica cada item; escreve uma vez
  um compilado privado com proveniência e hashes. Tem 3 testes offline: classificação,
  determinismo, escrita única, estados interrompidos, adulteração e unidades de frase.
- [Resultados F4 e síntese Q+F](docs/s51-b-c1-c1v2-f4-diagnosis-results-v1.md):
  - 11/11 rejeições `REPRODUZIDO`, com mesmo status e motivo; rank 2 A05 aceito
    (`PRIMEIRA_OBSERVAÇÃO`);
  - causas: chaves JSON duplicadas, termos repetidos, relações entre frases, ligação
    excedente, trechos com várias frases, hífen U+2011 e envelope aninhado;
  - 21/30 menções e 1/7 eventos válidos descartados pela regra tudo-ou-nada;
  - backlog Q+F priorizado e recomendações não implementadas.
- Contrato F1: CI do `05d89c4` registrado como deferido e depois verde; teto real de
  98.304 tokens por sessão.

## Unreleased — S51-B C1-v2, executor do diagnóstico F (F1)

- `extensions/s51_b_c1_diagnostic/`: executor F1 em pacote próprio, fora das
  assinaturas da C1 (produtor `3e823d85…` e sessões C1 inalterados). Reutiliza S41,
  o controle S42/S43 da C1, o `LiveExecutor` do S49 com preflight exato, a
  verificação de runtime GCP, o construtor e o parser da C1-v2 e a montagem dos
  pacotes (ADR-050).
- Decisão diagnóstica `s51-c1v2-f-diagnostic-authorization-v1`, gerada por CLI a partir
  do lote selado: exatamente as falhas seladas, com hash reconstruído e tokens exatos;
  grupos de 3; um envio por item; retenção local da resposta bruta.
- Registro com claim exclusivo por item, campanha com reserva só para aborto antes do
  claim, e driver seco por padrão.
- 11 testes offline sobre um lote C1 sintético com falhas injetadas, incluindo os
  estados de interrupção; derivação conferida contra o lote C1-v2 real: exatamente os
  12 itens do F0, somente leitura.
- [Contrato](docs/s51-b-c1-c1v2-f1-diagnostic-executor-v1.md) e ADR-051.
- Correção do F0 §7: o módulo não pode ficar em `s51_b_c1_operational`.
- Nenhuma VM, inferência ou operação GCP.

## Unreleased — S51-B C1-v2, resultados da revisão Q e errata do A06

- [Resultados da revisão Q](docs/s51-b-c1-c1v2-q-judge-results-v1.md): síntese da
  revelação única dos 32 julgamentos selados, com identidade e hashes, comparação A05
  (16 de 23 unânimes; o erro operacional do rank 2 tratado como ausência de
  observação), omissões e citabilidade do A06, qualidade dos 2 resumos A08,
  limitações de segmentação, backlog priorizado e próximos passos. Fatos, julgamentos
  automatizados, hipóteses e melhorias candidatas são marcados separadamente.
- Errata: menções repetidas no `prepared_text` podem ser citáveis pelo
  `normalized_title`; referências inseridas na revisão de qualidade do A06 e na
  revisão R2, sem alterar resultados.
- Ajuste de redação: na revisão de qualidade do A06, a impossibilidade de citar
  `Albania` passa a valer só para o `prepared_text`, com nota de rodapé histórica; na
  síntese, omissões "potencialmente citáveis" distinguem-se de menções elegíveis, e os
  dois eventos de vigilância passam a ser descritos como candidatos do avaliador.

## Unreleased — S51-B C1-v2, revelação da revisão Q automatizada

- `scripts/s51_c1v2_offline_analysis.py`: `judge-reveal` cruza os julgamentos selados
  com C0 e C1-v2 depois de `require_sealed`, sem editar julgamentos. Gera, uma única
  vez e em diretório privado, o compilado JSON, CSVs por agente e o backlog de
  hipóteses por categoria (modelo, prompt, contrato e validador, parser,
  pré-processamento, cobertura semântica, encadeamento e falha operacional). A
  citabilidade das omissões do A06 é conservadora. Testes de selo ausente ou
  adulterado, determinismo, recusa de sobrescrita e preservação dos julgamentos.
  Ainda não executado sobre os 32 julgamentos reais.

## Unreleased — S51-B C1-v2, revisão Q automatizada pelo Claude Code

- [Protocolo `s51-c1v2-q-judge-v1`](docs/s51-b-c1-c1v2-q-judge-protocol-v1.md) e
  [instruções do avaliador](docs/s51-b-c1-c1v2-q-judge-instructions-v1.md): A05 nos 23
  documentos e A06/A08 nas 9 saídas válidas, em lotes de até 5 itens com códigos
  neutros, avaliados em contextos novos do Claude Code; rubrica R1–R5/E1–E3; formato
  JSON; direitos fechados por decisão do responsável. O protocolo Q v1 é preservado.
- `scripts/s51_c1v2_offline_analysis.py`: `judge-prepare` (pacotes e prompts de
  lançamento privados), `judge-check` (esquema, coerência e citações literais contra o
  documento congelado) e `judge-seal` (congelamento antes da revelação). Sem chamada a
  modelo, API ou SDK. Testes no lote sintético.

## Unreleased — S51-B C1-v2, análises reproduzíveis, revisão Q e desenho do F

- [`scripts/s51_c1v2_offline_analysis.py`](scripts/s51_c1v2_offline_analysis.py):
  subcomandos `compare`, `f0`, `q-prepare` e `q-reveal`, somente leitura, com
  reabertura canônica, caminhos privados por argumento, saídas determinísticas e
  recusa de destino rastreável pelo Git. Reproduz os números da comparação e do F0.
  Testes em `tests/test_s51_c1v2_offline_analysis.py`, sobre fixtures autorais.
- [Protocolo Q](docs/s51-b-c1-c1v2-q-review-protocol-v1.md): chaves e valores da
  ficha, congelamento na geração, selo da etapa 1 antes do contraste e extensão A05
  opcional com fichas cegas (observação de revisor único, sem precision/recall/F1).
- [F0, seção 7](docs/s51-b-c1-c1v2-f0-request-reconstruction-v1.md#7-desenho-mínimo-do-f1f4-não-implementado):
  desenho mínimo do diagnóstico F dentro dos limites S41/S49 (4 sessões de 3
  chamadas, autorização com as 12 requisições, retenção local, subcódigos offline,
  separação da C1-v2). Executor não implementado.

## Unreleased — S51-B C1-v2, pacote r16-r23-v2, revisão R2 e encerramento

- [Registro](docs/s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r16-r23-v2-1213112026): ranks
  16–23 concluídos, sem reconciliação; nove limpezas `CLEARED`. O slot 8 abortou por
  falha de SSH antes do claim S51 (0 chamadas, sem linha no ledger) e o rank 23 foi
  repetido uma vez, como o pacote permitia. `r16-r23-v1` foi substituído sem uso.
  Lote `COMPLETE`: C1-v2 executada nos 23 documentos do E23, produtor inalterado. A06
  dos ranks 20–23 selados como `INVALID_RESPONSE`, sem retry.
- [Revisão R2](docs/s51-b-c1-c1v2-r2-review-v1.md): gatilho disparado (A06 5/10
  rejeitado nos ranks 5–23). Mecanismo do novo motivo "relação sem evidência local",
  contraste léxico de unicidade, tensão entre unicidade e ligação local, hipóteses,
  consequências para a comparação com o C0 e opções. Sem inferência nem mudança
  científica. Decisão humana registrada: opção A, encerrar a C1-v2 sem mudança, com
  R2 e R4 mantidos como resultado.
- [Encerramento da C1-v2](docs/s51-b-c1-c1v2-closure-v1.md): identidade da condição,
  execução, resultado por documento, agregados, gatilhos, limites, reabertura e
  sequência posterior (diagnóstico F, revisão Q, comparação C0 × C1-v2), com o ajuste
  de ordem para as etapas offline em paralelo. Somente leitura dos artefatos selados.
- [F0](docs/s51-b-c1-c1v2-f0-request-reconstruction-v1.md): as 12 requisições com
  falha, reconstruídas a partir do documento congelado e das saídas anteriores
  seladas, são idênticas às seladas (e 31/31 nos controles). É possível executar só os
  agentes que falharam; o A06/A08 do rank 2 dependem de informação ausente. Executor
  não implementado.
- [Comparação C0 × C1-v2](docs/s51-b-c0-c1v2-comparison-v1.md): 23 documentos
  pareados. A05 concorda em 16 de 17 pares decididos (κ 0,88, instável), a C1-v2
  decide as 5 abstenções do C0; A06/A08 diferem sobretudo em validade estrutural;
  custos e tokens com as medições incompletas indicadas. Concordância, não acurácia.
- [Protocolo da revisão Q](docs/s51-b-c1-c1v2-q-review-protocol-v1.md): ficha
  estruturada para 7 extrações A06 e 2 resumos A08 válidos, com critérios de correção,
  cobertura, fundamentação, omissões e escopo; contraste S32 só como auxiliar.

## Unreleased — S51-B C1-v2, pacote r8-r15-v1 e revisão R4

- [Registro](docs/s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r8-r15-v1-12112026): ranks
  8–15 concluídos em 8 sessões, sem reconciliação; oito limpezas `CLEARED`; lote
  `RESUMABLE` no rank 16. A06 do rank 10 (`INVALID_JSON_RESPONSE`) e A08 dos ranks 8,
  11, 12 e 15 selados como `INVALID_RESPONSE`, sem retry.
- [Revisão R4](docs/s51-b-c1-c1v2-r4-review-v1.md): gatilho disparado (A08 5/5
  rejeitado nos ranks 5–15). Mecanismos do validador, viabilidade textual, assimetria
  entre prompt e validador, hipóteses e opções de decisão. Sem inferência nem mudança
  científica. Decisão humana registrada: opção A, concluir a C1-v2 sem mudança.

## Unreleased — S51-B C1-v2, pacote r5-r7-v1

- [Registro](docs/s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r5-r7-v1-12112026): ranks
  5–7 concluídos sem reconciliação; a prevenção da corrida de finalização atuou em
  duas sessões; três limpezas `CLEARED`; lote `RESUMABLE` no rank 8; R1–R5 sem
  disparo; A08 do rank 6 `INVALID_RESPONSE` selado. Plano dos pacotes `r8-r15-v1` e
  `r16-r23-v1`.

## Unreleased — S51-B C1-v2, piloto dos ranks 3–4 e qualidade do A06

- [Registro do piloto](docs/s51-b-c1-pack-pilot-ranks3-5-v1.md#resultado-do-piloto-12112026):
  rank 3 concluído; rank 4 com A06 `INVALID_RESPONSE` selado e reconciliado após
  finalização parcial; limpeza real do scheduling validada nas duas sessões; lote
  `RESUMABLE` no rank 5; preparação do pacote dos ranks 5–7.
- [Revisão da qualidade do A06](docs/s51-b-c1-c1v2-extraction-quality-review-v1.md):
  extrações vazias potencialmente incompletas, limitações do contrato, conjuntos F e Q
  e gatilhos R1–R5 prospectivos para os ranks 5–23. Sem inferência nem mudança
  científica.

## Unreleased — S51-B C1, corrida de finalização e reconciliação excepcional

- Driver: `wait_operations_settled()` espera `TERMINATED` e zero operações GCE
  pendentes, com limite, antes do finalizador canônico; no timeout, nada é escrito.
- `extensions/s51_b_c1_operational/reconcile.py`: completa uma finalização parcial
  executando o próprio `finalize_gcp_live_session`, tolerando somente uma evidência de
  supervisão idêntica à já selada; dry-run por padrão; registro próprio da intervenção.
- Testes `test_s51_b_c1_reconcile.py`; [procedimento e GO/NO-GO](docs/s51-b-c1-session-pack-v1.md#finalização-parcial-prevenção-e-reconciliação-excepcional).
  Produtor C1-v2 inalterado; reconciliação do rank 4 não executada.

## Unreleased — S51-B C1, pacote de sessões pré-autorizadas (ADR-050)

- `extensions/s43_p/session_cleanup.py`: limpeza do scheduling da própria sessão,
  ainda válido, depois do STOP confirmado; autorização própria emitida antes da
  sessão, uma mutação, claim atômico e leituras independentes. Scheduling expirado
  continua sendo Recovery A.
- Driver: dossiê `s51-c1-document-operational-dossier-v3` (faixa de ranks, sessões do
  pacote, corte de admissão de 1.410 s), limpeza ao fim de cada sessão de pacote,
  `run_pack()`/`pack_readiness()` e `--pack` na CLI; um slot v3 nunca roda sozinho
  (`C1_SLOT_REQUIRES_PACK`); dossiê v2 inalterado.
- `extensions/s51_b_c1_operational/assembly.py`: montador versionado de pacotes, sem
  nuvem, que valida tudo antes de gravar.
- Testes `test_s43_p_session_cleanup.py` e `test_s51_b_c1_pack.py`;
  [contrato e runbook](docs/s51-b-c1-session-pack-v1.md) e
  [plano do piloto dos ranks 3–5](docs/s51-b-c1-pack-pilot-ranks3-5-v1.md). Produtor C1-v2 `3e823d85…`,
  ledger e lote inalterados; sem GCP, LIVE, Recovery A ou commit.

## Unreleased — S51-B C1, viabilidade do batching e registro do rank 2

- [Registro](docs/s51-b-c1-c1v2-rank2-sessions-v1.md) das duas sessões LIVE do rank 2
  da C1-v2: 23:00Z abortada na prontidão SSH antes do claim; 00:10Z com A05
  `OPERATIONAL_ERROR` consumido sem envio, checkpoint 2 selado, lote `RESUMABLE` no
  rank 3 e scheduling residual 00:45Z.
- [Viabilidade do batching](docs/s51-b-c1-batching-feasibility-v1.md): reutilizar a
  VM entre documentos é inviável sem mudar o produtor (o ledger só admite o documento
  seguinte depois do shutdown confirmado); proposta de pacote de sessões
  pré-autorizadas com limpeza do scheduling, produtor intacto; reutilização de VM só
  como condição nova (C1-v3). Pendente de aprovação; sem código, GCP ou inferência.

## Unreleased — S51-B C1, fronteira da tentativa no driver operacional

- Após o rank 2 da C1-v2 (A05 `OPERATIONAL_ERROR` por timeout de `gcloud` sem
  chamada ao modelo, desfecho preservado), a observação remota do S42 sai do guard do
  executor: roda antes do claim da sessão (A05) ou do estágio (A06/A08), e dentro da
  tentativa ficam só verificações locais
  ([contrato](docs/s51-b-c1-gcp-live-resumability-v1.md#entrypoint-versionado-por-documento-validado-offline-test_only)).
  Produtor C1-v2 `3e823d85…`, ledger e lote inalterados; sem GCP, LIVE ou rank 3.

## Unreleased — S51-B C1, reavaliação operacional (scheduling, batching, recorrência)

- [Avaliação](docs/s51-b-c1-operational-scheduling-batching-review-v1.md): causa do
  scheduling residual (nenhuma etapa após `TERMINATED` usa `rollback_command()`),
  proposta de limpeza normal autorizada antes da sessão, inventário de limites,
  medições reais de boot, inferência e STOP, comparação das alternativas A–D e
  janela de 5 h. A decisão sobre batching foi substituída pela avaliação de
  viabilidade acima. Sem alteração de código, GCP, Recovery A ou inferência.

## Unreleased — S51-B C1, entrypoint operacional por documento

- `s51_b_c1_operational.driver` deixa de ser exclusivo do rank 1: admite o próximo
  rank do lote existente após reabertura somente leitura (`RESUMABLE`, `next_rank`,
  sessões anteriores `TERMINATED`, último checkpoint e manifesto vinculados ao
  plano), com dossiê `s51-c1-document-operational-dossier-v2`, auditoria e saída
  novas por sessão e finalização só da sessão corrente
  ([contrato](docs/s51-b-c1-gcp-live-resumability-v1.md#continuidade-entre-ranks)).
  Produtor C1-v2 `3e823d85…` inalterado; sem execução LIVE, GCP ou Recovery A.

## Unreleased — S51-B C1-v2, sessão LIVE do rank 1

- [Registro da sessão](docs/s51-b-c1-c1v2-rank1-session-v1.md): A05/A06/A08 `SUCCEEDED`,
  5.311 tokens, shutdown confirmado, lote `RESUMABLE` no rank 2; A06 vazio avaliado
  como permitido pelo contrato, sem defeito técnico. Recovery A do rank 2 preparada
  offline. Sem alteração de código, prompt ou parser.

## Unreleased — S51-B C1-v2, revisão versionada do protocolo A05

- [RCA](docs/s51-b-c1-rank1-a05-rca-v1.md) da primeira sessão LIVE: contradição entre o
  formato S37-v2 e o envelope S43 no prompt do A05; C1-v1 encerrada após o rank 1.
- `extensions/s51_b_c1/c1v2_protocol.py`: A05 com requisição e parser S37-v2 sem
  alteração, A06/A08 no S49, contexto recuperado recusado; padrão da retomada GCP.
- Produtor passa a vincular as fontes de prompt/parser S37 e S43; C1-v1 reabre com o
  código de `c7c4530` ([revisão](docs/s51-b-c1-c1v2-protocol-revision-v1.md)).
- Testes `test_s51_b_c1_v2_protocol.py`. Sem inferência, GCP ou nova sessão.

## Unreleased — S51-B C1, preparação dos gates B1–B7

- [Gates do rank 1](docs/s51-b-c1-rank1-gates-preparation-v1.md): argv esperado do túnel
  derivado offline (B5), matriz de campos B1–B4, proposta de dossiê não aprovada,
  readback B7 e janela recomendada T+30/T+35. NO-GO; sem GCP, `gcloud` ou LIVE.

## Unreleased — S51-B C1, preparação operacional do rank 1

- [Preparação do rank 1](docs/s51-b-c1-rank1-operational-readiness-v1.md): identidades
  congeladas em `5bde59c`, decisão P1 (manter consumo conservador), runbook P2 sem
  código novo, inventário, janela de pior caso, matriz de autorizações e NO-GO.
- Testes P1 com o `LiveExecutor` real e testes P2 de reconciliação e bloqueio.
- Corrige a fixture do túnel que lia `/proc/<pid>/cmdline` antes da publicação do
  argv (falha do CI na `main`, run 43027044867); regressão do argv não publicado.
- Preflight exato real do A05 do rank 1 (1.890 tokens), local e sem geração.
  Nenhuma VM, chamada GCP, inferência ou transmissão do E23.

## Unreleased — S51-B C1, entrypoint operacional e revisão arquitetural

- Entrypoint versionado `python -m s51_b_c1_operational.driver` (dry-run por
  padrão) compõe S41, S42/S43, S49 e a retomada GCP por documento, sem lógica
  própria de cloud, ledger, transporte ou shutdown.
- `run_c1()` deixa de executar GCP LIVE com o lote inteiro numa sessão; a unidade
  LIVE é o incremento por documento. Fingerprint do produtor `04aaa145…`.
- Falha de gate dentro do executor reportada ao S41 como `ABORTED`; driver fora do
  produtor científico; dossiê vincula o transporte S37; corpus inspecionado uma vez.
- Testes C1 independentes da ordem de coleta no CI; fixture duplicada removida;
  timeout do job `quality` 20 → 30 min.
- [Revisão arquitetural](docs/s51-b-c1-architecture-review-v1.md). Sem VM,
  inferência, transmissão do E23 ou avaliação científica.

## Unreleased — S51-PORTAL-00–03, consulta read-only do E23/C0 no portal

- Auditoria S51-PORTAL-00: E23 e C0 reabertos pelos validadores canônicos com o
  produtor corrente idêntico ao selado; direitos `DISPLAY_INTERNAL` vigentes nos
  23 documentos; matriz de campos e decisões em
  [docs/s51-portal-integration-v1.md](docs/s51-portal-integration-v1.md).
- `demo/s51/presentation.py` (`s51-experiment-presentation-v1`): reabre o pacote
  C0 e o corpus a cada consulta, aplica direitos por documento no instante da
  consulta, confere cada evidência literal contra o campo exibível e projeta
  somente uma allowlist. Nenhum agente, LLM, RAG, índice ou transporte.
- Servidor S38: `GET /api/s51/overview` e `/api/s51/document` com
  `condition=C0`; C1 reconhecida e indisponível (503); opções de CLI
  `--s51-c0-results`, `--s51-corpus` e `--s51-corpus-sha256`.
- Portal: `/experiments` deixa de ser placeholder e passa a consultar o corpus
  E23/C0 (panorama, lista filtrável, detalhe com texto, A05/A06/A08, evidências,
  direitos e atribuição); C1 exibida como indisponível. Schemas Zod próprios,
  allowlist do proxy, fixtures autorais de layout.
- Testes: `tests/test_s51_portal.py` (20), `frontend/tests/s51.test.tsx` (17),
  allowlist e layout Chrome (144 combinações). Homologação real com os pacotes
  privados: 23 documentos, contagens conferidas, zero conexões de rede.
  Avaliação científica continua `NOT_PERFORMED`.

## Unreleased — UX-05, consolidação da experiência do portal

- Auditoria transversal de todas as rotas (matriz P0–P3) antes da
  implementação, com baseline visual em servidor autoral TEST_ONLY.
- Navegação em três áreas com contrato visível (Consulta documental S35/S37,
  Resultados persistidos S50, Plataforma); localização real no topo, inclusive
  no mobile; seletor de origem só nas rotas S38; títulos de aba precisos;
  índice de seções com âncoras reais no detalhe S50.
- Piso de legibilidade `--text-xs` para textos de conteúdo; duplicatas de CSS
  removidas; páginas históricas com títulos de escopo e identidade e rótulos
  legíveis com o código original; Configurações e Experimentos atualizados.
- Detalhe, Triagem e Execuções carregados sob demanda (chunk principal
  < 500 kB), com fronteira de falha por página que preserva a navegação.
- Revisão pré-commit: corrige o overflow do detalhe S50 em 390 px causado pelo
  índice de seções, o transbordamento da barra lateral entre 900 e 1200 px e o
  reflow com texto a 200% (resumo do lote, inspetor RAG, cartões de agente,
  faixa de etapas); piso de 0,72 rem estendido à barra lateral; foco do índice
  no `<summary>` do diagnóstico. Nota de correção nas medidas de 200% de
  UX-02 a UX-04.
- Fechamento: a raiz respeita a preferência de fonte; media queries em `em` e
  espaçamento móvel em `px`; tabelas S38 e de observações RAG viram cartões
  por consulta de contêiner; correções de reflow nos filtros S50, no campo de
  autenticação S50-B, nas tags de agente e no detalhe histórico. Evidências,
  Triagem, Execuções e o detalhe histórico ganham filtros em painel, rótulos
  traduzidos com o código original e inspetor traduzido; Evidências carrega
  sob demanda. Nova verificação `npm run test:layout` em Chrome headless (132
  combinações, sem overflow nem rolagem local indevida), fixture autoral
  validada pelos contratos e auditoria de teclado e estrutura. Contratos,
  guards, backend, autenticação, idempotência e direitos inalterados.
  [Documento](docs/portal-ux-05-v1.md).

## Unreleased — UX-04, revisão consultiva e feedback humano no S50

- Acrescenta `frontend/src/services/s50-feedback.ts`: decisões traduzidas
  (códigos preservados no payload), validação espelhando o servidor (pontos de
  código, sem caracteres de controle), classificação conservadora do POST e
  `reviewReducer` puro do ciclo de revisão.
- Separa confirmação do registro e releitura do histórico; respostas incertas
  congelam a tentativa, sem reenvio automático, e podem ser resolvidas pelo
  histórico (mesmo `request_id`); recusas definitivas voltam para edição.
- Novo formulário (rádios descritos, contador, evidências legíveis) e linha do
  tempo com correções como novos eventos. Token só em memória. Depende de
  UX-01–03 (PRs #1–#3). Backend S50-B inalterado.
  [Documento](docs/s50-ux-04-v1.md).

## Unreleased — UX-03, rastreabilidade do contexto recuperado no S50

- Acrescenta `frontend/src/services/s50-rag-investigation.ts`: hits,
  referências e observações por agente com identidade tipada; vínculo só por
  `chunk_id`/`id` (regra `s48-context-v1`/MultiQuery) e um único hit;
  ambiguidade, duplicidade e incompatibilidade representadas; consumo apenas no
  nível do agente.
- Substitui o painel RAG textual por panorama, observações por agente em
  cartões alinhados e explorador com inspetor, filtros, foco e retorno. Sem
  texto de trechos, sem score como confiança.
- Depende de UX-01 (PR #1) e UX-02 (PR #2). Contratos e backend inalterados.
  [Documento](docs/s50-ux-03-v1.md).

## Unreleased — UX-02, exploração de achados e evidências no S50

- Acrescenta `frontend/src/services/s50-investigation.ts`: leitura segura de
  menções/eventos A06 e vínculos somente por `mention_id`, `event_id` e
  `evidence_id` explícitos; ambiguidade, duplicidade e incompatibilidade são
  representadas, nunca resolvidas por texto ou posição.
- Detalhe S50 ganha achados (eventos candidatos com qualificadores, menções por
  categoria, filtros locais) e explorador de evidências com inspetor, foco e
  retorno; A09 só navega para referências confirmadas e indica suporte parcial.
- Depende do UX-01 (PR #1). Contratos, A09, S50-B e backend inalterados.
  [Documento](docs/s50-ux-02-v1.md).

## Unreleased — UX-01, apresentação semântica do portal S50

- Acrescenta camada pura `frontend/src/services/s50-presentation.ts` que traduz
  estados, proveniência, avaliação, classificação e A09 preservando o código
  original; ausência nunca vira zero, "não" ou resultado negativo.
- Reformula `/s50`: seletor de conjunto descrito, contexto do lote,
  indicadores derivados apenas dos itens retornados, busca/filtros locais,
  tabela responsiva e leitura documental com foco gerenciado e retorno à lista.
- Corrige overflow global em 390 px, região `aria-live` sobre todo o detalhe e
  contagens RAG/extração ausentes exibidas como zero. Contratos S50-A/S50-B, A09
  e backend inalterados. [Auditoria](docs/s50-ux-audit-v1.md).

## Unreleased — S47 correção de concorrência em `run`

- Corrige intermitência de `tests/test_s47.py::test_concurrent_exclusive`
  (Quality `42824913630`): uma segunda `run()` concorrente podia encontrar
  `receipt.json` parcialmente gravado e propagar `InferenceError('INVALID_JSON')`
  do parser estrito. `reopen()` agora converte esse caso em
  `ContractError('INVALID_S47_ARTIFACT')` e a perda do `mkdir` exclusivo vira
  `ContractError('OUTPUT_MUST_BE_NEW_AND_INDEPENDENT')`. Testes de regressão
  determinísticos intercalam a segunda chamada durante a gravação do recibo.
  Contratos, schema e recibos históricos inalterados; o fingerprint de software
  corrente S47 muda por incluir `extensions/s47/workflow.py`.

## Unreleased — S51-B baseline determinística sobre E23

- Registra o encerramento técnico do S51-A v2 com corpus real E23 congelado e
  reaberto: 23 documentos (3 NEWS, 10 SCIENTIFIC_ARTICLE e 10
  OFFICIAL_COMMUNICATION), selecionados por S15/S21 com isolamento e autorização
  de freeze específicos. A política v2 foi publicada em
  `458aee73386e7b76102252c177159000a3f8fff4`, com Quality `42330611504`
  aprovado. O freeze não constitui validação científica.
- Acrescenta adaptador experimental local que consome os PreparedDocuments
  congelados e executa a condição C0 `RULE_BASELINE`. Em 23 documentos, A05 teve
  18 sucessos e 5 abstenções; A06 e A08 tiveram 11 sucessos e 12 skips cada. O
  pacote privado registra 86 menções, zero eventos candidatos, 33 spans de resumo
  e zero erros, retries ou fallbacks. Não há gold nem métricas supervisionadas.
- Prepara, sem executar, a condição C1 local `gpt-oss-20b`: 44.502 tokens exatos
  nos 23 payloads A05 e teto conservador proposto de 1.575.382 tokens totais.
  A06/A08 ainda exigem contagem com upstream efetivo; não havia listener local e
  `PROCESS_LOCAL_LLM` não foi autorizado. Sem RAG, embeddings, índice, GCP,
  publicação Git/CI ou inferência LLM.

## Unreleased — S51-A v2, desenho prospectivo 3/10/10

- Acrescenta schema `s51-prospective-corpus-v2`, política fixa de 23 documentos
  e aprovação `s51-corpus-freeze-approval-v2`; compartilha direitos, inventários
  e seleção S15/S21 sem alterar o desenho v1.
- Preserva reabertura de produtor histórico e protocolo v1; valida quotas, seed,
  idioma e janela próprios da v2, sem redução automática ou autorização experimental.
- Incorpora decisões documentais de pesquisa como contexto, sem importar CSVs,
  admitir documentos ou transformar evidências de licença em direitos operacionais.
  Nova ablação RAG pendente; testes exclusivamente autorais TEST_ONLY.

## Unreleased — S51-A, preparação metodológica

- Especifica Protocolo A operacional, corpus prospectivo 10/10/10 e instrumentos
  A05/A06/A07/A08/A09/RAG, sem executar avaliação ou constituir corpus real.
- Reutiliza contratos de candidatos, direitos, identidades, seleção determinística
  e persistência privada; acrescenta aliases, isolamento e freeze específico.
- Ficha MOOD-AMR bloqueada para métricas enquanto compatibilidade/direitos não
  forem comprovados. Protocolo B e históricos preservados.

## Retificação documental — publicação S50-B, 06/11/2026

- S50-B foi publicado em `3a8feb1451c124a5f164e8a0618375848993a8dd`, parent
  `7971392683112619a01a5d40bd8f84e5d3b769d6`; Quality `42289766113`,
  quality/frontend completed/success. O registro Unreleased abaixo é histórico
  anterior ao push e sua pendência de publicação fica substituída por este adendo.
- TEST_ONLY_VALIDATED / VISUAL_REVIEW_PENDING; sem participação científica humana,
  inferência nova ou promoção das cinco verificações UI/UX adiadas.

## Unreleased — S50-B local e encerramento técnico S50-A/A09

- Registra fechamento funcional S50-A/A09, com verificações UI/UX explicitamente
  adiadas, e runbook sanitizado sem distribuição de bundles privados.
- Acrescenta boundary local opt-in para feedback autenticado, ticket de vista,
  reabertura canônica, SQLite append-only, idempotência e correções encadeadas.
- Integra painel funcional de revisão ao detalhe, separado de A09 e da ciência.
  S38 e rotas `/api` permanecem read-only. Sem inferência, GCP ou publicação.
- Testes e demonstração autoral são TEST_ONLY; não representam especialistas.

## Unreleased — A09 consultative explanation

- Acrescenta explicação allowlisted de resultados A09 persistidos: elegibilidade,
  política, justificativas, referências permitidas, exclusões de eventos e revisão
  humana indicada, sem recalcular score durante consultas S50-A.
- Diferencia score zero, ausência, abstenção, irrelevância, incompletude e falha;
  preserva scores experimentais nulos, candidatos não confirmados e alertas
  desabilitados. Painel React mantém códigos em detalhes técnicos.
- Preserva S34/S47, parsers, direitos, origens S35/S37 e históricos. Testes
  autorais não constituem avaliação científica nem aceite manual mobile/teclado.

## S50-A read-only batch presentation — published

- Reabre lotes funcionais e prospectivos pelos validadores de origem e projeta
  `s50-a-presentation-v1` por allowlist, com redação por direitos e falha fechada.
- Integra endpoints same-origin e a rota React `/s50` com schemas Zod próprios,
  overview, detalhe A05/A06/A08, evidências, RAG e A09 consultivo.
- Preserva S35/S37 e não executa coleta, pipeline, agentes, feedback S50-B, LIVE
  ou GCP; validação local usa apenas fixtures autorais.
- Publicada em `ca0ff8d327c97e8e1fd6159428cd2b9199036755`; hotfix Vite
  `46a1a83f16816634648838f19d2962b747a04e2d`. Aceite desktop observado; detalhe
  redigido, troca de origem, mobile e teclado permanecem verificações manuais.

## Unreleased — P0-B2 v7 canonical temporal readiness

- Deriva limites S41 da janela S43 explícita e cruza plano, Shutdown Plan,
  watchdog e dossiê persistidos antes da revisão B ou de qualquer leitura cloud.
- Separa prontidão offline de admissão LIVE: o modo inerte não espera t0, não
  valida/consome B e emite JSON terminal com exit code verificável; ausência de
  resultado terminal não é PASS.
- Preserva os gates LIVE e a v7 histórica, rejeitada por deadline v6 herdado antes
  de intent, cloud ou geração; não reescreve dossiê nem recibos B selados.

## Unreleased — P0-B2 v6 Recovery A evidence binding

- Substitui o gate inerte baseado apenas em `recovery-result.json/status` por
  `s49-prior-recovery-evidence-v1`, que reabre plano, autorização, manifesto,
  resultado e readbacks físico/lógicos da Recovery A anterior.
- Aplica o mesmo validador no `preflight()` compartilhado pelos caminhos inerte
  e LIVE e confirma novamente a baseline limpa no readback atual antes de intent
  ou mutação cloud.
- Rejeita ausência, adulteração, plano/instância divergente e scheduling residual;
  preserva Recovery A consumida como evidência histórica, sem convertê-la em
  autorização operacional da nova sessão.

## Unreleased — P0-B2 v5 A06 generation contract

- Preserva a rejeição histórica de A06 e reforça prospectivamente o prompt com
  exemplos sintéticos mínimos para citações literais, arrays vazios e vínculos de
  eventos, sem coerção, reparo, retry ou relaxamento do parser.
- Mantém parsers, agentes, RAG, parâmetros LIVE, direitos e históricos inalterados;
  constrained decoding permanece fora do escopo até validação do runtime/modelo.

## Unreleased — P0-B2 v4 token preflight journal

- Corrige a rejeição de `token_preflight` antes do consumo da tentativa A05.
- Valida evidência sanitizada de tokens e seu hash na gravação e reabertura;
  preserva eventos históricos e rejeição de estágios desconhecidos.
- Reproduz o defeito offline com o payload v4 e tokenizador exato; testes
  interceptam transporte, sem geração, GCP, retry ou alteração dos históricos.

## Unreleased — P0-B2 exact generative tokenizer

- Adiciona adaptador mínimo de tokenização gpt-oss-20b que verifica hash integral
  do GGUF, árvore/binário llama.cpp b11429 e template Jinja antes de contar o
  envelope S49 com `llama-tokenize`, sem geração.
- Liga o contador ao preflight, workload e driver existentes; identidade arbitrária,
  TEST_ONLY, payload/modelo/runtime/template divergente ou artefato ausente falham
  antes de cloud, output, auditoria, scheduling, watchdog ou consumo de autorização.
- Preserva 16K LIVE, reserva total de 1.024 tokens para reasoning+final, três
  chamadas/60K e zero retry/fallback. Nenhum LIVE, GCP, documento real, commit ou
  push foi executado.

## P0-B2-T — governed LIVE projection

- Adiciona projeção prospectiva de direitos autorais/destino para o plano S49,
  sempre separada da aprovação operacional e bloqueando TEST_ONLY em LIVE.
- Sela e reabre a opção MultiQuery no caminho S49 existente, sem novo grafo,
  índice, executor ou busca durante a verificação; recuperação simples segue padrão.
- Adiciona preflight exato injetável antes de cada chamada LIVE. Nesse checkpoint,
  substitutos TEST_ONLY permaneciam PENDING e o runtime/GGUF ainda não haviam sido
  carregados; o incremento P0-B2 acima preserva esse registro histórico.

## Unreleased — P0-B1-D individual historical PREPARE bridge

- Adiciona `p0-historical-individual-preparation-v1`, com verificador isolado do
  produtor original, prova física/lógica selada e revalidação pela interface
  corrente, sem PREPARE, direitos novos ou autorização de execução.
- Adiciona referência explícita para N2/C1R no compositor, preservando o vínculo
  dos direitos com a referência PREPARE original e mantendo o caminho
  `CURRENT_PREPARATION` estrito.
- Verifica privadamente N2/C1R e a composição das seis posições; não persiste
  novo manifesto/plano, não executa documentos, LIVE ou GCP.

## Unreleased — P0-B1-D post-pilot persistence

- Corrige prospectivamente P0-B1-D com `result.json` compacto e reabertura dos
  seis registros completos, sem elevar o limite S39 de 1 MiB; adiciona seleção
  literal A08 SIMULATED opt-in e orçamento plan-bound de 32K para A05/A06/A08,
  preservando primário 8K, três chunks RRF e a execução real parcial original.

## Unreleased — P0-B1-D composed manifest

- Added a versioned, read-only composition for three immutable PREPARE bundles,
  exact historical transition evidence and the existing R1 index.
- Added artifact-bound prospective use-rights references and explicit S51
  `NOT_CONSTITUTED` isolation without fabricating members or execution approval.
- Kept the six-document manifest blocked while N2/C1R rights and normalized
  calibration/historical inventories remain unresolved; no execution occurred.

## P0-B1-D — PREPARE editorial concluído localmente

- As decisões específicas PREPARE de N2 e C1R produziram dois bundles privados,
  independentes e reabertos; RawDocument, PreparedDocument, direitos, recortes e
  recibos permanecem fora do Git.
- O conjunto contém seis consultas preparadas e o índice R1 anterior preservado.
  N2/C1R continuam sem EMBED, DISPLAY, PROCESS_SIMULATED ou TRANSMIT.
- Manifesto final e EXECUTE_SIMULATED permanecem pendentes; nenhum INDEX novo,
  agente sobre documento real, inferência LIVE ou operação GCP ocorreu.

## P0-B1-D — admissão prospectiva de recortes editoriais, local

- Adiciona `p0-editorial-excerpt-admission-v1`: origem/resposta hash-pinned, regra
  `reviewed-editorial-ranges-v2`, faixas completas, recomposição, omissões e
  limitações obrigatórias antes de admitir `editorial_excerpt`.
- Mantém os cinco escopos históricos e o PreparationService; testes autorais
  falham fechados para adulteração de HTML, hashes, offsets, direitos e permissões.
- Gera planos PREPARE privados separados para N2/C1R, sem HUMAN_DECISION e sem
  executar PREPARE. R1, cinco preparados e transições anteriores permanecem
  inalterados; sem INDEX, agentes, LIVE, GCP ou publicação Git.

## P0-B1-D — orçamento A08 prospectivo e recortes editoriais privados

- Opt-in versionado até 32.000 em A08 SIMULATED; A05/A06 em 16.000, legado S37
  em 4.000, primário prospectivo até 8.000. Mesmos prompts, parser e grafo.
- Orçamento exato persistido/reaberto; resposta sintética longa continua sujeita
  ao parser de saída. Capacidade LIVE por tokens permanece gate P0-B2.
- N2/C1R adquiridos e recompostos privadamente. Escopo editorial_excerpt bloqueado
  na admissão P0-A atual; nenhum PREPARE ou HUMAN_DECISION criado.
- Novo vínculo de transição independente; R1 e artefatos anteriores preservados.
  Sem agentes reais, LIVE, GCP ou publicação Git.

## P0-B1-D — transição exata de artefatos, local

- Adiciona `p0-artifact-transition-v1`, restrito aos fingerprints e à exportação
  histórica necessários ao P0-B1-D, sem allowlist genérica.
- Reabre PREPARE/INDEX com o verificador original isolado e hash-pinned; confirma
  as interfaces e direitos atuais e persiste uma prova prospectiva independente.
- Reutiliza R1 sem embeddings ou reindexação e mantém o vínculo incapaz de
  autorizar EXECUTE_SIMULATED. N2/C1R permanecem apenas proposta editorial.
- Nenhuma fase real, agente, LIVE, GCP, commit, push ou CI foi executado.

## P0-B1-D — compatibilidade prospectiva de entrada, local

- Política explícita 8.000/16.000, legado 4.000; hooks SIMULATED no executor e
  verificador existentes, sem alterar mensagens, parser, modelo ou StateGraph.
- Orçamentos por etapa persistidos e reabertos; fixture longa bloqueia A08 antes
  da chamada, sem truncamento. N1R real não executado.
- Propostas editoriais N2/C1R privadas, sem offsets fictícios ou novos snapshots.
- R1/PREPARE preservados e verificados no código original; naquele checkpoint,
  a transição governada ainda estava pendente e foi fechada na seção acima.

## P0-B1-D — engenharia local governada, sem publicação

- Composição de planos P0-A e recuperação multiconsulta no StateGraph existente,
  com decisão por hash, persistência exclusiva e verificador próprio.
- Extrator editorial local limitado e testes autorais; snapshots privados separados
  da preparação, indexação e execução que dependem de decisões humanas efetivas.
- Dois planos PREPARE autorizados materializaram cinco preparados privados. N1R
  excede o limite S37 de entrada; plano INDEX de R1 aguarda aprovação independente.
- Nenhuma inferência LIVE, GCP, execução real dos agentes ou alteração histórica.

## P0-A — admissão prospectiva local, sem publicação

- Adiciona extensão separada de pré-admissão, preparação, índice e manifesto
  congelado, com permissões por operação e decisões privadas vinculadas ao plano.
- Reutiliza ingestão/S11, S48/S49 SIMULATED e persistência/reabertura existentes;
  não altera runner v1, modelo, prompts, parsers ou fingerprints históricos.
- Adiciona regressões autorais de direitos, isolamento, proveniência, falhas,
  concorrência e reabertura. Nenhum documento real, LIVE, GCP ou ciência executados.

## Integração funcional por lote — engenharia local offline

- Adiciona manifesto fechado, direitos, campos autorizados e isolamento explícito
  entre piloto, S51, calibração, fixtures históricas e fontes do índice S48.
- Compõe ingestão, PreparationService e grafo S49 SIMULATED com persistência
  exclusiva, reabertura sem execução e projeção privada para S50-A.
- Adiciona regressões de admissão, roteamento, falhas individuais, adulteração,
  concorrência e exibição. REAL_DOCUMENT/LIVE bloqueados nesta API.
- Preserva S49 v18, fingerprints históricos, S50/S51 e gates científicos;
  nenhuma operação GCP, commit ou push nesta implementação.

## S49 pós-v18 — fechamento técnico e prontidão científica

- Consolida três agentes LIVE válidos, checkpoints, grafo e shutdown verificados
  para uma entrada autoral; preserva todos os recibos privados e históricos.
- Documenta a causa reproduzida de result_sha256 null na CLI, sem alterar produção.
- Prepara proposta de avaliação A05/A06/A08, denominadores operacionais e
  experimentos RAG/A09 separados, mantendo decisões humanas pendentes.
- Prepara revisão Recovery A por readback somente leitura; sem nova LIVE ou push.
- Separa Protocolo A exploratório de B confirmatório e audita 15 componentes
  funcionais, preservando a conclusão acadêmica delimitada sem criar gold fictício.

## S49 pós-v16 — evidência A06 explícita e diagnóstico sanitizado

- Reproduz a rejeição histórica de fields não canônicos e uncertainty null.
- Explicita a instrução A06 no S49, preservando os parsers históricos.
- Preserva códigos fixos de diagnóstico e testa rejeição, proveniência e downstream.
- Documenta A05 válido, A06 inválido, A08 bloqueado e shutdown confirmado;
  prepara Recovery Plan privado sem mutação ou nova sessão.

## S49 pós-v15 — observador limitado e checkpoints por agente

- Mantém foreground e acrescenta observação independente privada, limitada ao
  teto da sessão; perda do observador/launcher veta os gates seguintes.
- Persiste e reabre checkpoints após validação contratual de cada agente, sem
  convertê-los em resultado final ou evidência científica.
- Prepara Recovery Plan por readback somente leitura, preservando a v15 e seu
  diagnóstico inconclusivo; recuperação e publicação permanecem pendentes.

## S49 pós-v15 — forense de lifecycle do supervisor

- Reabre as evidências privadas da v15: A05 gerou resposta e usage; A06 somente
  `request_sent`; o grafo e o supervisor não emitiram recibos finais.
- Reproduz offline a diferença entre timeout de A06 com supervisor vivo e perda
  abrupta do processo controlador, sem atribuir causa-raiz não comprovada à v15.
- Rejeita recibo supervisor ausente com erro contratual explícito; preserva
  v15, scheduling residual e avaliação científica pendente.

## S49 pós-v13 — convergência do contrato de autorização

- Identifica a causa-raiz na emissão manual do recibo, que transformou uma
  referência opaca selada; igualdade literal e fingerprints permanecem intactos.
- Adiciona helper prospectivo de referência neutra e emissão de recibo que copia
  literalmente o `ShutdownPlan`, sem fabricar decisão humana.
- Valida sessão B, grant, S42 e shutdown serializados antes de cloud/claims,
  rejeitando ausência, adulteração, versão/hash/principal divergentes e consumo.
- Preserva integralmente v13 e seus recibos; nenhuma GCP, v14 ou inferência nova.

## S49 v13 — rollover temporal para revisão B

- Preserva integralmente a v12 e prepara dossiê privado independente para
  27/10/2026 às 17:30 BRT, sem reaproveitar hashes ou autorização.
- Revalida por leitura identidade, `TERMINATED`, zero operações, baseline limpa,
  firewall, DNS/HTTPS/admin e os fingerprints atuais.
- Mantém STOP lógico 18:01, GCE/watchdog 18:06 e teto rígido 18:10 BRT, com
  reservas de 300 s e 240 s e sem deslocamento automático dos marcos.
- Preflight TEST ONLY e regressões temporais aprovados; nenhuma mutação GCP,
  autorização B, inicialização, SSH/IAP ou geração ocorreu.

## S49 v12 — prontidão instrumentada para revisão B

- Registra a recuperação A concluída e novo readback somente leitura com baseline
  administrativa limpa, VM `TERMINATED` e zero operações pendentes.
- Prepara dossiê privado independente com reserva prospectiva GCE de 240 s,
  mantendo reserva S41 de 300 s, teto de 40 min e limites experimentais anteriores.
- Vincula diagnósticos pré-grafo e generativos, watchdog e artefatos atuais; o
  preflight usa aprovações apenas em memória TEST ONLY e não cria autorização B.
- Revalida DNS/HTTPS/admin em amostra limitada e regressões locais, sem scheduling,
  START, SSH/IAP, inferência, commit, push ou CI remoto.

## S49 — revisão de confiabilidade operacional pós-v11

- Documenta sondagem limitada DNS/HTTPS/admin e readback somente leitura.
- Compara margens GCE de 90/180/240 s com contratos e relógio virtual; recomenda
  240 s para aprovação prospectiva, sem mudar runtime ou planos históricos.
- Prepara Recovery Plan privado independente, sem autorização ou mutação;
  sessão B permanece bloqueada e não há novo dossiê LIVE.

## S49 — diagnóstico pré-grafo pós-v11

- Recupera evidência local de falha DNS administrativa, preservando a incerteza
  da primeira exceção e o recibo SHUTDOWN_UNCONFIRMED original.
- Preserva primeira falha antes do cleanup, com auditoria privada limitada e
  suplemento S41 verificado separadamente do resultado de shutdown.
- Limita leitura ao orçamento de boot e rejeita confirmação tardia de shutdown.
- Reavalia a reserva GCE após stop observado de 132,912 s; sem nova sessão LIVE.

## S49 — diagnóstico forense prospectivo pós-v10

- Preserva v10 ABORTED/TERMINATED e explicita que a causa operacional exata não
  é recuperável dos recibos; slot lógico não comprova spawn ou POST.
- Adiciona journal privado sanitizado por etapa, callback opt-in S41 e observer
  HTTP S37, com PID/exit code, códigos permitidos, usage observado e hashes.
- Regressões offline do entrypoint, transporte, IPC, gates e persistência;
  sem nova inferência, alteração científica ou operação GCP.


## 2026-10-26 — gate temporal S49 e preservação pós-v8

- Admissão temporal/reserva antes de scheduling e consumo S41; reserva exclusiva
  local impede mutações concorrentes e não pode ser reutilizada após incerteza.
- Limpeza do watchdog próprio em rejeição pré-start; `NOT_OPENED` preservado
  somente em aborto sem geração. Start incerto mantém STOP obrigatório.
- Regressões de fronteira, concorrência, recibo adulterado e CLI/supervisor/spawn
  concretos com fronteiras externas TEST ONLY. Modelo/parser/RAG preservados.
- Diagnóstico corrige a atribuição anterior: `DEADLINE_MISMATCH` é a primeira
  rejeição reproduzível; recibo v8 original e históricos v3–v8 não são reescritos.
- Readback somente leitura confirma scheduling consumido; nova recuperação e
  sessão continuam dependentes de autorizações próprias. Nenhuma geração nova.

## 2026-10-25 — regressão integrada do entrypoint S49

- Teste inicia o módulo operacional real e atravessa supervisor, três workers
  spawn, grafo, parser, persistência e reabertura com fronteiras externas simuladas.
- Casos negativos cobrem wrapper inseguro, falha de transporte e reutilização.
- Runtime e contratos preservados; dossiê prospectivo independente, sem reutilizar
  as aprovações v5. Nenhuma nova inferência ou mutação cloud nesta preparação.

## 2026-10-25 — S49 v5 abortado e gate do entrypoint

- Recuperação, start único, SSH/IAP, readiness e shutdown foram observados; VM
  `TERMINATED` confirmada por supervisor e readback independente.
- Wrapper efêmero reimportado pelo `spawn` falhou antes do transporte: A05
  `EXECUTOR_FAILED`, A06/A08 `SKIPPED`, sem resposta, usage, retry ou fallback.
- Execução LIVE agora exige `python -m s49.operational_driver` antes de qualquer
  mutação, prevenindo recorrência por wrappers não versionados.

## 2026-10-24 — referência contextual S49 v2 após LIVE parcial

- Sessão v4 executou uma chamada A05 LIVE com contexto enviado, mas rejeitou o par
  contextual inexistente; A06/A08 ficaram `SKIPPED` e a VM foi confirmada
  `TERMINATED`, sem retry ou fallback.
- Envelope agora expõe allowlist canônica e exige cópia literal de `id`/`sha256`;
  gate pré-POST e parser continuam fail-closed, sem reparo heurístico.
- Testes cobrem referências válidas/inválidas, rota completa, subprocesso `spawn`,
  IPC e HTTP loopback reais. Correção verificada somente offline; nova sessão exige
  fingerprints, planos e autorizações novos.

## 2026-10-24 — recuperação offline do worker S49

- Confirmada a causa da falha v3: o wrapper privado executava o fluxo operacional
  durante a reimportação feita por `multiprocessing spawn`.
- Adicionado bootstrap versionável protegido por `__main__`, sem valores privados
  embutidos; preflight e execução continuam nas fronteiras S49 existentes.
- Prova offline usa `spawn`/Pipe/cancelamento reais do S41 com executor SIMULATED:
  A05/A06/A08, A07/A09, persistência e reabertura independente foram validados.
- Falhas de importação, pickle, processo, IPC, timeout, cancelamento, resposta e
  exclusividade permanecem fail closed. Nenhuma operação cloud ou geração LIVE.

## 2026-10-24 — tentativa S49 LIVE abortada com shutdown confirmado

- Sessão supervisionada recuperou o scheduling, iniciou uma vez e atravessou
  S48 retrieval/contexto no mesmo LangGraph.
- Um slot A05 foi consumido, mas o worker falhou por reimportação do driver privado
  no `multiprocessing spawn`; nenhuma resposta ou envio ao endpoint foi confirmado.
  A05 ficou `OPERATIONAL_ERROR`; A06/A08, `SKIPPED`; zero retry/fallback.
- Supervisor e readback administrativo independente confirmaram a VM exata
  `TERMINATED`, zero operações pendentes e recibos privados íntegros.
- S49 LIVE permanece não comprovado; nenhuma publicação, CI ou promoção científica.

## S49 — convergência generativa offline

- Auditoria final: consulta distingue grafo e shutdown supervisor, com revalidação
  de observações/tempo/contagem e resultados por agente. Dossiê prospectivo v2,
  hashes anteriores obsoletos, autorizações ainda pendentes.

- Portas tipadas A05/A06/A08 no mesmo grafo, com parser e transporte históricos.
- Workload/worker prospectivos no supervisor S41 e gates S42/S43 reutilizados.
- Proveniência de contexto enviado, respostas, uso de tokens e recibos separados.
- Seleção literal de resumo, encaminhamento sem score e consulta sem reexecução.
- Demonstração com embeddings reais, regressões e dossiê LIVE pendente de aprovação.
- ADR-049; sem geração real, commit, push ou CI remoto nesta etapa.

## S48 — recuperação semântica funcional

- Publicação confirmada no commit
  `1a339819383fab8bb90aa1146a2faec5859112ae`; Quality 40048511800
  `completed/success`, com jobs `quality` e `frontend` aprovados.

- Encoder CPU MiniLM ONNX fixado, chunking rastreável, índice e busca FAISS semânticos.
- Integração nos hooks S42 com mensagens/parsers S43, rotas S44 e componentes S47;
  consumo textual instrumentado, controles negativos e evidências literais separadas.
- Grants por artefato, envelopes privados exclusivos, consulta e auditoria sanitizada.
- Demonstração autoral real, repetição lógica, reabertura independente e regressões.
- ADR-048, contrato e rastreabilidade; nenhuma geração LIVE ou avaliação científica.

Detalhes em [contrato S48](docs/s48-semantic-rag-v1.md) e
[verificação](docs/development.md#s48--recuperação-semântica-e-consumo-offline).

## S47 — integração funcional offline

- Admissão prospectiva por RawDocument/RightsRecord, validade e finalidade local.
- Reutilização do StateGraph S42/S44 com baseline explícita e A07 lexical opt-in.
- A09 preserva S34 e encaminha extrações experimentais válidas sem score/alerta.
- Persistência privada exclusiva, consulta CLI e reabertura sem agentes em outro processo.
- Demonstração autoral; dados reais, LIVE no grafo e ciência não executados.
- [Contrato, limites e comandos](docs/s47-offline-integration-v1.md).

## S45-F — auditoria final offline

- Reabertura privada vincula a proveniência do resultado ao plano; regressão
  reproduzida com envelope recalculado, sem alterar registros históricos.
- Corrigida tipagem do validador S44; testes adicionais de valores ausentes,
  concorrência local, exclusividade e rejeição de transporte não sintético.
- Compatibilidade operacional A/B distinta do gate científico legado; auditoria em
  [s45-final-audit](docs/s45-final-audit.md). Revisão humana permanece pendente.

## 2026-10-22 — S45, consolidação offline e preparação humana

- Preserva guia v1 e prepara matriz de decisões sem freeze.
- Reabre os 60 S21/S24; ponte explícita para contratos humanos existentes, sem entrega ou anotação.
- Corrige falhas downstream/preparação S44 e acrescenta persistência privada idempotente e pendências de revisão.
- Especifica consumo contextual reutilizando S42/S43 e comparação RAG futura.
- Suspende publicação dos três predecessores por falha reproduzida na auditoria; nenhum push/CI novo.

## 2026-10-22 — protocolo científico e gate de avaliação preparados

- Reutiliza corpus, anotações/adjudicação e evaluator v2; não cria ground truth
  paralelo nem altera fórmulas históricas.
- Acrescenta metadata suplementar versionada para fonte/direitos, grupos/splits,
  dimensões One Health, entidades, eventos e revisão.
- Retorna `NOT_EVALUATED` sem referência resolvida ou com erros operacionais,
  `ENGINEERING_ONLY` para fixtures e comparação humana ainda sujeita aos gates do
  estudo.
- Documenta seleção, vazamento, rubricas e métricas por etapa. Dataset, anotação,
  agreement, freeze, gold, splits e avaliação científica continuam não executados.

## 2026-10-22 — S44-M integra classificação contratual ao LangGraph

- Injeta `Classifier` na topologia S42 existente, sem criar segundo grafo e sem
  modificar os módulos fingerprintados S42-M/S43-M.
- Exercita `LlamaClassifier` e parser S37-v2 com transporte simulado; registra
  proveniência, identidade esperada, telemetria, evidências e hash S12.
- Encaminha somente `relevant` aos componentes S32/S33/S34. Irrelevante,
  abstenção, resposta inválida, timeout e erro operacional permanecem distintos.
- Mantém o retrieval FAISS validado com `consumed_by_classifier=false` e rejeita
  alegação LIVE no grafo offline. Nenhuma rede, GCP ou avaliação científica.

## 2026-10-22 — S41-P LIVE concluído e evidência A09 verificada

- Reabre plano, recibo lógico/semântico, seis tentativas, postflight e auditoria
  privada do primeiro piloto S41 sem modificar os artefatos históricos.
- Confirma três inferências reais e três `ClassificationResult` válidos sobre as
  fixtures autorais S37: `relevant`, `irrelevant`, `relevant`, com zero retry,
  fallback ou erro operacional.
- Registra 4.326 tokens de entrada, 510 de saída, 115,747 s de inferência e
  401,312 s de workflow; os 285,565 s restantes permanecem envelope operacional
  agregado. A transição observada 503→200 (65,601 s) não é tratada como todo o
  tempo de carregamento.
- Confirma STOP, `TERMINATED`, zero operação pendente e scheduling consumido ainda
  configurado. Respostas, recibos e dados privados permanecem fora do Git.
- Fecha apenas a evidência técnica de inferência real. Ground truth, métricas,
  validação científica, integração LangGraph LIVE e gates humanos continuam
  pendentes.

## 2026-10-22 — S43-P encerrado e piloto S41 LIVE pronto para autorização

- Registra o ensaio real independente com uma inicialização, timestamp derivado GCE,
  SSH/IAP, loading HTTP 503, health/model discovery autenticados, identidade do
  `gpt-oss-20b`, timer guest e encerramento `TERMINATED` em 287,434 s.
- Reabre 24 artefatos privados selados, confirma túnel encerrado, zero operações
  pendentes e `generation_calls=0`; o scheduling consumido permanece protegido.
- Prepara novo dossiê privado S41 para os três snapshots autorais, preservando
  adapter/parser v2, parâmetros, limite de três chamadas, zero retry/fallback,
  orçamento e shutdown. Nenhuma mutação, geração ou autorização foi executada;
  A09 real continua pendente e não há conclusão científica.
- Reabre os artefatos efetivos no preflight final, percorre os três snapshots pelo
  adapter/parser v2 com somente fronteiras externas substituídas e renova o readback
  administrativo somente leitura; fingerprints e hashes privados permanecem válidos.

## 2026-10-22 — S43-P: contrato temporal do watchdog corrigido

- Preserva a tentativa real encerrada em `WATCHDOG_NOT_ARMED`: scheduling aplicado,
  VM `TERMINATED` e zero start, SSH, HTTP ou geração.
- Separa o STOP normal em `planned_stop` do watchdog de contingência em
  `terminationTime`, mantendo o teto posterior e o limite interno de 300 segundos.
- Centraliza construção/validação do lease, compara seu hash antes do scheduling e
  novamente no armamento, e rejeita divergência ou reserva insuficiente sem mutação.
- Testa o entrypoint concreto, janela histórica de 390 s, janela válida de 90 s,
  perda do watchdog e shutdown pós-start somente com fronteiras externas simuladas.
  Nenhuma operação cloud ou inferência ocorreu nesta correção.

## 2026-10-22 — S43-P: preflight e janela S41/S43 integrados

- Preserva o NO-GO operacional antes de start que revelou output de auditoria sob
  diretório protegido e deadlines S41 posteriores aos marcos S43 aprovados.
- Introduz dossiê v2 com output privado irmão e validação de output novo antes de
  qualquer mutação; resultados e recibos deixam de ser gravados no dossiê.
- Projeta deadline S41 no `terminationTime`, `stop_at` no STOP planejado e
  `finish_at` no teto de confirmação S43, sem alterar o contrato S41 LIVE.
- Antecipa Config, autorização, plano, tempos, diretório, identidade, baseline,
  custo, concorrência, credenciais e firewall para antes de `set-scheduling`.
- Exercita a CLI concreta com fronteiras GCP/SSH/HTTP offline: sucesso completo,
  falhas determinísticas sem mutação, resposta incerta e shutdown após start.
  Nenhuma operação cloud real ou inferência ocorreu.

## 2026-10-21 — S43-P: baseline canônica do firewall corrigida

- Centraliza o fingerprint da política completa de firewall, normalizando array e
  wrapper `items`, ordenando regras e rejeitando conjuntos vazios como baseline.
- Move a comparação para antes de `set-scheduling` no executor do ensaio e mantém
  a revalidação S42 antes do start e durante a observação.
- Preserva a tentativa real encerrada com `FIREWALL_CHANGED`, zero start e zero
  geração. Nenhuma nova operação GCP foi executada durante a correção.

## 2026-10-21 — S43-P: executor do ensaio sem geração verificado offline

- Acrescenta entrypoint concreto, dry-run por padrão, para recuperação explícita
  do scheduling consumido e execução separada do ensaio sem geração.
- Limita o ensaio a túnel loopback local `18080`, `GET /health` e
  `GET /v1/models`, com Bearer privado, identidade do modelo, timer guest e
  shutdown verificável; loading 503 é registrado sem fabricar a transição.
- Testes offline cobrem preparação, hashes, recuperação, readback incerto,
  scheduling do ensaio e zero geração. O preflight real foi somente leitura;
  mutações GCP e a sessão operacional aguardam autorizações hash-bound.

## 2026-10-21 — S43-P: manutenção operacional protegida verificada

- Executa uma única manutenção real pelo adaptador versionado, com scheduling GCE
  absoluto, watchdog, inibidor local, SSH/IAP estrito e zero geração.
- Confirma em `RUNNING` o timestamp derivado, instala e atesta o timer guest de 55
  minutos e encerra a VM em `TERMINATED`; readback final não encontra operações
  pendentes e preserva o scheduling da sessão.
- Mantém recibos privados fora do Git. O ensaio sem geração e o piloto LIVE
  continuam pendentes; nenhuma inferência ou promoção científica ocorreu.

## 2026-10-21 — S43-P: adaptador concreto de manutenção verificado offline

- Implementa `GcpMaintenancePort` e entrypoint dry-run por padrão, conectando o
  diário append-only a scheduling/readback GCE, start único, watchdog S42,
  prontidão administrativa, SSH/IAP, instalador guest, atestação e shutdown.
- Acrescenta execução estruturada e sanitizada de SSH/SCP, fingerprints de software,
  firewall, orçamento, janela e autorização reabertos antes das mutações.
- Testes de integração percorrem o entrypoint, o adaptador concreto e o orquestrador
  com GCP/guest simulados, incluindo falhas e STOP obrigatório. Nenhuma operação
  real, instalação guest, inferência, push ou CI remoto ocorreu neste checkpoint.

## 2026-10-21 — S43-P: contrato `terminationTimestamp` alinhado ao GCE

- Corrige a leitura do campo derivado da raiz incorreta para o caminho REST oficial
  `resourceStatus.scheduling.terminationTimestamp` e aceita representações RFC 3339
  distintas somente quando representam o mesmo instante.
- Separa ausência transitória prospectiva, formato inválido e valor divergente;
  apenas a ausência admite novo polling administrativo dentro do orçamento de boot,
  antes de SSH e com autorização, watchdog, deadline e reserva revalidados.
- Acrescenta recibos sanitizados append-only e regressões do controlador real.
  Nenhuma GCP, SSH, systemd ou inferência foi executada; a manutenção histórica e
  suas autorizações consumidas permanecem imutáveis.

## 2026-10-21 — S43-P: manutenção protegida abortada antes de SSH

- Executa sob autorizações por hash a transição explícita do scheduling anterior
  para `terminationTime=14:18:30Z`/STOP, com baseline limpa e readback independente
  enquanto a VM estava `TERMINATED`.
- A única inicialização alcançou `RUNNING`, mas o guard falhou fechado com
  `TERMINATION_TIMESTAMP_MISMATCH` antes de SSH; o recibo disponível não distingue
  campo ausente de valor divergente no payload administrativo não persistido.
- O shutdown confirmou `TERMINATED` em 172,999 s. Houve zero tentativas SSH, zero
  geração e nenhuma instalação guest; ensaio e LIVE continuam bloqueados. Recibos
  privados permanecem ignorados e a autorização não pode ser reutilizada.

## 2026-10-21 — S43-P: gates finais de manutenção fechados offline

- Define `maximum_vm_seconds` desde o início mínimo do pedido de start e conserva
  30 s de tolerância do provedor + 60 s de confirmação dentro do teto; a proposta
  anterior com `terminationTime` no último segundo foi supersedida.
- Torna `START_INTENT` uma reivindicação atômica de uso único, reabre a autorização
  nos gates externos e exige atestação guest integral após instalar o timer.
- Readback somente leitura confirmou VM TERMINATED e o scheduling vencido esperado.
  Nenhuma mutação GCP, start, SSH, inferência, autorização consumida ou push ocorreu.

## 2026-10-21 — S43-P: orquestrador append-only recuperado offline

- Substitui o heredoc operacional efêmero por fluxo sanitizado e testável: cada
  observação gera evento sequencial, exclusivo, reabrível e sem ponteiro `latest`.
- Cobre concorrência entre processos, retomada, duplicidade, falha de escrita,
  deadline, watchdog, SSH, shutdown e proibição de reiniciar sessão consumida.
- Acrescenta recuperação explícita do scheduling expirado, vinculada à identidade,
  fingerprint e nova aprovação. Nenhuma GCP, SSH, systemd ou inferência foi executada;
  nova manutenção aguarda autorização.

## 2026-10-21 — S43-P: shutdown administrativo implantado; manutenção abortada

- Separa a aprovação do ensaio S43 da autorização S41 LIVE, reabre revogação em
  cada gate e impõe `start_not_before` imediatamente antes do start.
- Aplicou e confirmou `terminationTime`/STOP na VM exata sob plano aprovado. A
  única inicialização chegou a STAGING, mas o fluxo privado abortou antes de SSH ao
  tentar sobrescrever recibo imutável; nenhum timer guest foi instalado.
- Shutdown e readback confirmaram `TERMINATED` em 165,454 s, com zero geração e
  nenhum ensaio. Autorização consumida; retry, ensaio e LIVE continuam bloqueados.

## 2026-10-20 — S43-P: encerramento independente e pré-ensaio preparados

- Prepara `terminationTime` absoluto com ação STOP no boundary GCP existente,
  autorização/hash, detecção de concorrência, readback e rollback somente após
  `TERMINATED`; nenhum comando administrativo é executado implicitamente.
- Acrescenta timer guest versionado de 55 minutos, instalador para futura manutenção
  autorizada e atestação de active/enabled, próximo disparo e hashes.
- Acrescenta ensaio S42 sem geração e template de dossiê. Tudo foi verificado com
  fakes offline; GCP/systemd reais, ensaio e LIVE permanecem pendentes.

## 2026-10-20 — S43-P: contrato 503 consolidado no runtime fixado

- A evidência sanitizada versionada registra health 200, sem corpo bruto do 503;
  por isso somente o envelope `error` integral documentado pelo commit fixado do
  llama.cpp permanece transitório.
- Os formatos `status` e `error.message` incompleto voltam a falhar fechado. Método,
  rota, status, Content-Type, deadline e ausência de retry de geração permanecem.

## 2026-10-20 — S43-P: compatibilidade verificada de loading HTTP 503

- Esse checkpoint ampliou temporariamente a allowlist; a auditoria posterior acima
  a restringiu ao único envelope sustentado pelo runtime fixado.
- Acrescenta teste de loading até o deadline com stop confirmado, sem POST,
  reinício ou retry de geração; respostas fora da allowlist falham fechado.
- Preserva a recomendação de timer guest curto mais `terminationTime`/STOP e o
  roteiro SSH sem geração; nenhuma infraestrutura foi alterada.

## 2026-10-20 — S43-P: fechamento offline dos gates técnicos e operacionais

- Corrigiu naquele checkpoint o 503 transitório de `/health` para o envelope
  `error` integral documentado pelo runtime. A allowlist de compatibilidade foi
  ampliada prospectivamente no registro posterior acima.
- Define timer guest curto mais `terminationTime` administrativo/STOP como proteção
  prospectiva em camadas; nenhuma mudança de systemd ou GCP foi executada.
- Especifica ensaio SSH/IAP equivalente sem geração e confirma que stderr, grupos,
  cleanup e limites permanecem adequados offline. LIVE continua NO-GO até ensaio e
  encerramento independente serem implantados e verificados.

## 2026-10-20 — S43-P: auditoria final offline de prontidão

- HTTP 503 só é repetido quando `/health` retorna o JSON exato de carregamento;
  respostas desconhecidas, autenticação, servidor e identidade falham fechadas.
- Stderr de SSH passa a ser drenado continuamente, sem persistência bruta; excesso
  de 64 KiB falha fechado e não bloqueia o processo. Cleanup cobre todas as trocas.
- Auditoria registra como gates LIVE a proteção curta independente do host e a
  equivalência operacional do comando SSH automatizado. Nenhuma operação GCP.

## 2026-10-20 — S43-P: preservação sanitizada do diagnóstico manual

- Scripts auxiliares de pré-flight e inspeção do guest passam a ser versionados
  com allowlist local; toda saída administrativa, logs e artefatos produzidos
  continuam privados e ignorados por Git.
- Síntese documental separa conectividade/serviços validados manualmente do
  ensaio S43-P abortado e da correção SSH/IAP ainda pendente de revalidação cloud.

## 2026-10-20 — S43-P: prontidão SSH/IAP corrigida offline

- Estado `RUNNING` deixa de equivaler a SSH pronto: túnel e health compartilham
  o orçamento de boot e usam polling com backoff limitado por deadline.
- Timeouts/refused/backend IAP transitórios podem ser repetidos sem novo start;
  autenticação, host key, porta, forwarding e erros desconhecidos falham fechados.
- Stderr permanece somente em memória e resulta apenas em códigos sanitizados;
  cada processo SSH falho é encerrado antes da tentativa seguinte.
- Testes offline cobrem atraso de 47 segundos, falha persistente/permanente,
  watchdog, deadline e limpeza. Nenhuma operação GCP ou geração foi executada.

## 2026-10-20 — S43-P: diagnóstico direcionado SSH/IAP

- Confirmada tentativa do túnel local 8080; identidade, OS Login/chave pública
  e firewall auditados somente leitura. Ensaio posterior confirmou timeout de banner.
- Helper prospectivo captura códigos sanitizados de stderr, sem alterar S41/S42,
  timeouts, autenticação ou portas; 128 testes direcionados aprovados.
- Ensaio diagnóstico aprovado por hash: 151,799 segundos, SSH 255 com
  BANNER_TIMEOUT/CONNECTION_TIMEOUT, zero gerações e TERMINATED confirmado.
  Causa sshd/IAP ainda aberta; sem ajuste de timeout, infraestrutura ou publicação.

## 2026-10-20 — S43-P: preparação e ensaio operacional abortado

- Teto prospectivo S42 de até 3600 segundos, mantendo aprovação por hash e
  reserva de desligamento; testes de limites e aprovação incompatível.
- Auditoria administrativa somente leitura e dossiê privado para ensaio/piloto
  dos três snapshots originais, com 60 minutos acumulados e US$ 5.
- Dossiê inicial aprovado; preflight bloqueou VM iniciada externamente.
  Stop posteriormente autorizado e TERMINATED confirmado; suspensão do host
  interrompeu a confirmação inicial. Retomada aprovada com novos hashes e
  inibidor local: start/stop confirmados, SSH/IAP retornou 255 antes de guest.
  TERMINATED e reabertura confirmados; nenhuma geração realizada, LIVE PENDING.

## 2026-10-19 — S43-M: agentes contextuais offline

- Injeção de nós na topologia S42 e três agentes com mensagens LangChain,
  parser v2 de classificação e evidências literais para extração/resumo.
- Construção de contexto com direitos, orçamento e hashes; comparação com
  controle sem contexto usando snapshots preparados exatos.
- Envelope privado, reparsing sem análise, falhas/abstenções separadas;
  prioridade experimental bloqueada pela pré-condição S34 preservada.
- Transporte SIMULATED, sem LLM real, cloud ou ciência; no fechamento de
  implementação ainda não havia publicação Git.

## 2026-10-19 — S42-M: fundação multiagente funcional

- StateGraph real com nós de preparação, recuperação, classificação, extração,
  sumarização, prioridade e validação técnica; reutilização dos componentes.
- FAISS local com quatro fragmentos autorais e vetores lexicais; evidências de
  recuperação separadas, sem consumidor contextual na baseline.
- Envelope privado, consulta, replay, erros e controle negativo sintético;
  dependências fixadas e testes próprios, ADR-045.
- Sem LIVE, cloud, corpus real, frontend ou ciência. Publicação posterior:
  `7ee328574faaaad6811d6476fea2d7497b9603f4`, Quality 39349243927 success.

## 2026-10-19 — S42-P: controle operacional mínimo GCP

- SessionControl concreto, identidade numérica da VM, gates S41, subprocessos
  limitados, túnel próprio, sonda somente leitura e watchdog destacado local.
- Shutdown com consulta administrativa; respostas incertas e limpeza local
  falha são registradas sem inventar TERMINATED. Nenhum novo provisionamento.
- Testes offline e consulta real somente leitura; ensaio operacional ainda
  pendente. IMPLEMENTED / VERIFIED OFFLINE; LIVE NOT AUTHORIZED.
- Contratos, dados, protocolos científicos, dependências e infraestrutura
  histórica preservados. Sem commit/push/CI ou start/stop/inferência nesta tarefa.

## 2026-10-19 — S41-P: supervisão prospectiva offline

- Extensão independente com plano/hash, direitos prospectivos explícitos,
  autorização de sessão e controle fail-closed; LIVE desabilitado por padrão.
- Reutilização de baseline/S12, adapter/parser v2 e três snapshots exatos;
  limites de chamadas/tempo/tokens/custo, worker cancelável, encerramento e
  reabertura dos recibos sem análise. Sem alterar registry S39 ou históricos.
- Testes sintéticos de bloqueio, revogação, falhas, cancelamento, shutdown e
  preservação; arquitetura/limitações em ADR-044 e contrato S41.
- IMPLEMENTED / VERIFIED OFFLINE; LIVE NOT AUTHORIZED. Controle GCP concreto,
  direitos e aprovação reais continuam pendentes. Nenhuma ciência/gate promovido.
  Sem commit, push ou CI remoto neste fechamento local.

## 2026-10-17 — S40-P: planejamento do piloto LLM controlado

- Plano documental de prontidão, entradas/direitos, configuração candidata,
  manifesto privado, orçamento pendente, limites, interrupção e shutdown.
- Bloqueios explícitos: registry S39 sem LIVE, direitos atuais sem permissão live,
  supervisão integrada e aprovações pendentes; nenhuma alteração de código ou ADR.
- Navegação/rastreabilidade sincronizadas; históricos e gates científicos preservados.
  Plano verificado localmente; LIVE NOT AUTHORIZED, sem commit/push/CI nesta entrega.

## 2026-10-17 — preparação científica independente do TCC II

- Preparação documental para discussão com o orientador, sem alterar o guia ou
  promover protocolos: decisões vigentes, lacunas, negação/incerteza, abstenção,
  evidência e dependências de avaliação organizadas em documento próprio.
- Vinte casos sintéticos autorais C01–C20 e nove perguntas SCI-Q01–SCI-Q09, todos
  explicitamente candidatos ou pendentes; nenhum gold label, anotação ou experimento.
- Auditoria Markdown e de navegação, com preservação semântica e dos gates; índice
  canônico atualizado. Nenhum código, dependência, workflow ou dado privado alterado.
- Publicação anterior S39-P confirmada no commit
  `d1c7e9bc2515228b16ad0c27b31dc977fd56d446`,
  [Quality 38975758478](https://github.com/FernandoGT3/ARIES/actions/runs/38975758478)
  success, jobs Python/frontend aprovados; seu fechamento local abaixo permanece
  histórico.

## 2026-10-16 — S39-P: comparação prospectiva baseline–LLM

- Extensão independente por ADR-043: admissão autoral sintética, RightsRecord,
  snapshots preparados exatos, plano com hash esperado, métodos em allowlist,
  resultados/falhas independentes e consulta sem análise.
- Baseline original executada; adapter GCP v2 exercitado com transporte simulado;
  reabertura compatível dos três resultados live anteriores com proveniência.
  Live bloqueado; nenhuma ampliação de allowlist, corpus ou gate científico.
- Testes de direitos, integridade, falhas, tempos, software, replay e privacidade;
  históricos e frontend preservados. [Contrato](docs/experimental-classifier-comparison-v1.md)
  e [checks](docs/development.md#comparação-experimental-prospectiva--s39-p).
- IMPLEMENTED / VERIFIED LOCALLY; sem commit/push/CI remoto nesta tarefa.
  Estado corrente S41-UI atualizado com publicação/CI da tarefa anterior,
  preservando seu registro local histórico.
- Publicação posterior: commit `d1c7e9bc2515228b16ad0c27b31dc977fd56d446`,
  [Quality 38975758478](https://github.com/FernandoGT3/ARIES/actions/runs/38975758478)
  completed/success em evento push para main; jobs quality/frontend aprovados.

## 2026-10-16 — S41-UI: experiência analítica e refinamento

- Distribuições CSS com valores textuais/ausências explícitas, fontes e scores,
  tabela de estados das etapas e contagens de eventos/falhas.
- Navegação para etapas com foco, resumo/eventos → evidência; inspetor com retorno
  ao trecho, filtros ativos, intervalos de página e posição original na triagem.
- Correções de contraste, reflow e títulos de página; testes frontend, regressão
  Python, demonstração consultiva e preservação histórica.
- ADR-042, API S38, dependências e gates científicos preservados. Nenhuma nova
  análise, métrica científica, infraestrutura ou comparação LLM.
- [Verificação e limites](docs/development.md#experiência-analítica-e-refinamento--s41-ui).
  Sem commit, push, tag ou novo CI remoto nesta sessão.

## 2026-10-16 — S40-UI: investigação consultiva

- Evidências transversais com filtros combinados, lotes explícitos, chamadas
  seriais/canceláveis, trechos literais e contexto recebido quando disponível.
- Triagem na ordem contratual, motivos, identidades e navegação às evidências;
  detalhe com cinco etapas, métodos, versões e referências; Execuções nos limites S38.
- Validação Unicode por codepoints, vínculos documento/versão/span e fila; falha
  cancela consultas concorrentes para impedir restauração de dados bloqueados.
- Novos testes frontend e demonstração local; sem dependências/endpoints novos,
  alteração de contratos científicos ou reprocessamento histórico.
- [Verificação e limites](docs/development.md#investigação-consultiva--s40-ui).
  Sem commit, push, tag, merge ou disparo de CI remoto nesta tarefa.

## 2026-10-15 — S39-UI: fundação frontend e design system

- `frontend/` independente com React/TypeScript/Vite, tokens, shell responsivo,
  navegação, dashboard, documentos, detalhe, spans e configurações informativas.
- Consultas reais aos contratos S38 por proxy loopback restrito; validação Zod,
  cancelamento, erros sanitizados e cache exclusivamente em memória.
- ADR-042, lockfile, testes próprios e build; rotas futuras explicitamente
  indisponíveis, sem inventar métricas, controles ou autenticação.
- Workflow Quality ampliado com job frontend independente em Node 22.17.0,
  instalação pelo lockfile e gates de teste, tipos, lint, formato e build.
- Histórico protegido, sem alteração de pipeline, VM, decisões científicas ou
  resultados. Qualidade e demonstração em
  [development.md](docs/development.md#fundação-do-frontend--s39-ui).
- Entrega local para revisão; nenhum commit/push/CI remoto nesta tarefa.

## 2026-10-15 — S38-P: integração consultiva local

- Nova camada `demo/s38/` para consultas explícitas S35/S37-P, preservando
  identidades, versões, falhas, direitos e evidências de origem.
- Reutilização visual S36 sem editar seus arquivos; filtros, detalhes e fila
  experimental em loopback, sem execução analítica.
- [Contrato](docs/functional-demo-integration-v1.md), testes próprios,
  demonstração sintética desktop/móvel e auditoria de preservação.
- Sem alteração dos pipelines, GCP ou gates científicos; fechamento local.

## 2026-10-15 — S37-P: seleção prospectiva funcional

- Admissão raw/items existente como entrada independente de execução S31.
- Extensão fora de src/aries: plano determinístico, execução serial dos componentes
  históricos, artefatos privados, consultas e revalidação de direitos/contratos.
- Comparação lógica explícita dos timestamps e referências derivadas; falhas por
  documento separadas de abstenção/ausência e corrupção invalidando o lote.
- Demonstração sintética e replay, testes offline e preservação dos históricos;
  [ADR-041/método](docs/functional-prospective-selection-v1.md) e
  [evidência](docs/development.md#seleção-prospectiva-funcional--s37-p).
- Sem aquisição, inferência, alteração de S11–S36, liberação de alerta ou promoção
  científica. Sem commit/push/tag/CI remoto neste incremento.

## 2026-10-14 — S37-GCP.1: revalidação live v2

- Três casos sintéticos originais, três HTTP 200/stop e três ClassificationResult
  aceitos/reabertos; citações literais únicas e offsets determinísticos verificados.
- Plano/software publicados inalterados, sem retries, tuning, dados reais ou
  reinterpretação dos três resultados rejeitados v1.
- VM iniciada externamente e assumida após confirmação do responsável; TERMINATED
  confirmado em 8min27,689s desde o pedido inicial de start, abaixo de 20 minutos.
- Históricos, três bundles S35 e 26 bancos íntegros. [Evidências e limites](docs/development.md#revalidação-live-controlada-v2--s37-gcp1).
- LIVE EXECUTED / CONTRACT VALIDATION PASSED somente no alcance estrutural desses
  casos; S37-P não iniciado e gates científicos preservados. Sem commit/push/tag/CI.

## 2026-10-13 — S37-GCP.1: correção prospectiva do protocolo

- Sessão v1 preservada: três HTTP 200/JSON finais, três rejeições de contrato por
  field ausente; caso 2 também com offsets incorretos. VM desligada após a sessão.
- Pacote experimental v2 separado, prompt com exemplos completos e evidência
  field/quote; offsets derivados somente de ocorrência literal única no campo.
- Mesmo port, modelo/runtime, parâmetros e três snapshots; nenhum reparo implícito,
  mudança de contrato científico, dado real, boot ou geração nesta continuação.
- Plano prospectivo obrigatório com hashes dos dois pacotes e comparação v1;
  [método](docs/experimental-gcp-classifier-v2.md), testes e
  [evidências](docs/development.md#correção-prospectiva-do-protocolo--s37-gcp1).
- Infraestrutura experimental reproduzível incluída com template genérico, scripts
  manuais e cliente sintético protegido contra I/O no import; segredos/pesos excluídos.
- IMPLEMENTED / VERIFIED OFFLINE; LIVE REVALIDATION PENDING.

## 2026-10-09 — S37-GCP: adaptador experimental de inferência

- Classifier isolado em experimental/s37_gcp, transporte HTTP stdlib loopback,
  prompt/parser versionados, contratos e evidências validados, erros separados
  de abstenção; somente três snapshots sintéticos admitidos.
- Plano/CLI opt-in e recibos privados; nenhum retry de geração, reasoning ou segredo
  persistido. Testes offline e [operação](docs/experimental-gcp-classifier-v1.md).
- ADR-040 especializa VM privada experimental sem modificar src/aries, baseline,
  bundles ou S36. VERIFIED OFFLINE / LIVE PENDING, VM não iniciada nesta etapa.
- Sem dados reais, avaliação científica, P5, commit/push/tag/CI remoto.

## 2026-10-09 — S36-P: interface local de demonstração

- Servidor HTTP stdlib e HTML/CSS/JS em `demo/s36/`, fora do fingerprint histórico
  S35: dashboard, filtros, detalhes, evidências literais e fila consultiva.
- Reuso direto de inspect/show, direitos/hashes revalidados; bind em 127.0.0.1,
  Host/origem restritos, no-store, texto seguro e nenhuma operação de escrita.
- [Demonstração real e checks](docs/development.md#interface-local-de-demonstração--s36-p)
  sobre os oito documentos S35, com capturas privadas; [contrato](docs/functional-demo-ui-v1.md).
  Sem novos métodos, dependências, ciência, alertas, commit/push/tag/CI remoto.

## 2026-10-09 — S35-P: integração funcional e consulta consolidada

- `aries.functional_pipeline`: execução offline dos componentes reais, consolidação
  por identidade e consultas de detalhe/evidência/fila com direitos revalidados.
- Read model privado, falhas explícitas, tempos/recibo separados do hash lógico;
  oito documentos reproduzem S31–S34, sem alterar métodos ou artefatos anteriores.
- Testes sintéticos de encadeamento, replay, leitura sem análise, falhas, direitos,
  adulteração, duplicação e preservação. [Método](docs/functional-integration-v1.md),
  [evidência](docs/development.md#integração-funcional-end-to-end--s35-p).
- Nenhuma avaliação científica, aquisição, LLM, alerta, commit/push/tag/CI remoto.

## 2026-10-09 — S34-P: priorização conservadora de sinais

- Prioritizer/PriorityAssessment e política ordinal versionada de revisão, com
  referências S31–S33, motivos/qualificadores e `alert_authorized=false` invariável.
- Workflow/CLI offline e fila privada ordenada por prioridade/ID estável; valida
  direitos, inputs e evidências sem reexecutar etapas anteriores.
- Oito documentos: scores 0/1/2 = 7/1/0, um candidato para revisão futura, zero
  falhas; replay idêntico. Testes sintéticos cobrem também eventos afirmativos,
  negação/hipótese, adulterações e falhas. Nenhuma avaliação científica/alerta.
- [Método](docs/functional-prioritization-v1.md) e [evidência](docs/development.md#priorização-conservadora-de-sinais--s34-p).
  A09/FR-007 parcial; demais gates preservados. Sem commit/push/CI neste fechamento.

## 2026-10-09 — S33-P: sumarização estruturada extrativa

- Port Summarizer/SummaryResult, baseline determinística en/eng com até três trechos
  literais/1200 caracteres, evidências e referências verificáveis a S31-P.1/S32-P.
- CLI offline, leitura e validação dos inputs existentes, JSON privado independente,
  estados explícitos e replay; sem nova aquisição, classificação ou extração real.
- Oito documentos sumarizados, 22 evidências, zero erros, sem avaliação científica.
  A08/FR-006 parcial; A07 pendente e gates históricos preservados.
- Testes de segmentação, qualificadores, contratos, direitos, falhas e determinismo;
  [método](docs/functional-summarization-v1.md) e [execução](docs/development.md#sumarização-funcional-extrativa--s33-p).

## 2026-10-08 — S32-P: extração funcional de entidades e eventos

- Port Extractor, menções literais, candidatos por gramática e validação de spans/lineage; regras inglesas limitadas, sem dependências novas.
- CLI offline reabre classificação S31-P.1 e direitos, produz JSON privado independente, preserva erros separados de ausência de extração.
- Oito documentos processados, três menções em dois documentos, zero eventos, seis sem extração suportada; replay idêntico e históricos intactos.
- ADR-039 delimita FR-004/A06 experimental, sem iniciar P5 científico, alterar gates ou executar LLM/avaliação humana.
- Fechamento local; sem commit, push ou CI remoto.

## 2026-10-08 — S31-P.1: ampliação prospectiva funcional

- Quatro lotes limitados: 35 observações, seis admissões adicionais e oito documentos acumulados (7 PubMed/1 ECDC).
- Pipeline/baseline existentes preservados; replay offline, direitos, lineage e evidências verificados, sem mudança de código ou dependências.
- Históricos preservados, 26 bancos íntegros; resultados privados e documentação agregada, sem avaliação científica.
- Backlog para verificação histórica S30 sob software original, sem alterar prontidão ou artefatos congelados.
- Sem commit, push ou CI remoto; estados científicos e governança inalterados.

## 2026-10-08 — S31-P: classificação funcional offline

- Encadeamento dos collectors, direitos, preparação e baseline existentes, sem nova dependência.
- CLI opt-in de aquisição e repetição offline, SQLite privado e JSON por execução.
- Exclusão por identidade/URL/hash contra bancos históricos, direitos antes de persistir texto.
- Demonstração com dois documentos reais permitidos (PubMed/ECDC); amostra inferior aos 8–12 desejáveis devido às exclusões documentadas.
- Baseline, contratos e S20–S30 preservados; nenhuma inferência LLM ou avaliação científica, commit/push/CI remoto.

## 2026-10-08 — S30: provisionamento e tentativa local protegida

- ADR-038 separa a tentativa empírica S30 do gate conservador histórico S29.
- Aquisição fixa/retomável, perfis artificiais, cgroup + bubblewrap, tokenização e gates de prontidão.
- Verificadores privados, Resource Semantics v2 preservada e receita parametrizável de VM.
- Pesos integrais verificados; tentativa protegida resultou em OOM. Tokenização real dos 60 passou quanto ao encaixe; prontidão operacional bloqueada, binding não criado.
- Resultados em development; nenhum passe A/B, label real, ciência ou P5.
- Sem commit/push/CI remoto neste incremento.

## 2026-10-07 — S29: modelo inicial decidido, ambiente pendente

- Complementação cirúrgica: Resource Semantics v2 (VRAM N/A para CPU), categorias de falhas syntax/schema/contract e seleção/readiness explícitas; evidências anteriores preservadas.

- ADR-037 seleciona gpt-oss-20b por decisão do projeto; OQ-002 RESOLVED, S28 sem vencedor preservado.
- Adapter isolado, Harmony/final JSON sem CoT persistido, perfil prospectivo e gates de capacidade/contexto.
- Identidade GGUF esperada fixada; pesos completos não provisionados/verificados. Capacidade local bloqueada; VM sem referência, geração/contexto/binding pendentes.
- Controles canônicos, replay e auditoria histórica; sem passes/labels reais, humanos, ciência ou P5.
- No fechamento local, sem commit/push/CI. Publicação posterior 98a7ff9, Quality
  37704203287 completed/success, registrada em development.

## 2026-10-06 — S28: driver de benchmark prospectivo

- Driver CPU isolado, binding/âncora S28, serialização canônica e verificador independente.
- Método/candidatos S27 preservados; política de escalada registrada antes das respostas.
- Dois probes e 240 tentativas concluídos; reabertura independente e replay canônico
  passaram. NO_ELIGIBLE_WINNER; nenhuma segunda fase maior executada.
- Violações de contrato/qualidade e VRAM UNKNOWN mantidas; OQ-002 parcialmente
  resolvida / ESCALATION REQUIRED. 2046 arquivos históricos e 24 bancos preservados.
- Nenhum passe A/B, label real, alteração humana/científica ou P5; no fechamento local,
  sem commit/push/CI. Publicação posterior 39884b6, Quality 37618773561 success,
  registrada em development.

## 2026-10-05 — S27: candidatos locais e plano prospectivo

- ADR-035: mismatch de needs_review explicitado; critérios mínimos antes do ranking,
  com NO_ELIGIBLE_WINNER. Contratos/fixtures S26 preservados.
- Dois GGUF oficiais provisionados, runtime CPU fixado, adapter de preflight isolado,
  proveniência e plano concreto privado com âncora/replay/verificador independente.
- Benchmark real, vencedor, passes A/B e labels continuam ausentes; nenhuma mudança
  na trilha humana, no guia ou no evaluator. P4 parcial/P5 não iniciado.
- Checks e limitações em docs/development.md. No fechamento local, sem commit/push/CI;
  publicação posterior e7a6171 e Quality 37466845935 success foram registradas.

## 2026-10-04 — S25: harness de rotulagem provisória por modelo

- ADR-033 e provisional_labeling/: contratos machine-only, projeção exata S24,
  prompt versionado, import opt-in, recibos separados e verificador independente.
- Entradas privadas A/B e replay; nenhum executor configurado, passes NOT EXECUTED
  e labels reais NOT CREATED. Nenhuma HumanAnnotation/avaliação científica.
- Reviewer B confirmado pelo coordenador; formalização institucional postergada
  durante protótipo machine-only, sem aprovação/dispensa. Checkpoint S24 PENDING.
- S20–S24 preservados; testes sintéticos e checks locais em development.
  S25 sem commit/push/CI; guia NOT FROZEN, P4 parcial/P5 futuro.


## 2026-10-04 — S24: ordens independentes e governança humana

- ADR-032: nova geração v2 dos mesmos itens S21/S22, plano privado com ordens
  SHA-256 distintas por slot e verificador independente sem builder.
- Registro autorizado REJECTED da liberação da configuração S22, preservando
  PENDING S23; novo checkpoint S24 PENDING e governança humana explícita.
- Replay privado, testes sintéticos, integridade e preservação histórica;
  nenhuma entrega/resposta/import, anotação, agreement/avaliação ou freeze.
- S23 publicado em e63f3e1/c719d0d; CI implementation registrado em development.
  S24 permanece local, unstaged, sem commit/push/CI.

## 2026-10-03 — S23: checkpoint pré-anotação e integração de respostas

- ADR-031: gate PENDING/APPROVED/REJECTED ligado aos artefatos históricos;
  prontidão de engenharia não autoriza rodada humana.
- Ponte explícita S22→HumanAnnotation, import futuro opt-in, validação de
  reviewers/IDs/evidências/histórico, criação privada e reabertura determinística.
- Testes sintéticos de sucesso/falha, privacidade e isolamento; execução real
  limitada a reabrir origens e produzir dossiê PENDING. Sem resposta humana.
- S22 publicado em 877ba80/adb9c25; evidência local de CI implementation em development.
  S23 sem commit/push/CI; guia NOT FROZEN, ciência não executada, P4 parcial/P5 futuro.

## 2026-10-03 — S22: pacotes internos e gate pré-anotação

- ADR-030 e annotation_packages: ponte explícita S21→A/B, projeção interna permitida,
  mapping privado, recibo/software e readiness separados; legado preservado.
- Verificador reabre evidências e o verificador S21 original sob snapshot histórico;
  pacotes A/B dos mesmos 60, sem aquisição/seleção ou uso humano.
- Testes sintéticos de direitos/lineage, vazamento, corrupção, igualdade A/B,
  replay, permissões e preservação das APIs legadas; evidências em development.
- Prontidão técnica não autoriza anotação. Guia NOT FROZEN, ciência não executada;
  P4 parcial/P5 não iniciado, S19 UNRESOLVED; sem commit/push/CI no fechamento
  local S22. Publicação posterior registrada em development.

## 2026-10-03 — S21: seleção determinística real da calibração

- ADR-029 e calibration_selection: ranking S15 compartilhado, look-ahead exato
  S20, resultado v2 próprio, CLI opt-in privada e verificador independente.
- Seleção real de 60 documentos/60 componentes, 36/24 por fonte e margens globais
  21/18/15/6, sem quotas por célula. Mesmo pool 702/103; sem aquisição.
- 632 testes + 82 subtestes, incluindo oráculos exaustivos e rejeição de amostra
  factível mas inferior pelo ranking. Checks/replays em development.
- Pacotes/anotação/agreement/avaliação/freeze/gold/splits/P5 não executados.
  Guia NOT FROZEN, S19 UNRESOLVED. Fechamento local então sem commit/push/CI;
  publicação posterior 5c6f5fc/a8b80f1 e CI implementation registrados em development.
- Baseline S20 publicado em b10ea438; registro f92595b confirma Quality
  37125843017 VERIFIED. Corrige resumos ainda referentes ao fechamento local.

## 2026-10-02 — S20: margens e prova exata de viabilidade

- ADR-028: decisão humana prospectiva, N=60 com margens simultâneas 36/24 e
  21/18/15/6; antigas oito células apenas diagnóstico, sem congelar matriz testemunha.
- Novo desenho v2 e prova exata stdlib com componentes transitivos, hashes e contagens;
  CLI offline, sem IDs de amostra, seleção/export, aquisição ou dependência nova.
- Replay S19 idêntico; mesmo pool 702/103. CALIBRATION_CAPACITY_FEASIBLE, READY=YES
  somente capacidade, selected_count=0; S19 ECDC_CAPACITY_UNRESOLVED preservado.
- 600 testes + 82 subtestes passaram, incluindo 27 casos S20; Ruff/mypy/compileall,
  links, diff e replays S17–S20 verificados. Documentação sincronizada. Sem anotação/agreement/avaliação, freeze/gold/split/P5 ou commit/push/CI.

## 2026-10-02 — S19: capacidade histórica ECDC

- Listagens oficiais com validação de controles/cursor/ordem, filtro local News/Press,
  metadados sem texto, deduplicação antes da materialização e replay offline.
- Três vereditos de capacidade e overlay auditável de origens, preservando sampler,
  quotas/seed, direitos S18 e snapshots históricos. ADR-027 e método prospectivo.
- Execução real: 36 novos elegíveis; 702 materializados, 103 elegíveis, déficit ECDC=11.
  ECDC_CAPACITY_UNRESOLVED por filtros/paginação inconsistentes; nenhuma seleção.
- 573 testes + 82 subtestes passaram; sem dependência, modelo ou avaliação científica.
  No fechamento local, sem commit/push e CI não verificado; registro posterior
  em development.md confirma implementation e2c7d4e / Quality 37046275678 VERIFIED.

## 2026-10-01 — S18: expansão governada e sampler auditado

- Política por fonte + override completo por artefato, quatro permissões independentes;
  unknown mantém reference_only, sem exigir redistribuição para anotação interna.
- Prefixo PubMed 3→10 nos frames deficitários, plano/recibos/linhagem reproduzíveis;
  415 novas materializações, 666 no total e 67 elegíveis. Descoberta inalterada.
- Adapter auditado, diagnóstico sem seleção, manifest v3 e reposição compatíveis com
  v1/v2; algoritmo/seed/quotas/grupos preservados. Déficit ECDC=19, READY=NO.
- ECDC HTTP 429 respeitado; ADR-026/documentação sincronizados e status Wilson corrigido
  para DECIDED / PRE-SPECIFIED, preservando proposta histórica S16.
- Testes offline sintéticos; sem anotação, agreement, avaliação, freeze/gold/split ou P5.
- Implementation `e671037cdb71e11c52f0482cb12f030597d6e808` publicada; CI remoto
  `Quality` VERIFIED no [run 36946219479](https://github.com/FernandoGT3/ARIES/actions/runs/36946219479).

## 2026-10-01 — S17: reauditoria temporal e direitos

- Evidência dp/pdat por PMID, datas originais preservadas e explicação dos 138
  descartes S16; ADR-025 corrige o gate sem migrar Raw/Prepared/SQLite.
- Licenças PMC/JATS e resumos editoriais ECDC por artefato; unknown permanece
  reference_only, uso interno separado de redistribuição.
- Search/Newsroom oficiais auditados; filtros não aplicados limitam o histórico.
  251 materializados, 27 elegíveis; quatro populações e déficits reproduzíveis.
- CLI opt-in, recibos privados, replay, testes sintéticos; quotas/sampler/baseline/
  evaluator v2 preservados. Calibração, pacotes e ciência não executados.
- relevance-ci-v1/Wilson bilateral 95% decidido documentalmente, sem IC real.
- 509 testes + 82 subtestes, Ruff/mypy/compileall e 453 links locais verificados;
  dados reais privados. Implementação `5a3d00a` publicada; CI posteriormente VERIFIED
  em [Quality 36931168715](https://github.com/FernandoGT3/ARIES/actions/runs/36931168715),
  registrado em commit documental separado.

## 2026-09-30 — S16: aquisição histórica governada

- Estratégia PubMed por mês/estrato e feed ECDC oficial versionados antes da coleta;
  CLI opt-in, pool/recibos/fingerprints e auditoria objetiva, sem labels ou predições.
- ADR-024: projeção de referência antes de persistir quando direitos são desconhecidos;
  permissões por item e reposição determinística pré-anotação no mesmo estrato/fonte.
- Execução real: 250 referências, 0 elegíveis; calibração/pacotes NOT CREATED. Cobertura
  limitada e lacuna ECDC explícitas. Nenhum corpus real incluído no Git.
- Datas numéricas PubMed compatíveis no sampler; quotas S15, NFC, bancos, baseline e
  evaluator v2 preservados. IC95% documentado como proposta/checkpoint estatístico.
- 481 testes + 82 subtestes passaram; implementação cc3ba02 publicada em origin/main,
  Quality 36798223373 success VERIFIED no SHA exato. Evidência adicionada em commit
  posterior exclusivamente documental; detalhes em docs/development.md.

## 2026-09-30 — S15: decisões humanas e preparação da calibração

- ADR-023 encerra OQ-007/008/011/012/014 para estudo e OQ-021 como política por item;
  guia/protocolo atualizados antes de primeiro uso humano, mantendo v1 NOT FROZEN.
- Sampler determinístico/config, manifesto v2 retrocompatível, direitos por artefato,
  closure/agreement e consenso A/B; unresolved impede freeze, export continua cego.
- Metas/gate prospectivos; nenhum desempenho científico, label humano ou corpus real
  fabricado. Seis registros locais fora da janela; Calibration Corpus NOT CREATED.
- Testes de engenharia e regressões; evaluator v2, baseline, NFC, bancos e dependências
  preservados. P4 parcial, P5 não iniciado. Validação/CI em docs/development.md.
- S14 publicado em 51f7eac, Quality 36730801403 success verificado nesta sessão.
- S15 implementation commit 8863df4 publicado em origin/main, Quality 36761156401
  completed/success: human-checkpoint / annotation-infrastructure CI remote VERIFIED.
  Evidência registrada em commit posterior exclusivamente documental.

## 2026-09-30 — P4-01B: infraestrutura de corpus/anotação (S14)

- P4-01A final f338689 / Quality 36714377867 conferido como completed/success, sem novo push.
- Protocolo de anotação provisório, ADR-022: manifesto candidato versionado, decisões independentes, export cego condicionado a governança e import/validação offline.
- Adjudicação vinculada aos originais; bundle congelado com histórico/fingerprint e escrita sem sobrescrita. Sem aprovação científica automática.
- split_version aditivo no report/CLI, preservando relevance-evaluation-v2 e Unicode NFC.
- Fixtures/testes exclusivamente sintéticos; corpus criado ENGINEERING ONLY, anotação humana PENDING, agreement NOT CALCULATED, avaliação NOT PERFORMED.
- P4-01 PARTIALLY IMPLEMENTED; guia/protocolo NOT FROZEN; OQs científicas permanecem OPEN. Sem modelo/dependência/banco/P5/coleta nova.
- Alterações locais: commit/push NOT PERFORMED; CI de S14 PENDING. Checks e contagens em docs/development.md.

## 2026-09-30 — Fechamento metodológico de P4-01 (S13)

- Linhagem P3 auditada: 3fd4f31 implementou preparação; 61d6349 é seu filho apenas documental e último CI P3 verificado. Evidências históricas preservadas.
- S12 já publicado em f471fe1, Quality/run 36653411718 success; saneamento 46e1f66 publicado em origin/main, Quality/run 36714051539 success. Evidência registrada em commit documental posterior, sem reescrita de histórico.
- Imutabilidade semântica de guide após primeira anotação humana válida, com exemplos e histórico editorial; relevance-guide-v1 continua PROVISIONAL / EXPERIMENTAL, NOT FROZEN.
- Evaluator relevance-evaluation-v2: FN inclui abstenções com decomposição; F1 exige precision/recall definidos; macro B; contadores de erros e diagnóstico incompleto sem métricas parciais.
- 387 testes + 82 subtestes passaram, incluindo 22 novos casos; sem mudanças de classifier, fixtures, contratos documentais, NFC, bancos ou dependências.
- P4-01 PARTIALLY IMPLEMENTED; corpus NOT AVAILABLE; Scientific Evaluation NOT PERFORMED. P4-01B/P5-01 não iniciados.

## 2026-09-29 — P4-01: classificação parcialmente implementado (S12)

- NFC de P3 confirmado e explicitado no ADR-020; testes adicionais sem alterar política, snapshots ou fingerprints.
- CI remoto P3 VERIFIED também no estado final 61d6349, Quality/run 36648107986; sem push.
- Cenário C confirmado: corpus científico NOT AVAILABLE, avaliação científica NOT PERFORMED.
- Tarefa/guia PROVISIONAL relevance-task-v1/relevance-guide-v1, anotação humana futura, idiomas e prevenção de leakage explícitos (ADR-021).
- ClassificationResult/Classifier/LabeledExample, corpus loader/validator, baseline lexical PT/EN e harness independente, com abstenção/erros distintos.
- CLI classify/evaluate offline; referências/evidências/versionamento e ExecutionRecord; ARIE/1 e ARIP/1 intactos, sem persistência analítica nova.
- 365 testes + 82 subtestes, baseline P1/P2/P3 preservado; fixtures exclusivamente sintéticas, sem novo modelo/dependência/coleta.
- P4 parcial até corpus humano/guia validado/metas/experimento; P5 não iniciado. CI P4 PENDING, mudanças locais.

## 2026-09-29 — P3-01: preparação concluído no escopo técnico (S11)

- CI remoto final P2-02 VERIFIED: e75126a, Quality/run 36610733386, todos os checks passaram; evidência em development.md, sem novo push.
- PreparedDocument e Preprocessor comum a PubMed/RSS: Unicode/whitespace, subset HTML conservador, idioma declarado, operações/warnings e fingerprints; raw imutável.
- ADR-020: snapshots preparados em SQLite local separado, port próprio, chave por documento/versão/transformação/configuração; replay e histórico sem merge por hash.
- PreparationService e CLI prepare com seleção explícita de até 100 snapshots, ExecutionRecord, erros sanitizados e falha parcial; CLIs de ingestão preservadas.
- 59 novos testes, total 293 + 82 subtestes offline, baseline P1/P2 preservado; nenhuma dependência nova, coleta live ou tecnologia-alvo instalada.
- Documentação/roadmap/rastreabilidade sincronizados. P4-01: classificação é o próximo milestone; detecção/tradução, semântica/eventos e decisões científicas continuam futuras.
- CI remoto P3-01 VERIFIED: commit 3fd4f31, workflow Quality/run 36618576793, todos os checks passaram; evidência em development.md.

## 2026-09-29 — P2-02 Multi-source ingestion validation concluído (S10)

- ID canônico P2-02 normalizado; P3-01: preparação e demais IDs preservados.
- OQ-013 CLOSED para acesso técnico PubMed; OQ-021 OPEN para licença/retenção/redistribuição.
- CI remoto Quality VERIFIED para c9a0334, com run/data/SHA em development.md; P2-02 local ainda PENDING remoto; sem push.
- RSSCollector genérico 2.0 UTF-8, source-id/URL explícitos, GUID/URL, metadata/proveniência e summary distinto de full text; sem scraping.
- CLI RSS, HTTP limitado e retry/Retry-After, XML sem DTD/entidades; primitivas HTTP comuns preservam comportamento PubMed.
- ADR-019: request tipado por collector e metadata pública da execução; mesmo RawDocument/aplicação/repository/schema SQLite 1.
- 234 testes e 82 subtestes offline: fontes com mesmo ID/hash distintas, replay, versões/histórico e integridade; bloqueio de rede preservado.
- Smoke ECDC PASSED: 3 criados; replay 3 duplicados, 0 versões novas; 3 snapshots/6 observações. Condições oficiais e limites documentados.
- Próximo P3-01: preparação; sem NLP/LLM/RAG, scheduler, PostgreSQL ou object storage.

## 2026-09-28 — P2-01 concluído com smoke live PASSED (S9)

- Baseline Ruff/mypy/pytest, preservando 44 testes unittest, versões exatas de ferramentas e CI em push/pull_request sem PubMed/secrets.
- Contratos v2 retrocompatíveis para metadata imutável e execução por fonte, inclusive zero documentos; schema SQLite 1 preservado.
- Cliente PubMed ESearch/EFetch, query configurável, lotes, timeout, rate limit, retries e tratamento explícito de falhas.
- Parser bibliográfico preserva PMID, abstracts/labels, Unicode, datas parciais, metadata e proveniência, sem representar resumo como full text.
- Aplicação separa collector de repository; replay e snapshots mantêm identidade, histórico de coletas e evidências anteriores.
- CLI antiga preservada, ingestão manual explícita e configuração NCBI via ambiente; fixtures inteiramente sintéticas e bloqueio de rede nos testes.
- 127 testes offline passaram; condições oficiais verificadas, ADR-017/018, requisitos e documentos sincronizados.
- Smoke live PASSED: 3 registros, replay 0 novos/3 duplicados; contato somente no ambiente. Próximo P2-02 — Multi-source ingestion validation (ID retificado em S10). Nenhuma etapa analítica implementada.

## 2026-09-28 — P1-01 Foundation concluída (S8)

- Dois horizontes explícitos: implementação local e arquitetura-alvo; status tecnológicos canônicos.
- Python 3.12 CONFIRMED, SQLite LOCAL/DEV e PostgreSQL TARGET; LangChain/LangGraph TARGET-CANDIDATE, FAISS TARGET-PROTOTYPE, CrewAI ALTERNATIVE e LangSmith OPTIONAL / OPEN.
- DocumentRepository e adapter sqlite3: snapshots, dupla externa única, replay idempotente e histórico de coletas, com erros/rollback explícitos.
- Identidade documental separada do SHA-256 existente; versões antigas preservadas e conflito de alteração sob mesmo token rejeitado.
- CLI mantém validação e acrescenta --database explícito; contadores opcionais e estado failed_retryable em ExecutionRecord.
- PubMed definido somente como primeira fatia futura multi-fonte; collector boundary conceitual, sem interface vazia.
- 44 testes offline passaram; requisitos, ADRs, questões encerradas, roadmap e rastreabilidade sincronizados.
- P2-01 permanece Planned; nenhum HTTP, LLM, embedding, RAG ou framework-alvo instalado.

## 2026-09-28 — Fundação local de P1-01

- Python 3.12, venv e unittest confirmados pelo usuário e registrados em ADR-014.
- Contratos v1 imutáveis de documento bruto e tentativa finalizada, com validação explícita.
- CLI de validação JSON local, hash SHA-256 do texto e registro operacional sem corpo/URL.
- Fixture sintética e 15 testes offline de contratos, proveniência, datas e falhas.
- Documentação, requisitos e rastreabilidade sincronizados; P1-01 parcialmente implementado.
- Fonte/recorte, persistência, ingestão e agentes analíticos continuam pendentes.

## 2026-09-28 — Preparação do versionamento

- Inicialização do repositório Git com os arquivos documentais existentes.
- Complementação do `.gitignore` para caches, cobertura e empacotamento de um futuro projeto Python.

## 2026-09-28 — Base documental inicial

- Consolidação do TCC I, histórico recuperável e instruções atuais.
- Registro da arquitetura conceitual, onze agentes, fontes e stack candidata.
- Requisitos, rastreabilidade, ADRs, roadmap, avaliação e questões abertas.
- Regras operacionais para agentes de programação e preservação da integridade científica.
- Auditoria de cobertura, conflitos e limitações de acesso ao contexto.
- Nenhuma funcionalidade, integração, inferência, coleta ou infraestrutura implementada.

O histórico anterior do desenvolvimento não foi fornecido. Esta data identifica a consolidação, não a conclusão do TCC nem aprovação institucional.

## S26 — executor local e seleção prospectiva (2026-10-05)

- Novo machine_executor/ stdlib: port, descriptor/capabilities, configuração, preflight,
  G1–G12, proveniência, plano/seleção/verificador independente e CLI privada.
- Benchmark com 20 casos sintéticos independentes dos 60 e regra lexicográfica
  prospectiva; nenhum provider/modelo/runtime concreto, instalação ou inferência real.
- ADR-034 e OQ-002 PARTIALLY RESOLVED; estados humanos/científicos e históricos preservados.
- [Método](docs/machine-executor-and-model-selection-v1.md) e
  [validação local](docs/development.md#executor-local-e-seleção-prospectiva--s26).

## P0-B1-T — local, não publicado

- Recuperação multiconsulta versionada, cobertura WordPiece, proveniência por segmento
  e fusão RRF normalizada; integração opt-in ao grafo existente e reabertura privada.
- Preservados prompts, parsers, modelo, índices e contratos históricos; novos
  fingerprints correntes por ponto de extensão explícito. Sem documentos reais/LIVE.
- [Contrato e limites](docs/multi-query-retrieval-v1.md).
P0-B1-D (local, 30/10/2026): INDEX R1 autorizado e verificado; extração editorial
v2 com faixas/hash/offsets explícitos e testes autorais. Diagnóstico N1R preserva
gate S37 e envelope S49; nenhuma execução de agentes ou alteração histórica.
