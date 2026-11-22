# TCC II — E3-D: documentos reais do piloto E3-B no Briefing

**Status (22/11/2026):** implementado e verificado localmente, sem commit e sem push:

- testes automatizados com fixtures sintéticas;
- demonstração local com os quatro documentos reais já admitidos no E3-C2.

Nenhuma coleta, consulta ao PubMed, LLM, GCP ou reprocessamento aconteceu. A execução E3-C2 não
foi alterada.

**Natureza:** consulta interna de resultados do pipeline determinístico. **Não** é validação
científica independente. A revisão humana dos documentos continua pendente, e nenhum documento
está marcado como validado.

Este documento é público e não traz títulos, resumos nem trechos dos artigos, porque a exibição
autorizada é só interna. O detalhe por documento está no relatório privado E3-C3
(`data/e3-c2-live-20261122/e3c3/`) e no próprio portal.

## 1. Arquitetura

| Camada | Arquivo | Papel |
| --- | --- | --- |
| E3-D1 — população | [`extensions/briefing_catalog/pilot.py`](../extensions/briefing_catalog/pilot.py) | Reabre a execução pelo leitor do piloto (`e3_pilot.pilot.reopen`), registra só os alvos `ADMITTED` analisados e liga cada um às fontes ChatGPT por DOI/PMID com `identity_keys` e `_match` do E1. Grava um registro selado próprio, separado do catálogo E1 |
| E3-D2 — política de exibição | [`extensions/briefing_catalog/pilot_rights.py`](../extensions/briefing_catalog/pilot_rights.py) | Arquivo privado de decisões em ordem de registro (trilha de auditoria); a última decisão de cada documento vale |
| E3-D2 — leitura | [`demo/briefing/pilot.py`](../demo/briefing/pilot.py) | A cada consulta, reabre a população e a execução, confere o ARIE/1 e aplica a política vigente; projeta só documentos exibíveis agora |
| E3-D2 — Briefing | [`demo/briefing/presentation.py`](../demo/briefing/presentation.py) | Vínculos do piloto em campos próprios; contagens do piloto à parte; regra de vínculos ocultos do E2-F1 estendida |
| E3-D2 — rotas | [`demo/s38/server.py`](../demo/s38/server.py), [`frontend/dev/security.ts`](../frontend/dev/security.ts) | `GET /api/briefing/pilot` e `GET /api/briefing/pilot/document?pilot_id=…`, somente leitura |
| E3-D3 — portal | [`frontend/src/features/BriefingPilot.tsx`](../frontend/src/features/BriefingPilot.tsx), [`Briefing.tsx`](../frontend/src/features/Briefing.tsx) | Aba "Piloto E3-B", análise por agente, botão no reporte, filtro e cartão no panorama |
| CLI | `python -m briefing_catalog pilot-build`, `pilot-reopen` e `pilot-rights-init` | Gera a população (com verificação de replay opcional), reabre e cria a política inicial sem sobrescrever |

**Sem mudança:**

- `extensions/e3_pilot/` e `extensions/briefing_catalog/identity.py`;
- a execução, os recibos e os bancos E3-C2;
- o catálogo E1;
- o Briefing `v1`–`v5`;
- E23, C0, C1-v2, C1-v3, Q-v2, A09-P2, D4 e D4-S.

## 2. Fontes de verdade

- **Execução:** `data/e3-c2-live-20261122/live-1` e o estado `state`, reabertos pelo leitor
  original. O replay `replay-1` serve só para verificar equivalência.
- **Acervo:** fontes ChatGPT do catálogo E1 (importação `e54155ea…`), apenas leitura.
- **Gerados no E3-D**, todos privados:
  - população `data/aries-pilot-population-20261122` (SHA-256 `55a70cec…`);
  - política `data/aries-pilot-rights-20261122/display-rights.json`;
  - cópias de simulação em `data/aries-pilot-rights-20261122-simulation/`.

## 3. População `PILOT_DOCUMENT`

Contrato `aries-pilot-population-v1`. Cada documento registra:

- **identificação:** `pilot_id` (`perfil:alvo`), tipo `PILOT_DOCUMENT`, origem `E3B_PILOT_RUN` e
  estado `PILOT_DETERMINISTIC_NOT_VALIDATED`;
- **identidade observada e conferida:** PMID e DOIs da coleta;
- **ARIE/1:** documento, versão e `content_sha256`;
- **análise:** condição `E3B_DETERMINISTIC_S42M`, configuração analítica, `selection_key` e
  `row_sha256`;
