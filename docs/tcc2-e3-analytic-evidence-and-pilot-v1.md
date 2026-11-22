# TCC II — E3: evidências analíticas no Briefing e preparação do piloto com documentos reais

**Status (22/11/2026):** E3-A **implementado, verificado e commitado localmente** em `ab8b772`
(sem push). E3-B **estrutura do piloto implementada e verificada offline** em
[`extensions/e3_pilot/`](../extensions/e3_pilot/) (seção 3), commit local próprio (sem push):
nenhuma coleta real, chamada de rede, GCP, LLM ou processamento de documento real foi
executado. A população `PILOT_DOCUMENT` no catálogo e no Briefing **só está projetada**
(seção 3.6). Correção de compatibilidade da CI na D4-S em `fdf66f4` (seção 4). Base:
[E1](tcc2-e1-acervo-catalog-v1.md) e [E2](tcc2-e2-briefing-v1.md), publicados em `0823349`.

## 1. E3-A — evidências analíticas no Briefing

### 1.1 O que foi implementado

| Parte | Onde | O que faz |
| --- | --- | --- |
| Análise ARIES do documento | `frontend/src/features/BriefingAnalysis.tsx` | Abre, de um reporte ou da tabela E23, a análise de um documento: A06 (menções com categoria, termo e trecho literal; eventos candidatos com negação, incerteza e trecho, ou "nenhum evento candidato registrado"), A08 por condição (C0, C1-v2 e as seis variantes C1-v3) e A09 consultiva (encaminhamento, motivo, etapa, critérios, suporte, score S34 quando existe, revisão indicada e não realizada) |
| Temas por período | `demo/briefing/presentation.py` (`period_themes`) e painel "AMR × Saúde Única por período" | Três colunas que não se misturam: dimensões de Saúde Única registradas pelo ChatGPT; destaque editorial do reporte (tipos de achado); pertinência AMR atribuída pelo A05 (C0 e C1-v2) aos documentos ARIES exibíveis |
| Contrato | `frontend/src/services/briefing-contracts.ts` | Campo `themes` nos períodos |
| Legibilidade | `frontend/src/styles/theme.css` | Trechos literais destacados; quebra de termos longos do texto importado (corrige rolagem horizontal no celular) |

**Reuso, sem contrato novo de dados:** a análise consulta as rotas S51 e A09 já existentes
(`/api/s51/document`, `/api/a09/document`) com os mesmos vínculos e guardas do portal; nenhum
conteúdo do E23 é copiado para o registro do Briefing. Os rótulos e descrições vêm dos módulos
de apresentação S51 e A09 existentes.

**Estados explícitos.** A08 é agrupado, sem rótulo científico novo, em aceito, vazio, rejeitado,
incompleto (falha operacional ou bloqueio), abstenção e não executado; só trechos de resposta
aceita aparecem como resumo. Validade estrutural não é correção científica, e ausência de menção
ou evento não comprova ausência no texto. A A09 traz sempre o aviso de que não é risco
epidemiológico calibrado e de que a revisão indicada não foi realizada.

### 1.2 Direitos

- A análise só consulta conteúdo quando o documento está exibível no Briefing; documento não
  exibível mostra um aviso e **não dispara nenhuma consulta** S51 ou A09 (teste).
- As rotas S51 e A09 revalidam o direito a cada consulta, independentemente do Briefing.
- A pertinência A05 por período conta só documentos exibíveis agora; documento oculto sai da
  contagem, e as dimensões do ChatGPT (material externo) permanecem (teste).
- Nenhum vínculo restrito novo: a análise parte de um documento já listado no Briefing.

### 1.3 Verificação

| Verificação | Resultado |
| --- | --- |
| Python | `tests/test_briefing.py` com o teste de temas e direitos; 86 aprovados nas suítes afetadas |
| Frontend | 381 testes (21 do Briefing: análise a partir do reporte e da tabela, documento não exibível sem consultas, temas por período), lint, Prettier, `tsc`, build e checagem de layout |
| Navegador, dados reais | Painel de temas por período; análise de "Cross-sector AMR assessment in Albania" com A06 C0 (menção com trecho), C1-v2 vazio, C1-v3 vazio nas quatro variantes, A08 C0 e C1-v2 aceitos com trechos, C1-v3 rejeitado em quatro variantes e sem frase nas duas A08-iso, A09 C0 S34 1 com critérios e A09 C1-v2 incompleto; caminho reporte de 09/10 → achado → análise no celular (375 px, sem rolagem horizontal após a correção); console sem erros |

