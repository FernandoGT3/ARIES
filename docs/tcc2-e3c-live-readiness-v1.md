# TCC II — E3-C: prontidão da primeira execução real do piloto PubMed

**Status (22/11/2026):**

- **E3-C1 (preparação e preflight offline): concluído.** O relatório está neste documento.
- **E3-C2 (aquisição LIVE): não autorizado e não executado.** Nenhuma chamada ao PubMed, nenhuma
  autorização criada ou consumida, nenhum agendamento ativado.
- **E3-C3 (relatório da primeira coleta):** só o formato está definido (seção 10).
- A população `PILOT_DOCUMENT` fica fora deste incremento.

Base: piloto [E3-B](tcc2-e3-analytic-evidence-and-pilot-v1.md#3-e3-b--estrutura-do-piloto-implementada-offline-22112026)
publicado em `5d99cbb5fe8c6472dd0cea92646e2a9d0944cca3`. Natureza: demonstração funcional com
documentos reais, **não** validação científica independente.

## 1. Conferência inicial

| Item | Estado |
| --- | --- |
| HEAD local e remoto | `5d99cbb5fe8c6472dd0cea92646e2a9d0944cca3` nos dois |
| Docs `45041452942` | sucesso |
| Quality `45041453021` | **sucesso** (frontend e Python; pytest: 3.432 aprovados, 9 ignorados, 29 min); as 3 falhas D4-S anteriores foram eliminadas por `fdf66f4` |
| E3-A, D4-S, E3-B | árvore do HEAD sem alteração nos arquivos publicados, exceto o ajuste da seção 7 (local, não commitado) |
| Alterações locais não relacionadas | só a edição histórica de `docs/s51-c1v3-execution-scope-proposal-v1.md` e `.claude/`, preservadas |
| Execuções LIVE anteriores do E3-B | nenhuma: não existe autorização, registro de consumo nem `acquisition.json` LIVE do E3 em `data/` |
| E23 e resultados selados | impressão do E23 `67009260…` conferida; catálogo e Briefing `v4`/`v5` reabrem com os mesmos hashes de entrada (C0, C1-v2, C1-v3, A09) |

## 2. Perfil fechado `e3b-pilot-v1`

- **Arquivo:** `extensions/e3_pilot/profiles/e3b-pilot-v1.json`, SHA-256 do arquivo `8f1d26a4…`.
- **SHA-256 normalizado:** `22a33cb1f71e6391f448d467ce90c894805f8917651f35b4ee08d63456b528bf`,
  igual ao esperado.
- **Limites:** `max_documents` 5, 12 requisições E-utilities (2 por alvo), reservas `ON_PRIMARY_FAILURE`.

| Alvo | Papel | PMID declarado | DOI declarado | Dimensão |
| --- | --- | --- | --- | --- |
| T1 | primário | 42901977 | `10.1038/s41467-026-78346-7` | alimentar |
| T2 | primário | 42957714 | `10.1038/s41467-026-78836-8` | ambiental |
| T3 | primário | — | `10.1186/s12866-026-05603-6` | humana |
| T4 | primário | 43058118 | `10.1038/s41467-026-78855-5` | animal |
| R1 | reserva | 42844352 | — | a confirmar |
| R2 | reserva | — | `10.3389/fvets.2026.1935777` | animal |

Todos conferem com a lista fechada e já estão na forma normalizada. Os seis declaram os mesmos
direitos: título, resumo e metadados para `STORE`, `PROCESS` e `DISPLAY_INTERNAL`, sem texto
integral nem redistribuição, de modo que nenhum é recusado por direitos antes da coleta.

**Não verificado agora, por definição:** existência e indexação no PubMed, correspondência
DOI–PMID (T1, T2 e T4 declaram os dois; o piloto confere ambos contra os metadados adquiridos)
e presença de resumo. Isso só se sabe na aquisição real.

## 3. Exclusões e deduplicação

- **Arquivo:** `data/e3-pilot-20261122/exclusions.json`, SHA-256 do arquivo `0424b1ea…`.
- **Selo:** `a271349f0255958f7274c076b676ef2940efa11b1786462a04ec07f546d21aed`, conferido.
- **Origem:** importação do catálogo `e54155eabf796da5e71780a908802829`. A reabertura do catálogo
  passa: 528 entidades, 481 vínculos, 1 importação.
- **Conteúdo:** 23 documentos E23 e 79 candidatos S51-A, com 149 chaves (102 URL, 28 PMID,
  19 DOI), todas já normalizadas. É igual a uma construção nova a partir do catálogo.
- **Coincidências** com os seis identificadores declarados: nenhuma. A conferência pelo
  identificador obtido acontece na coleta.
- **Registros de origem:** não modificados.

**Política de isolamento.** Excluir os 79 candidatos S51-A isola o piloto do inventário do
Protocolo A. **Não** é evidência de que esses candidatos tenham sido coletados ou processados:
candidatos não admitidos nunca foram analisados pelos agentes. Só os 23 do E23 foram processados
(C0, C1-v2, C1-v3).

## 4. Ambiente (sem conexões externas)

| Item | Estado |
| --- | --- |
| Python e dependências | Python 3.12.3; langgraph 1.2.16, langchain-core 1.6.12, langsmith 0.14.11 (tracing desativado no grafo), faiss-cpu 1.15.1, onnxruntime 1.31.0 |
| Módulos | coletor e parser A02 (`pubmed-xml-v1`), ingestão, ARIE/1 (`application_id` `0x41524945`, schema 1), A04, grafo S42-M (preparação → recuperação → A05 → A06 → A08 → S34), `s39_p.storage`, livro da D4, E1 e `e3_pilot`: 13 importações sem erro |
| Configuração analítica | `analysis_configuration_sha256` `854fae37…` |
| CLI | `python -m e3_pilot {profile-hash,exclusions,run,reopen}` |
| Diretórios privados | `data/` com 29 GB livres; o piloto cria diretórios 0700 e recusa caminhos fora de `data/` |
| Reabertura e replay | exercitados na seção 5 |
| Limites | 1 tentativa por requisição, 1 requisição/s, tempo limite de 20 s por requisição, resposta de até 8 MiB, até 12 requisições: a aquisição dura no máximo cerca de 4 min |
| Identificação NCBI | **pendente:** `NCBI_EMAIL` não está definido neste ambiente e `NCBI_API_KEY` também não, e nenhuma credencial fictícia foi criada. A LIVE recusa sem e-mail antes de criar ou consumir qualquer coisa (teste) |

## 5. Ensaio REPLAY de ponta a ponta

Perfil e respostas **autorais sintéticas** (`profile_id` `e3-c1-replay-rehearsal`, PMIDs
`9900000xx`, DOIs `10.99999/…`, títulos marcados `[AUTHORED FIXTURE]`). Não representam os
quatro artigos reais. A CLI foi executada com rede bloqueada no próprio processo (socket,
`urlopen` e transporte E-utilities). Diretório novo `data/e3-c1-replay-20261122-v2/`; o ensaio
anterior `data/e3-c1-replay-20261122/`, feito antes do ajuste da seção 7, fica preservado sem uso.

| Passo | Resultado |
| --- | --- |
| 1. Aquisição pela interface do coletor | 11 respostas servidas pelo replay ao `PubMedCollector` (ESearch e EFetch) |
| 2. Identidade | F1 confirmado por PMID+DOI; F2 por DOI (normalização de maiúsculas); F3 `IDENTITY_MISMATCH/DOI_MISMATCH` |
| 3. Deduplicação e admissão | exclusões reais aplicadas sem coincidência; F4 `NOT_FOUND`; X1 substitui F3 e X2 substitui F4, com motivo registrado |
| 4. Preparação A04 | 4 documentos preparados, com `output_sha256` |
| 5. S42-M | as seis etapas em ordem nos 4, sem falha de etapa |
| 6. A05, A06, A08, S34 | A05: 1 `relevant`, 3 `irrelevant`; A06: 17 menções, 0 eventos; A08: 2–3 frases literais por documento; S34: prioridade 1 (`RESISTANCE_MENTION_ONLY`) nos 4 |
| 7. Persistência e recibos | `run.json`, `results.json`, `receipt.json`; livro com 4 entradas `ANALYZED` |
| 8. Reabertura | saída igual à da execução |
| 9. Replay | mesmo estado: 4 `ALREADY_ANALYZED`, 0 novas análises. Estado novo: conteúdo idêntico (decisões, identidade, hashes A04, A05, A06, A08, S34) |
| 10. Alertas | `alert_authorized=false` em todas as linhas, 0 notificações, sem LLM e sem GCP |

Status da execução: `COMPLETED_WITH_REJECTIONS` (11 requisições, 4 admitidos, 2 recusados).

**Observação para o E3-C3.** No ensaio, o A05 determinístico marcou como `irrelevant`
(`NO_RULE_MATCH`) textos com resistência explícita (KPC, TB-MDR, mcr-1), porque a regra exige
expressão AMR literal. O A06 não gerou eventos. É o comportamento conhecido da C0, não defeito
do piloto: nos artigos reais, pertinência e eventos devem ser lidos como saída da regra.

## 6. Semântica de interrupção e resultados

| Comportamento | Evidência |
| --- | --- |
| Falha transitória de rede interrompe, sem retry | `test_live_network_failure_interrupts_without_retry_or_confirmation` |
| HTTP 429, 500, 502, 503 e 504 interrompem após uma tentativa, sem análise confirmada e com reabertura recusada | teste TEST_ONLY avulso (fora do repositório), 5 casos aprovados |
| Teto de requisições interrompe | `test_live_request_ceiling_is_enforced` |
| Autorização consumida não é reutilizada | `test_authorized_live_records_raw_responses_once_test_only` |
| Tentativas, respostas e consumo ficam auditáveis após interrupção | consumo em `live-authorizations/<sha>.consumed.json`; `interrupted.json` (autorização e requisições); `acquisition.json` com todas as tentativas |
| Falha de aquisição sem resultado analítico | `test_missing_and_incomplete_responses_are_typed_per_document`; HTTP 400 vira `ACQUISITION_FAILED` do alvo e a execução `NO_DOCUMENT_ADMITTED` (teste avulso) |
| DOI/PMID divergente, sem resumo ou não encontrado gera decisão explícita | `IDENTITY_MISMATCH`, `REJECTED_CONTENT_SCOPE`, `NOT_FOUND` (testes e ensaio) |
| Reserva só substitui primário recusado, com motivo | `test_identity_mismatch_is_rejected_and_the_reserve_records_why`, `test_reserves_stay_unused_without_primary_failure` |
| Resultado parcial não aparece como execução integral | ajuste da seção 7 |

## 7. Ajuste mínimo feito no E3-C1 (local, não commitado)

**Problema.** Uma execução com alvos recusados, inclusive quando a reserva os substitui,
terminava com status `COMPLETED`, o que se lê como execução integral bem-sucedida.

**Correção** em `extensions/e3_pilot/pilot.py` (`status`):

- `COMPLETED` só quando nenhum alvo tentado foi recusado;
- `COMPLETED_WITH_REJECTIONS` quando houve recusa;
- reserva não usada (`NOT_ACTIVATED`) não conta como recusa;
- `NO_DOCUMENT_ADMITTED` e `COMPLETED_WITH_STAGE_FAILURES` não mudam.

Asserções novas em `tests/test_e3_pilot.py` (40 testes aprovados). Como altera a impressão do
software, a LIVE só pode rodar depois de commit, push e Quality verde desse ajuste (seção 8).

## 8. Procedimento E3-C2 (preparado, não executado)

Só depois de uma autorização expressa do responsável. `D` é um diretório novo, por exemplo
`data/e3-c2-live-AAAAMMDD`.

1. **HEAD:** commit e push do ajuste da seção 7 (autorização própria) e Quality verde nesse
   HEAD. Conferir com `git rev-parse HEAD origin/main` e com o Quality do mesmo SHA.
2. **Ambiente limpo:** `git status` só com a edição C1-v3 e `.claude/`. D4-S inativa: sem
   timer ARIES em `systemctl --user list-timers` e `loginctl show-user "$USER" -p Linger` = `no`.
   Nenhuma outra coleta em andamento.
3. **Suíte offline** no HEAD: `python -m pytest tests/test_e3_pilot.py` aprovado.
4. **Perfil:** `python -m e3_pilot profile-hash --profile extensions/e3_pilot/profiles/e3b-pilot-v1.json`
   deve dar `22a33cb1…` e `max_requests` 12.
5. **Exclusões:** `python -m e3_pilot exclusions --catalog data/aries-catalog-20261119 --output $D/exclusions.json`.
   Devem sair 23 e 79, com o mesmo selo `a271349f…` do arquivo de 22/11.
6. **Identificação:** `export NCBI_EMAIL=...` no mesmo shell, digitado pelo responsável, sem
   registro em arquivo.
7. **Autorização:** o responsável preenche o modelo da seção 9 em `$D/live-authorization.json`
   com janela de no máximo 1 h, começando agora, e teto de 12.
8. **Execução** (operador presente; dura alguns minutos):
   ```sh
   python -m e3_pilot run --profile extensions/e3_pilot/profiles/e3b-pilot-v1.json \
     --exclusions $D/exclusions.json --state $D/state --output $D/live-1 \
     --live --authorization $D/live-authorization.json
   ```
9. **Reabertura:** `python -m e3_pilot reopen --output $D/live-1 --state $D/state`.
10. **Replay em estado novo, sem rede:**
    ```sh
    python -m e3_pilot run --profile extensions/e3_pilot/profiles/e3b-pilot-v1.json \
      --exclusions $D/exclusions.json --state $D/replay-state --output $D/replay-1 \
      --replay $D/live-1/acquisition.json
    ```
11. **Relatório E3-C3** (seção 10) a partir de `live-1` e `replay-1`.

**Parada imediata, sem repetir:** qualquer erro `E3_LIVE_*`, erro de rede, HTTP 408/429/5xx ou
teto atingido. A autorização fica consumida, e uma nova coleta exige decisão nova. Nunca
editar perfil, exclusões ou autorização depois de emitida.

## 9. Modelo de autorização (não executável)

Este modelo **não** é uma autorização: os campos entre `<>` não passam na validação (janela e
teto inválidos), e ele não fica em `data/`. Só o responsável o preenche, depois do GO, em
`$D/live-authorization.json`.

```json
{
  "schema": "e3-pilot-live-authorization-v1",
  "mode": "LIVE",
  "profile_sha256": "22a33cb1f71e6391f448d467ce90c894805f8917651f35b4ee08d63456b528bf",
  "max_requests": "<inteiro de 1 a 12>",
  "not_before": "<AAAA-MM-DDTHH:MM:SS+00:00, início da sessão>",
  "not_after": "<no máximo 1 h depois de not_before>",
  "decided_by": "<responsável>",
  "reference": "<referência da decisão E3-C2; direitos E3B_RIGHTS_OWNER_DECISION_2026-11-22_PUBMED_RECORD_ONLY>"
}
```

## 10. Relatório E3-C3 (formato definido)

Por alvo, lido só da execução reaberta e do ARIE/1, nada recalculado:

| Campo | Origem |
| --- | --- |
| Identificadores declarados e observados | `declared`, `observed` |
| Título, fonte, periódico, data, resumo e escopo | RawDocument no ARIE/1 (campos autorizados) |
| Versão e hash da aquisição | SHA-256 das respostas ESearch/EFetch, `document_version`, `content_sha256` |
| Decisão de admissão e substituição | `decision`, `reason`, `substitutes` |
| Preparação A04 | estado da etapa, `prepared_id`, `output_sha256`, avisos |
| Classificação A05 | decisão, rótulo, `reason_code`, trecho de evidência |
| A06 | menções (categoria, termo) e eventos candidatos com negação e incerteza |
| A08 | frases literais do resumo extrativo, limitações |
| S34 | prioridade consultiva, `reason_code`, revisão indicada, `alert_authorized=false` |
| Falhas, abstenções e limitações | estados por etapa, `errors`, limitações dos resultados |
| Reabertura e replay | resultado da reabertura; igualdade de conteúdo no replay em estado novo |

Um renderizador provisório desse formato foi usado no ensaio (fora do repositório). Incorporá-lo
como subcomando `report` do `e3_pilot` é passo separado, a decidir. O relatório não é validação
científica independente e não alimenta métricas do E23.

## 11. Matriz GO/NO-GO e critérios de aceite

| Requisito | Estado em 22/11 |
| --- | --- |
| Quality verde no HEAD a executar | **NO-GO** até commit, push e Quality do ajuste da seção 7. Os workflows do GitHub Actions foram desativados em 22/11 por esgotamento da cota: até serem reativados, o Quality não roda no novo HEAD, e o substituto (por exemplo, a suíte completa local no mesmo SHA) depende de decisão do responsável |
| Perfil e SHA-256 confirmados | GO |
| Direitos para os campos coletados (título, resumo, metadados; sem texto integral) | GO |
| `NCBI_EMAIL` presente | **NO-GO** (pendente) |
| Autorização de uso único, janela de até 1 h, teto de 12 | pendente da decisão do responsável; modelo pronto |
| No máximo 5 documentos, 1 tentativa por requisição, 1 requisição/s | GO (código e testes) |
| Exclusões 23/79 sem coincidência | GO |
| Diretórios exclusivos | GO (saída nunca reaproveitada) |
| D4-S inativa, linger desligado | GO |
| Sem LLM, GCP ou notificação externa | GO |
| Operador presente | a confirmar na sessão |

**Aceite da aquisição real:**

- execução LIVE com recibo;
- reabertura íntegra;
- replay em estado novo com as mesmas decisões e o mesmo conteúdo;
- pelo menos um documento admitido;
- recusas com decisão explícita;
- nenhuma requisição além do teto;
- `alert_authorized=false`;
- relatório E3-C3 revisado pelo responsável antes de qualquer integração ao Briefing.

Divergência de identidade, ausência de resumo ou DOI não indexado não reprovam a aquisição;
reprovam apenas o alvo.

## 12. Pendências e integridade

- **Pendências para a primeira coleta:**
  - commit e push do ajuste da seção 7, com Quality verde (workflows desativados por cota desde
    22/11; reativação com `gh workflow enable` ou critério substituto a decidir);
  - `NCBI_EMAIL` definido pelo responsável;
  - autorização expressa do E3-C2 e preenchimento do modelo;
  - confirmação do operador.
- **Integridade:**
  - E23, C0, C1-v2, C1-v3, Q-v2, A09-P2, catálogo E1, Briefing E2, D4 e D4-S sem alteração;
  - systemd sem unidade ARIES e linger desligado;
  - edição C1-v3 e `.claude/` preservadas;
  - nada commitado nesta etapa.