- **direitos da execução** e SHA-256 das respostas brutas;
- **fonte vinculada e base do vínculo.**

A execução entra pelos hashes de `run.json`, `results.json`, `receipt.json` e
`acquisition.json`, mais perfil, autorização, software e status.

Os resumos científicos não são copiados: o conteúdo é recuperado na leitura pelas referências,
com conferência de hash.

**Reabertura** (`pilot-reopen` e a cada consulta do portal):

1. recibo e selo da população;
2. reabertura da execução pelo leitor original;
3. hashes dos arquivos da execução;
4. `row_sha256`, documento, versão e `content_sha256` de cada entrada.

Qualquer divergência fecha o piloto (`PILOT_POPULATION_INTEGRITY`, `PILOT_RUN_CHANGED`,
`PILOT_DOCUMENT_MISMATCH`).

**Diagnóstico operacional separado:**

- **T3** `ACQUISITION_FAILED` (`SOURCE_ERROR`), com a observação
  `ESEARCH_ZERO_RESULTS_WITH_PHRASE_NOT_FOUND`;
- **R2** `NOT_ACTIVATED`.

Os dois ficam sem identificador bibliográfico e nunca são contados como documentos.

## 4. Vínculo com o acervo ChatGPT

Só DOI e PMID observados e conferidos, pela regra do E1 (`identity_keys` e `_match`, sem
alteração). URL, título e tema nunca ligam. Os conflitos são registrados e não criam vínculo:

- DOI e PMID levando a fontes diferentes: `MULTIPLE_TARGETS`;
- DOI da fonte divergente do DOI observado: `DOI_DISAGREES`;
- uma fonte reivindicada por dois documentos: `SOURCE_CLAIMED_TWICE`.

**Resultado real:** 4 documentos, 4 vínculos exatos, 0 conflitos.

| Alvo | Base do vínculo |
| --- | --- |
| T1 (PMID 42901977) | DOI e PMID exatos |
| T2 (PMID 42957714) | DOI e PMID exatos |
| T4 (PMID 43058118) | DOI exato (a fonte não registra PMID) |
| R1 (PMID 42844352) | PMID exato (a fonte não registra DOI) |

## 5. Direitos e revalidação

Contrato `aries-pilot-display-rights-v1`.

**Quando um documento é exibível.** Só quando a última decisão dele cumpre tudo isto:

- está `ACTIVE`;
- está dentro da janela (`valid_from`, `valid_until` opcional);
- aponta para o mesmo documento, versão e `content_sha256`;
- tem finalidade `DISPLAY_INTERNAL`;
- tem escopo dentro de título, resumo e metadados, também autorizados na execução;
- repete o fundamento registrado na execução.

**Estados de recusa:**

| Estado | Causa |
| --- | --- |
| `NO_DECISION` | nenhuma decisão para o documento |
| `REVOKED` | última decisão revoga |
| `EXPIRED` | prazo encerrado |
| `NOT_YET_VALID` | janela ainda não iniciada |
| `IDENTITY_MISMATCH` | documento, versão ou hash diferentes |
| `SCOPE_INVALID` | finalidade ou escopo fora do autorizado |
| `BASIS_MISMATCH` | fundamento diferente do registrado na execução |
| `DOCUMENT_UNAVAILABLE` | documento ausente ou adulterado no ARIE/1 |
| `NO_RIGHTS_POLICY` | arquivo ausente, inválido, de outra população ou com a trilha reordenada |

**Falha fechada.** Sem arquivo, com arquivo inválido, de outra população ou com a trilha de
auditoria reordenada, nada é exibível: o perfil histórico sozinho nunca basta. Se a população ou
a execução não reabrirem, o piloto inteiro fecha e o resto do Briefing segue funcionando.

**Política real.** Criada por `pilot-rights-init` a partir da decisão já registrada na execução
(`E3B_RIGHTS_OWNER_DECISION_2026-11-22_PUBMED_RECORD_ONLY`, `PROJECT_OWNER`, 22/11/2026):

- 4 decisões `ACTIVE`;
- escopo de título, resumo e metadados;
- `valid_until` nulo, porque o fundamento não declara prazo;
- nenhuma permissão nova.

**Sem divulgação indireta.** Para documento não exibível:

- não aparece na lista, e o detalhe responde 404, o mesmo de documento inexistente;
- a fonte ChatGPT continua visível como referência, com `pilot_document = null`, sem marcador,
  sem botão e fora do filtro "piloto";
- os achados não o listam;
- as contagens (`linked_sources`, `pilot_processed` por período, `report_coverage_pilot`) são
  recalculadas só com documentos exibíveis agora;