### 1.4 Limitações

- A análise mostra o que está selado; não há anotação humana nem métrica supervisionada.
- C1-v3 é exibida por variante, sem vencedora (encerramento `NONE_ELIGIBLE_AND_SATISFACTORY`).
- O E23 continua conjunto de desenvolvimento e demonstração, não validação independente.

## 2. E3-B — preparação do piloto com documentos reais (proposta)

### 2.1 Ponto de partida

Fontes citadas nos reportes semanais sem documento ARIES exibível (regra única do E1): **33**.
Por decisão do responsável (22/11/2026), **todas são consideradas elegíveis quanto a direitos**
de coleta, armazenamento, processamento e exibição. A elegibilidade técnica continua sendo
filtrada.

| Domínio | Fontes | Tipo provável | Identificador |
| --- | --- | --- | --- |
| who.int | 8 | comunicado oficial (DON, notícias) | URL |
| nature.com | 7 | artigo científico | DOI (7), PMID (2) |
| ecdc.europa.eu | 5 | comunicado oficial | URL |
| paho.org, iris.paho.org | 3 | comunicado oficial | URL |
| frontiersin.org | 2 | artigo científico | DOI |
| demais (bmj, cdc, springer, microbiologyresearch, pubmed, icars, gov.uk, apnews) | 8 | artigo, comunicado, notícia | DOI (2), PMID (1), URL |

Verificação declarada: 5 verificadas, 27 pendentes, 1 com acesso falho.

### 2.2 Reuso técnico

| Componente | Situação | Uso no piloto |
| --- | --- | --- |
| A02 — coletor PubMed (`aries.collection.pubmed`) | consulta por termo (`CollectionRequest.query`), aceita `PMID[uid]` e `DOI[doi]`; devolve RawDocument com resumo | **caminho principal**: artigos com PMID ou DOI indexado |
| A01/A03 — coletor RSS | só itens presentes num feed; itens de out./nov. podem já ter saído dos feeds | secundário: comunicados ECDC/WHO, se ainda no feed |
| Páginas HTML (WHO DON, PAHO, gov.uk) | não há coletor HTML; o caminho existente é o trecho editorial revisado (`prospective_batch`, `reviewed-editorial-ranges-v2`), que exige revisão humana de faixas | fora do piloto v1 |
| A04 — preparação, ingestão ARIE/1 | reutilizável | sem mudança |
| Grafo S42-M (A05 regra, A06 regra, A08 extrativo, S34) | o mesmo da D4 e da C0 | sem mudança; sem LLM |
| D4 / D4-S | D4 só coleta RSS; D4-S só aceita replay da fixture autoral e recusa `LIVE_COLLECT` | **não usados**; a restrição da D4-S permanece |
| Catálogo E1 e Briefing E2 | ligam fontes a documentos por identidade exata | estendidos para uma terceira população "piloto" |

### 2.3 Seleção preliminar (4 documentos + 2 reservas)

Critérios: identidade verificável (DOI ou PMID), relevância para AMR ou Saúde Única, diversidade
de dimensão e de editora, disponibilidade pelo coletor existente (resumo PubMed), ausência de
duplicação com o E23 e com o inventário S51-A.