- `not_displayable` é só um total.

No frontend, o piloto usa uma origem de consulta própria (`briefing-pilot`): uma falha do
piloto, como um 404 após revogação, limpa só os dados do piloto, nunca os do Briefing.

## 6. Separação das métricas E23 e piloto

O significado histórico não muda: `aries_processed`, `e23_documents`, `report_coverage` e
`sources_in_reports_not_processed` continuam sendo só E23. O teste compara a visão com e sem
piloto.

O piloto tem indicadores próprios:

- `stats.pilot`: admitidos, exibíveis, não exibíveis, fontes vinculadas e condição;
- `stats.report_coverage_pilot`: fontes citadas em reportes com documento do piloto exibível;
- `pilot_processed`, por período e no acervo complementar.

Não há visão combinada E23 + piloto.

## 7. Contratos e rotas

- **`GET /api/briefing/pilot`:** envelope do Briefing com `pilot`.
  - `pilot` é nulo quando o piloto não está configurado.
  - Contrato `aries-briefing-pilot-v1`: rótulo obrigatório, disponibilidade e motivo, contagens,
    documentos exibíveis, diagnóstico, integridade e validade (sem alerta, sem avaliação
    científica, sem revisão humana, sem LLM).
- **`GET /api/briefing/pilot/document?pilot_id=…`:** detalhe de um documento exibível.
  - Conteúdo: identificação e proveniência; aquisição; estados das etapas; A04; A05 (rótulo,
    motivo, evidência literal); A06 (menções com trecho literal e eventos); A08 (frases
    literais, conferência literal e `structurally_valid`); S34 (prioridade, motivo, menções de
    suporte, revisão indicada e `review_performed = false`, sem alerta); integridade;
    limitações.
  - `pilot_id` inválido responde 400; oculto ou inexistente, 404.
- **Proxy de desenvolvimento:** só essas duas rotas `GET`.
- **Contratos zod:** recusam contagem incoerente, vínculo sem base, revisão "realizada", alerta e
  rótulo diferente do obrigatório.

## 8. Frontend

- **Aba "Piloto E3-B":**
  - rótulo **"Processado no piloto E3-B — pipeline determinístico, sem validação científica
    independente"**;
  - tabela com identidade PubMed, A05, A06, A08 e S34;
  - diagnóstico operacional de T3 e R2;
  - integridade (execução, perfil, reabertura e replay) e limitações.
- **Análise do documento**, separada das condições C0, C1-v2 e C1-v3, nesta ordem:
  - identificação, fonte ChatGPT, aquisição e admissão, direito vigente e estado científico
    ("não validado · revisão humana não realizada");
  - A04;
  - A05 com motivo e trecho literal;
  - A06 com trecho literal, e "nenhum evento candidato registrado" quando não há eventos;
  - A08 só se estruturalmente válido;
  - S34 como prioridade ordinal consultiva, nunca risco calibrado;
  - integridade.
- **Reportes:** botão "Processado no piloto E3-B · ver análise" na fonte vinculada e opção de
  filtro "Com documento do piloto E3-B exibível".
- **Panorama:** cartão próprio do piloto; o cartão E23 não muda.

## 9. Testes

| Suíte | Resultado |
| --- | --- |
| `tests/test_briefing_pilot.py` (novo) | 27 testes |
| Briefing, catálogo, E3-B | ajuste de um teste do Briefing para separar as chaves do piloto: o E23 continua igual ao selado |
| Python, regressões afetadas | 260 aprovados: novo E3-D, Briefing, catálogo, E3-B, S38, A09-P2, compat A09-P2, A09-P3, portal S51, link S51, D4, D4-S; Ruff, formatação e mypy sem problemas |
| Frontend | 390 testes (29 do Briefing, 8 deles do piloto; 1 novo do proxy), `tsc`, ESLint, Prettier, build e checagem de layout (204 combinações sem rolagem horizontal) |

`tests/test_briefing_pilot.py` cobre:

- 3 admitidos de 5 alvos;
- exclusão de T3 e R2;
- vínculo exato DOI+PMID e só PMID;
- `MULTIPLE_TARGETS`, `DOI_DISAGREES` e URL que nunca liga;
- população adulterada e execução alterada;
- execução original byte a byte inalterada e ainda reabrível;
- os estados de recusa da seção 5 e as falhas de política (ausente, inválida, de outra
  população, trilha reordenada);
- perfil sozinho não exibe;
- ARIE/1 ausente ou adulterado;
- falha de reabertura sem derrubar o Briefing;
- marcadores e contagens após revogação;
- rotas sem vazamento;
- Briefing sem piloto inalterado;
- CLI, com recusa de sobrescrever a política.

## 10. Demonstração local com os quatro documentos

- **Reabertura e população.** A execução E3-C2 reabriu pelo leitor original antes e depois. A
  população foi gerada com 4 documentos, 4 vínculos exatos e replay `equivalent = true`. A
  política inicial tem 4 decisões.
- **Panorama.**
  - Cartão do piloto: 4 exibíveis, 4 admitidos, 0 não exibíveis, 4 fontes vinculadas.
  - Indicadores E23 inalterados: 23 documentos; 33 de 35 fontes citadas sem documento E23.
- **Aba do piloto.** Os 4 aparecem com a identidade PubMed conferida, todos com A05 pertinente,
  0 eventos A06, 3 frases A08 e S34 1. T3 e R2 ficam só no diagnóstico.
- **Análise.** A de T4 mostra a fonte vinculada por DOI exato, o direito vigente (interno, sem
  prazo), as 8 menções A06 com trecho, as frases A08 conferidas e S34 consultiva com revisão
  indicada e não realizada.
- **Reporte de 23/10.** Mostra "4 fontes citadas, 1 com documento E23, 2 com documento do piloto
  E3-B", e o botão abre a análise de T1, vinculada por DOI e PMID exatos.
- **Interface e rede.**
  - Celular (375 px) sem rolagem horizontal, console sem erros.
  - Todas as requisições ao `127.0.0.1`; nenhum acesso externo.
- **Revogação e expiração simuladas** como **dois cenários independentes**, cada um numa cópia
  isolada da política e partindo dos 4 documentos exibíveis. A original não foi tocada (SHA-256
  conferido).

  | Cenário | Documento oculto | Estado | Lista e detalhe | Contagens | `pilot_processed` em 23/10 |
  | --- | --- | --- | --- | --- | --- |
  | Cópia `revoked.json` | T4 | `REVOKED` | sai da lista; detalhe 404 | 3 exibíveis, 1 não exibível, 3 fontes vinculadas, 3 fontes citadas em reportes com documento do piloto | 2 → 1 |
  | Cópia `expired.json` | T1 | `EXPIRED` | sai da lista; detalhe 404 | 3 exibíveis, 1 não exibível, 3 fontes vinculadas, 3 fontes citadas em reportes com documento do piloto | 2 → 1 |

  Em cada cenário só o documento daquele cenário fica oculto; os dois nunca foram ocultados ao
  mesmo tempo. Nos dois:
  - a fonte do documento oculto deixa de ser marcada;
  - nenhum identificador, DOI, PMID ou título dele aparece nas projeções do piloto;
  - o identificador e o título dele não aparecem em nenhuma rota.

  O DOI da fonte ChatGPT continua na lista de fontes, como referência externa independente.

## 11. Compatibilidade com o E3-C2

A leitura usa o leitor original do piloto, com todas as verificações: software,
perfil, recibo, respostas brutas, documento reconstruído da resposta, linhas e livro. Funciona
porque `extensions/e3_pilot/` e os arquivos da impressão de software dele (entre eles
`briefing_catalog/identity.py`) não mudaram desde `fec11ee`.

**Se o piloto mudar no futuro** (por exemplo, a correção do T3), a execução histórica deixa de
reabrir com o código novo. Será então necessária uma ponte de compatibilidade como a da A09-P2
(`a09_consultative_compat`), com estas propriedades:

- reabrir com o código exportado e fixado por hash do `fec11ee`, sem desativar verificações;
- uso só para reabertura, nunca para executar;
- versão e aprovação próprias.

Ela não é necessária agora e não foi implementada.

## 12. Limitações e pendências

- **Revisão humana não realizada.** Os quatro documentos não estão validados; a leitura do
  responsável deve ser registrada à parte, sem alterar rótulos.
- **Escopo:** só resumos PubMed. Limites conhecidos dos agentes: A05 por expressão literal, A06
  com léxico restrito e sem eventos, A08 parcial, S34 sem diferenciação.
- **Exibição interna apenas.** O conteúdo dos documentos não entra no Git.
- **Pendências técnicas:**
  - o caminho da execução fica relativo à raiz do repositório;
  - o portal reabre população e execução a cada consulta, cerca de 60 ms em 4 documentos;
  - a política de exibição é editada à mão (acréscimo de decisões), sem ferramenta de revogação.