| # | Identificador | Editora | Dimensão | Por que |
| --- | --- | --- | --- | --- |
| 1 | DOI `10.1038/s41467-026-78346-7`, PMID 42901977 | Nature Communications | alimentar (Salmonella MDR) | verificada; PMID registrado |
| 2 | DOI `10.1038/s41467-026-78836-8`, PMID 42957714 | Nature Communications | ambiental (esgoto hospitalar) | PMID registrado; AMR direto |
| 3 | DOI `10.1186/s12866-026-05603-6` | BMC Microbiology (Springer) | humana (TB-MDR) | verificada; resistência humana |
| 4 | PMID 43058118 (DOI `10.1038/s41467-026-78855-5` da proposta) | Nature Communications | animal (viroma e resistoma de rebanhos) | verificada; Saúde Única; PMID informado pelo responsável em 22/11 |
| R1 | PMID 42844352 | (a confirmar) | a confirmar | só PMID; relevância a conferir no preflight |
| R2 | DOI `10.3389/fvets.2026.1935777` | Frontiers in Veterinary Science | animal | diversidade de editora |

Os DOIs sem PMID dependem de indexação no PubMed; se não estiverem indexados na coleta, a
reserva entra no lugar, com o motivo registrado. Atualização de 22/11/2026: o item 4 passa a ser
identificado pelo PMID 43058118; o perfil declara também o DOI da proposta, e a coleta confere
os dois (divergência vira `IDENTITY_MISMATCH` e aciona a reserva). A disponibilidade do item 3
(TB-MDR, só DOI) no PubMed fica para a coleta supervisionada. O inventário histórico não foi
alterado. Comunicados oficiais (WHO, ECDC, PAHO) ficam para uma fase 2, por exigirem
RSS ainda vigente ou trecho editorial revisado.

### 2.4 Modificações mínimas propostas (item 1 implementado offline na seção 3; itens 2 e 3 desenhados na seção 3.6)

1. **Pacote novo** `extensions/e3_pilot/`, separado de D4/D4-S (identidades preservadas):
   perfil com lista fechada de identificadores e limites; coleta PubMed pelo coletor existente
   (`PubMedHttpClient`, identificação NCBI no ambiente) **uma única vez**, guardando cada resposta
   bruta com SHA-256 para reabertura por replay; ingestão num ARIE/1 dedicado; análise pelo
   grafo S42-M por documento (mesmos passos do nó `analyze` da D4); registro selado de escrita
   única e reabertura.
2. **Catálogo E1:** população `PILOT_DOCUMENT` com vínculo `SAME_DOCUMENT` às fontes ChatGPT pela
   mesma regra de identidade exata.