## 13. Diagnóstico do T3 (`PhraseNotFound`)

**Fato registrado.** A consulta ESearch executada (`10.1186/s12866-026-05603-6[doi]`) respondeu
HTTP 200 com:

- `Count` 0 e `IdList` vazio;
- `ErrorList/PhraseNotFound`;
- o aviso "No items found".

É tudo o que a resposta sustenta: a consulta, nessa forma e nessa data, não retornou registro.
Ela não permite afirmar por que (indexação, forma do DOI ou outro motivo).

**Comportamento atual.** O parser histórico do A02 (`aries.collection.pubmed._xml`) trata
qualquer `ErrorList` como `SOURCE_ERROR` antes de ler a contagem; o piloto registrou
`ACQUISITION_FAILED/SOURCE_ERROR`. O registro selado **não é reinterpretado**: a observação vai
só para o diagnóstico da população.

**Fixture.** `tests/fixtures/e3_pilot/esearch-phrase-not-found.xml` é sintético, com DOI fictício
e no formato real. O teste
`test_phrase_not_found_keeps_the_current_pilot_classification` documenta o comportamento atual.

**Correção futura** (versão nova do piloto, `e3-pilot-v2`, não implementada):

- antes do parser histórico, reconhecer `Count` 0 com `PhraseNotFound` como `NOT_FOUND`, sem
  alterar o A02;
- teste com o fixture acima;
- ponte de compatibilidade da seção 11 para a execução E3-C2.

## 14. Experimentos futuros (propostas, não implementadas)

Cada um exige condição versionada, protocolo próprio e preservação das linhas de base (C0 do E23
e E3-C2). Regras determinísticas primeiro; LLM só com pré-registro.

| Agente | Proposta | Comparação |
| --- | --- | --- |
| A05 | regra adicional por gene ou mecanismo de resistência (KPC, NDM, `bla*`, `mcr-*`, MDR-TB) | C0 × regra nova no E23 e no piloto, com casos de expressão literal ausente |
| A06 | léxico versionado com genes, siglas (MDR, XDR, ARG, ESBL), classes de antimicrobianos, elementos móveis, resistoma/viroma/fago e matrizes ambientais; dimensão de Saúde Única como menção, não inferida | contagem por categoria e revisão de trechos, C0 × léxico novo |
| A08 | remover rótulos de seção, evitar frases recortadas, preferir frases de resultado, mesmo limite de caracteres | conferência literal e cobertura de resultados, lado a lado |
| S34 | critérios consultivos verificáveis (gene de alto risco, organismo prioritário, múltiplas dimensões) mantendo a escala 0/1/2 | distribuição das prioridades com justificativa explícita, sem chamá-la de risco |

## 15. Publicação: critério substitutivo proposto (não aplicado)

Com Quality e Docs desativados por cota, um push do E3-D **não terá CI** no novo HEAD. A
proposta abaixo depende de decisão do responsável e **não** equivale a CI verde.

**Evidência substitutiva:**

1. **Base:** Quality completo aprovado no `5d99cbb`. O `fec11ee` já foi aceito por critério
   substitutivo.
2. **Testes Python:** 260 aprovados no código do E3-D. Cobrem o E3-D e as regressões afetadas:
   Briefing, catálogo, E3-B, S38, A09-P2, compatibilidade A09-P2, A09-P3, portal S51, link S51,
   D4 e D4-S. Ruff, formatação e mypy sem problemas.
3. **Frontend:** 390 testes aprovados, mais `tsc`, ESLint, Prettier, build e checagem de layout
   (204 combinações).
4. **Escopo do diff:** desde o `fec11ee`, só os arquivos do E3-D e a documentação. Nenhuma
   alteração em `e3_pilot`, `identity.py`, C0, C1-v2, C1-v3, Q-v2, A09-P2, D4 ou D4-S.
5. **Edições posteriores:** só documentação, sem código.
6. **Risco residual declarado:** a suíte completa (cerca de 3.400 testes) não rodou no novo
   HEAD. Uma regressão fora das suítes afetadas não seria detectada.

**Publicar o código não é publicar conteúdo científico.**

- **O que o push leva:** só código, testes com fixtures sintéticas e documentação sanitizada.
- **O que fica fora:** população, política de exibição, execução E3-C2, relatório E3-C3 e
  simulações continuam em `data/`, fora do Git.
- **Estado científico:** os quatro documentos continuam `PILOT_DETERMINISTIC_NOT_VALIDATED`, com
  revisão humana não realizada. O push não muda esse estado nem autoriza exibição externa.