3. **Briefing:** documentos do piloto como população própria ("processado no piloto E3-B, regra
   determinística"), com análise lida do registro do piloto; direitos revalidados na leitura.
4. Nenhuma mudança em C0/C1/C1-v3/Q-v2/A09-P2, D4 ou D4-S.

### 2.5 Protocolo proposto

| Item | Proposta |
| --- | --- |
| Fontes | lista fechada da seção 2.3 (4 + 2 reservas), só PubMed |
| Versões elegíveis | registro PubMed na data da coleta; versão registrada por hash |
| Limites | no máximo 5 documentos; no máximo 2 consultas E-utilities por documento; execução de poucos minutos; sem retry além do coletor |
| Aquisição | `LIVE` só no PubMed, uma vez, supervisionada; depois só replay |
| Deduplicação | identidade exata (PMID, DOI) contra E23, inventário S51-A e o próprio ARIE/1 |
| Interrupção | falha de rede ou contrato encerra sem análise parcial confirmada; nada é reenviado automaticamente |
| Resultados esperados | por documento: RawDocument, preparação, A05, A06 (menções e eventos), A08 extrativo, S34; registro selado e vínculo com a fonte ChatGPT |
| Avaliação funcional | coleta e reabertura íntegras; vínculo correto com a fonte; análise visível no Briefing com estados explícitos; zero alertas |
| Reabertura e auditoria | replay da resposta bruta com hash; reabertura do registro; teste de adulteração |
| Custo | sem LLM e sem GCP (grafo determinístico); só consultas públicas ao NCBI |

**Natureza:** demonstração funcional sobre documentos reais, **não** validação científica dos
agentes; sem métrica supervisionada nem referência.

### 2.6 Riscos

- DOIs recentes ainda não indexados no PubMed (mitigado pelas reservas).
- Resumo PubMed é escopo menor que o texto integral; resultados do A06/A08 refletem só o resumo.
- Política de uso do NCBI (identificação e limite de taxa) precisa estar configurada.
- Rótulo A05 em artigo de Saúde Única sem AMR explícito pode sair irrelevante (escopo do guia).

## 3. E3-B — estrutura do piloto implementada offline (22/11/2026)

### 3.1 Arquitetura

Pacote [`extensions/e3_pilot/`](../extensions/e3_pilot/), separado de D4, D4-S, C1, C1-v3 e
Briefing. Só coordena; nenhum coletor, parser, agente ou grafo novo.

| Etapa | Componente reutilizado | O que o piloto acrescenta |
| --- | --- | --- |
| Perfil | — | `profile.py`: lista fechada, até 8 alvos e no máximo 5 documentos, papel primário/reserva, direitos por alvo e finalidade; campos desconhecidos recusados; SHA-256 da forma normalizada |
| Exclusões | catálogo E1 (`briefing_catalog.catalog.Catalog`, chaves `doi:`/`pmid:`/`url:`) | lista selada com as chaves dos 23 documentos E23 e dos 79 candidatos S51-A |
| Coleta | A02 `PubMedCollector` e `parse_search`/`parse_records` (inalterados); em LIVE, `PubMedHttpClient` com `max_attempts=1` | `acquisition.py`: cliente de replay e cliente de gravação na mesma interface `request()`; cada resposta guardada byte a byte com SHA-256, por alvo, operação e parâmetros (sem e-mail, ferramenta ou chave) |
| Identidade | normalização do E1 (`normalize_doi`, `identity_keys`) | PMID e DOI declarados conferidos contra o registro devolvido |
| Ingestão | `aries.ingestion.ingest` e ARIE/1 `SQLiteDocumentRepository` | só o documento já verificado chega à ingestão (`StaticCollector` com a identidade do coletor PubMed) |
| Análise | grafo S42-M (`build`, `initial`), `validate_row` do S37-P, os mesmos passos do nó `analyze` da D4 | referência com a decisão de direitos do perfil |
| Persistência | `s39_p.storage` (escrita única, selo), livro de análises da D4 (`AnalysisLedger`) | `run.json`, `results.json`, `acquisition.json` (LIVE), `receipt.json`; livro gravado depois do recibo |
| Reabertura | os mesmos validadores | recibo, software, configuração, perfil, manifesto, respostas brutas, documento ARIE/1 reproduzido da resposta bruta, linhas, livro e contagens |

Fluxo por alvo, em ordem: direitos do perfil → exclusão pelo identificador declarado →
duplicata no piloto → ESearch e EFetch → identidade PMID/DOI → exclusão pelo identificador
obtido → duplicata no piloto → escopo do conteúdo (resumo exigido) → ingestão → análise. Reservas
só entram no lugar de um primário não admitido, e a reserva registra qual primário substitui e
por quê (`substitutes`).

Status da execução: `COMPLETED` (nenhum alvo tentado recusado), `COMPLETED_WITH_REJECTIONS`,
`COMPLETED_WITH_STAGE_FAILURES` ou `NO_DOCUMENT_ADMITTED` (ajuste do
[E3-C1](tcc2-e3c-live-readiness-v1.md#7-ajuste-mínimo-feito-no-e3-c1-local-não-commitado)).

Decisões por alvo: `ADMITTED`, `ALREADY_ANALYZED`, `REJECTED_RIGHTS`, `DUPLICATE_E23`,
`DUPLICATE_S51A_CANDIDATE`, `DUPLICATE_IN_PILOT`, `NOT_FOUND`, `AMBIGUOUS_IDENTIFIER`,
`IDENTITY_MISMATCH`, `ACQUISITION_FAILED`, `REJECTED_CONTENT_SCOPE`, `INGESTION_FAILED` e
`NOT_ACTIVATED` (reserva não usada). Falha de etapa do grafo fica na linha (`failed`, estágio e
classe da exceção) e no livro como `STAGE_FAILED`; não é ocultada nem vira rótulo.

**Interrupção.** Falha transitória de rede (erro de rede, tempo esgotado, HTTP transitório),
resposta adulterada, teto de requisições ou interrupção do operador encerram a execução com
`interrupted.json`, sem `results.json`, recibo ou entrada no livro; a reabertura recusa
(`E3_RUN_INCOMPLETE`). Em LIVE, as respostas já recebidas ficam no `acquisition.json`. Nada é
reenviado: a autorização é de uso único. A execução seguinte retoma por replay (documentos já
ingeridos voltam como `unchanged` e são analisados uma vez). Semântica de ao menos uma vez,
como na D4.

**Modos.** `REPLAY` é o padrão e exige um manifesto de respostas; requisição sem resposta
gravada é `REPLAY_RESPONSE_MISSING`, nunca rede. `LIVE` exige `--live` e autorização
`e3-pilot-live-authorization-v1` com o SHA-256 do perfil, janela com início e fim, teto de
requisições (no máximo 2 por alvo), responsável e referência. A identificação NCBI é validada
junto com a autorização, antes de criar qualquer diretório; sem as duas, nada é criado, nada
é consumido e nenhuma conexão é aberta. O consumo é atômico e é o último passo antes da
primeira requisição: grava no estado privado `live-authorizations/<sha>.consumed.json` (execução,
perfil, saída, teto e horário), que permanece mesmo se a execução for interrompida.
`interrupted.json` repete o SHA-256 da autorização e o número de requisições feitas, e
`acquisition.json` guarda as respostas recebidas e todas as tentativas, inclusive as que
falharam.

```sh
python -m e3_pilot profile-hash --profile PERFIL.json
python -m e3_pilot exclusions --catalog data/CATALOGO --output data/E3/exclusions.json
python -m e3_pilot run --profile PERFIL.json --exclusions data/E3/exclusions.json \
  --state data/E3/state --output data/E3/run-N --replay data/E3/MANIFESTO.json
python -m e3_pilot reopen --output data/E3/run-N --state data/E3/state
```

### 3.2 Perfil versionado `e3b-pilot-v1`

[`extensions/e3_pilot/profiles/e3b-pilot-v1.json`](../extensions/e3_pilot/profiles/e3b-pilot-v1.json),
SHA-256 da forma normalizada `22a33cb1f71e6391f448d467ce90c894805f8917651f35b4ee08d63456b528bf`,
no máximo 12 requisições E-utilities.

| Alvo | Papel | Identificador declarado | Dimensão | Observação |
| --- | --- | --- | --- | --- |
| T1 | primário | PMID 42901977, DOI `10.1038/s41467-026-78346-7` | alimentar | Salmonella MDR |
| T2 | primário | PMID 42957714, DOI `10.1038/s41467-026-78836-8` | ambiental | esgoto hospitalar |
| T3 | primário | DOI `10.1186/s12866-026-05603-6` | humana | TB-MDR; indexação a confirmar |
| T4 | primário | PMID 43058118, DOI `10.1038/s41467-026-78855-5` | animal | correspondência PMID–DOI conferida na coleta |
| R1 | reserva | PMID 42844352 | a confirmar | relevância a conferir |
| R2 | reserva | DOI `10.3389/fvets.2026.1935777` | animal | diversidade de editora |

Exclusões construídas offline em 22/11 a partir do catálogo privado (importação `e54155ea…`;
a construção exige exatamente 23 documentos E23 e 79 candidatos S51-A) em
`data/e3-pilot-20261122/exclusions.json` (SHA-256 `a271349f…`, reconferido igual a uma
construção nova): **nenhum** dos seis
identificadores declarados coincide com o E23 ou com o inventário. A conferência pelo
identificador obtido só acontece na coleta.

### 3.3 Direitos e limites de acesso ao PubMed

- **Decisão do responsável (22/11/2026):** fontes consideradas elegíveis para coleta,
  armazenamento, processamento e exibição. O perfil a registra como
  `E3B_RIGHTS_OWNER_DECISION_2026-11-22_PUBMED_RECORD_ONLY`.
- **Vinculada ao material coletável:** a EFetch do PubMed devolve título, resumo e metadados
  bibliográficos; o perfil autoriza exatamente esses campos para `STORE`, `PROCESS` e
  `DISPLAY_INTERNAL`. Se um alvo não cobrir o registro inteiro, ou não autorizar guardar e
  processar, é recusado **antes** de qualquer requisição (`REJECTED_RIGHTS`).
- **Sem texto integral nem redistribuição:** `full_text` e `redistribute` só aceitam `false`.
  DOI, PMID, PMC ou link público não criam direito sobre o artigo completo. Resumos podem ter
  direito autoral dos editores; o uso é interno.
- **NCBI:** identificação obrigatória (`NCBI_EMAIL`, ferramenta `aries-prototype`; chave
  opcional `NCBI_API_KEY`), 1 requisição/s, uma tentativa por requisição, no máximo 12. O e-mail
  vai só no transporte: não é gravado no manifesto, nos recibos nem no repositório.
- **Escopo menor que o artigo:** A06/A08 operam só sobre o resumo. Artigo recente sem resumo
  é recusado (`REJECTED_CONTENT_SCOPE`); DOI com mais de um registro dá
  `AMBIGUOUS_IDENTIFIER`.
- **Busca sem resultado:** resposta com `Count` 0 sem `ErrorList` dá `NOT_FOUND`. Quando o PubMed
  inclui `ErrorList/PhraseNotFound`, como ocorreu no T3 do E3-C2, o parser A02 registra
  `SOURCE_ERROR` e o alvo fica `ACQUISITION_FAILED`
  ([diagnóstico](tcc2-e3d-pilot-briefing-integration-v1.md#13-diagnóstico-do-t3-phrasenotfound)).

### 3.4 Verificação offline

`tests/test_e3_pilot.py`, 40 casos, só com respostas autorais e rede bloqueada (socket,
`urlopen` e transporte E-utilities substituídos por falha imediata):

| Caso | Verificação |
| --- | --- |
| Documento admitido | ingestão ARIE/1, grafo S42-M completo, livro, direitos registrados, zero alertas, sem LLM/GCP |
| DOI/PMID divergente | `DOI_MISMATCH`, `DOI_ABSENT`, `PMID_MISMATCH`; documento não guardado; reserva com motivo |
| Duplicata | E23 e S51-A pelo identificador declarado (sem requisição) e pelo obtido; duplicata no piloto; perfil com identificador repetido recusado |
| Resposta ausente ou incompleta | sem resposta gravada, EFetch sem o registro, XML truncado, busca vazia, ambiguidade, sem resumo |
| Direitos | finalidade ou campo não autorizado sem requisição; texto integral e redistribuição recusados |
| Falha de preparação e de agente | A04 e A06 com exceção: linha `failed`, aresta de falha, `STAGE_FAILED` |
| Interrupção | sem resultados, recibo nem livro; reabertura recusada; retomada na execução seguinte |
| Reexecução | `ALREADY_ANALYZED`, mesma identidade ARIE/1, nenhuma nova análise; saída nunca reaproveitada |
| Reabertura e adulteração | reabertura igual à execução; `results.json`, resposta bruta, manifesto e documento ARIE/1 alterados são recusados |
| LIVE | sem autorização ou sem `NCBI_EMAIL`: nada criado, nada consumido e nenhuma conexão; autorização de outro perfil, fora da janela, acima do teto ou de outro modo recusada; caminho autorizado só com transporte falso (TEST_ONLY): gravação, reabertura, uso único e replay; falha de rede sem retry, com consumo e tentativas auditáveis; teto de requisições |
| Perfil versionado e CLI | lista fechada, só registro PubMed; replay, reabertura e recusa de LIVE sem autorização pela CLI |
| Exclusões | construídas do catálogo E1; recusadas sem os 23 E23 e os 79 S51-A completos |

Suítes vizinhas (D4, D4-S, Briefing, catálogo, S42-M) continuam aprovadas; nenhum arquivo
existente foi alterado pelo E3-B.

### 3.5 Execução real proposta (não executada)

Pré-requisitos e comando, para uma sessão supervisionada futura com autorização própria:

```sh
export NCBI_EMAIL=...            # definido pelo responsável, fora do repositório
python -m e3_pilot profile-hash --profile extensions/e3_pilot/profiles/e3b-pilot-v1.json
# autorização escrita pelo responsável em data/e3-pilot-20261122/live-authorization.json:
# {"schema": "e3-pilot-live-authorization-v1", "mode": "LIVE",
#  "profile_sha256": "22a33cb1…", "max_requests": 12,
#  "not_before": "...+00:00", "not_after": "...+00:00",
#  "decided_by": "...", "reference": "..."}
python -m e3_pilot run --profile extensions/e3_pilot/profiles/e3b-pilot-v1.json \
  --exclusions data/e3-pilot-20261122/exclusions.json \
  --state data/e3-pilot-20261122/state --output data/e3-pilot-20261122/live-1 \
  --live --authorization data/e3-pilot-20261122/live-authorization.json
python -m e3_pilot reopen --output data/e3-pilot-20261122/live-1 --state data/e3-pilot-20261122/state
python -m e3_pilot run --profile extensions/e3_pilot/profiles/e3b-pilot-v1.json \
  --exclusions data/e3-pilot-20261122/exclusions.json \
  --state data/e3-pilot-20261122/replay-state --output data/e3-pilot-20261122/replay-1 \
  --replay data/e3-pilot-20261122/live-1/acquisition.json
```

**GO** somente se todos valerem:

1. E3-B commitado por autorização própria, e o Quality desse commit sem falha nova atribuível
   ao E3-B (a falha D4-S da seção 4 é anterior e independente).
2. Perfil com o SHA-256 acima, sem edição; autorização vinculada a ele, janela curta (até 1 h)
   e teto de no máximo 12 requisições.
3. `NCBI_EMAIL` configurado pelo responsável; nenhuma outra coleta, D4-S inativa.
4. Exclusões reconstruídas do catálogo vigente, com zero coincidências declaradas.
5. Diretórios de estado e saída novos, em `data/`; suíte offline aprovada no mesmo commit.
6. Operador presente durante toda a execução.

**NO-GO ou parada imediata:** qualquer erro `E3_LIVE_*`; erro de rede, tempo esgotado ou HTTP
429/5xx (a execução para sozinha; não repetir: a autorização está consumida e uma nova exige
decisão nova); teto de requisições atingido; `alert_authorized` diferente de `false`; perfil
ou exclusões alterados depois da autorização. Divergência de identidade, ausência de resumo
ou DOI não indexado não são parada: ficam registrados, e a reserva entra com o motivo.

**Aceite funcional depois da coleta:** reabertura da execução LIVE íntegra; replay a partir do
`acquisition.json` com as mesmas decisões; pelo menos um documento admitido; revisão do
responsável antes de qualquer integração ao Briefing. Não é avaliação científica.

### 3.6 População `PILOT_DOCUMENT`: menor extensão necessária (só projetada)

**Atualização de 22/11/2026:** implementada localmente no
[E3-D](tcc2-e3d-pilot-briefing-integration-v1.md), com registro selado separado do catálogo E1 e
política de exibição própria. O texto abaixo é o desenho original.

**Não implementada.** Nada abaixo existe no catálogo, no Briefing ou no portal; só depois de
uma execução real autorizada e reaberta faria sentido implementá-la. O piloto já entrega o
necessário: a reabertura (`e3_pilot.pilot.reopen`) devolve, por alvo, a decisão, a identidade
obtida (`observed`) e o documento ARIE/1 (identificador, versão e `content_sha256`), e as
linhas S42-M ficam no `results.json` selado.

| Necessidade | Menor extensão |
| --- | --- |
| Registrar documentos efetivamente processados | No catálogo E1, entidade `PILOT_DOCUMENT` só para alvos `ADMITTED` ou `ALREADY_ANALYZED` de uma execução cuja reabertura passou. Origem `E3B_PILOT_RUN`, classe `PRIMARY_DOCUMENT_PILOT_E3B`, estado científico `PILOT_DETERMINISTIC_NOT_VALIDATED`. Payload: execução, alvo, SHA-256 do perfil e do recibo, documento e versão ARIE/1, `content_sha256`, direitos. Importação de acréscimo por um comando novo do `briefing_catalog`, que falha fechado se a reabertura falhar. Alvos recusados não entram |
| Vincular às fontes ChatGPT por identidade exata | `SAME_DOCUMENT` pela regra do E1 (DOI > PMID), com as chaves da identidade **obtida e conferida** na coleta, nunca só as declaradas, nem a URL PubMed, nem título. Alvo múltiplo ou divergência vira conflito registrado |
| Exibir resultados determinísticos | Parte nova do registro do Briefing (versão de selo nova, sem tocar `aries-briefing-v1` nem `v1`–`v5`) com estados por etapa: A05, A06 (menções, eventos, trechos), A08 extrativo, S34 e encaminhamento. Leitura pelo `results.json` reaberto e pelos blocos de exibição do E3-A |
| Revalidar direitos de exibição | A cada consulta: reabertura da execução íntegra, documento ainda no ARIE/1 com o mesmo `content_sha256` e `DISPLAY_INTERNAL` no perfil. Se algo falhar, o documento sai redigido como o E23 (identidade técnica e estados, sem título, data nem trechos) |
| Diferenciar do E23 e dos resultados LLM | Rótulo fixo **"Processado no piloto E3-B — pipeline determinístico, sem validação científica independente"**. Uma condição única "E3-B determinístico", nunca agrupada com C0, C1-v2 ou C1-v3 nem contada nas métricas do E23. A cobertura do E1 mantém o significado ("processada pelo ARIES" = E23) e o piloto ganha contagem própria |
| Não expor vínculos indiretamente | `shown` passa a ser a união dos documentos E23 e piloto exibíveis agora. `public_source`, `restat`, a filtragem dos achados e os temas por período aplicam a mesma regra: fonte ligada a documento oculto fica indistinguível de fonte sem documento ARIES, e as contagens públicas são recalculadas só com vínculos exibíveis. Teste de regressão nas três rotas, como no E2-F1 |

## 4. Estado da CI em 22/11/2026

O Quality `45032160704` (`0823349`) terminou em **falha legítima**, sem travamento, timeout ou
problema de atualização de status. O frontend passou; o pytest do Python terminou em 49 min,
abaixo do limite de 60, com 3 falhas, 3.378 aprovados e 9 ignorados. As três falhas são
`tests/test_d4_scheduling.py::test_application_calendar_matches_systemd_analyze[06:30|08:00|11:15]`,
as mesmas do Quality `44531549114` (`5987268`). O `main` está vermelho desde a publicação da
D4-S.

**Causa reproduzida localmente.** `systemd_calendar` lê só as linhas `(in UTC): …`. O
`systemd-analyze calendar` só imprime essas linhas quando o fuso local da máquina não é UTC. O
runner do GitHub usa UTC, então a lista sai vazia: com `TZ=UTC`, as iterações vêm como
`Next elapse: Wed 2026-12-30 11:00:00 UTC`, sem a linha `(in UTC)`. Não é defeito do
calendário da aplicação: o teste compara contra o systemd e falha ao ler a saída.

**Correção aplicada por autorização em `fdf66f4`** (só `extensions/d4_scheduling/units.py` e
`tests/test_d4_scheduling.py`). `parse_calendar_output` lê os dois formatos:
- com `(in UTC)`: vale essa linha, sem duplicar o disparo local;
- direto em UTC: vale a própria linha `Next elapse`/`Iteration #n`.

A ordem e a quantidade são preservadas. Saída vazia, incompleta, fora de ordem ou sem UTC é
recusada (`D4S_SYSTEMD_OUTPUT_*`) em vez de virar calendário vazio. Os testes cobrem os dois
formatos com saída simulada, os casos de falha e a integração real com o `systemd-analyze` sob
`TZ=UTC` e `TZ=America/Sao_Paulo` para 06:30, 08:00 e 11:15. `OnCalendar`, fuso, unidades,
perfil, direitos, agendamento e a recusa de `LIVE_COLLECT` não mudaram. A confirmação na CI
depende do próximo push.
