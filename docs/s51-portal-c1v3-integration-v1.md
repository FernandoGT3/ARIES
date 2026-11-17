# S51-PORTAL — integração read-only da C1-v3 (r1 encerrada)

Contrato: `s51-c1v3-presentation-v1`. Os contratos C0
(`s51-experiment-presentation-v1`, [integração E23/C0](s51-portal-integration-v1.md)),
C1-v2 (`s51-experiment-presentation-v2`) e a comparação C0 × C1-v2
([integração C1-v2](s51-portal-c1v2-integration-v1.md)) não mudaram. Estado:
implementação local, com homologação real somente leitura em 17/11/2026. Sem
commit nem push.

## 1. Objetivo e escopo

O objetivo é que o pesquisador consulte no portal (`/experiments`) a C1-v3 já
encerrada sob o [E1 v1](s51-c1v3-preregistration-e1-v1.md), conforme os
[resultados r1](s51-c1v3-r1-results-v1.md). A consulta cobre:

- a conclusão oficial;
- os critérios pré-registrados;
- o desenho experimental;
- os desfechos por documento e por variante;
- a avaliação Q-v2.

Tudo vem de artefatos já selados. Não há nova inferência, GCP, reprocessamento
generativo nem julgamento. Ficam fora do escopo:

- a r2, que não é executável sob o E1 v1;
- métricas supervisionadas e gold;
- qualquer seleção de variante.

A C1-v3 **não** é uma execução sobre os 23 documentos. Ela tem três populações:

- **P13**: ranks com A06 executável na C1-v2;
- **P10**: a fase A06 da C1-v3;
- **P7**: os documentos com pares A08 e com A08-iso.

As quatro variantes são P, P+V2, P+V1 e P+V1+V2. Ao todo há 11 pares A08 e 7 A08-iso.

## 2. Arquitetura reutilizada

| Peça | Origem | Mudança |
| --- | --- | --- |
| Corpus, direitos, evidências literais, allowlist A06/A08 | `demo/s51/presentation.py` (`display_state`, `_Evidence`, `C0Presentation._stage`) | só `KNOWN/SERVED_CONDITIONS` |
| Reabertura C1-v2 (ledger em cópia temporária) | `demo/s51/c1v2.py` (`C1V2Presentation._reopen`) | nenhuma |
| Reconstrução C1-v3 | `scripts/s51_c1v3_analysis.py::c1v3_conditions`, a mesma função que gerou as condições da revelação Q-v2 | nenhuma (importada) |
| Adaptador C1-v3 | novo `demo/s51/c1v3.py` (`C1V3Presentation`) | novo |
| Endpoints | `demo/s38/server.py` (rotas genéricas `overview`/`document`) | opções CLI |
| Portal | `S51Experiments` (nova vista), novo `S51C1v3.tsx`, `PreparedText`/`EvidenceButton` exportados de `S51DocumentView` | vista nova |

Nenhum código foi acrescentado a `extensions/s51_b_c1*`. Também não mudaram
`scripts/s51_c1v2_offline_analysis.py`, o produtor `extensions/s51_b_c1v3/`, o
script de análise, o motor Q-v2, os protocolos, os julgamentos, as decisões e os
fechamentos.

## 3. Reabertura e integridade (falha fechada)

A cada consulta, `C1V3Presentation` faz as verificações abaixo.

1. **Fechamento r1.** Exige o SHA-256 configurado (`e0c6dc5c…`). O JSON é lido
   de forma estrita: sem link simbólico, até 1 MiB e sem chave duplicada. Também
   exige:
   - schema `s51-c1v3-r1-closure-v1`;
   - `outcome = NONE_ELIGIBLE_AND_SATISFACTORY`;
   - `selected = null`, também em `criteria`;
   - ordem de seleção pré-registrada;
   - os hashes dos fechamentos P·r1 e A08-iso declarados em `prior_closures`.

   Qualquer divergência resulta em `409`.
2. **Revelação Q-v2.** Confere os hashes de `compiled.json`, `items.csv` e
   `manifest.json` declarados no fechamento. Exige o schema
   `s51-c1v3-q-v2-compiled-v1`, a classificação
   `EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD` e critérios idênticos aos do
   fechamento. O diretório privado fica fora de `data/` e do Git.
3. **Vínculo upstream.** Reabre a C1-v2 pelo caminho já homologado: ledger só por
   `mode=ro`, com o validador canônico rodando em cópia temporária. Exige o mesmo
   corpus (`67009260…`), o mesmo manifesto C1-v2 e o lote `COMPLETE`.
4. **Identidade do software.** Confere a impressão do produtor
   `s51_b_c1v3.binding.implementation()` e os SHA-256 de
   `scripts/s51_c1v3_analysis.py` e `s51_c1v2_offline_analysis`. Confere também os
   três arquivos de decisão (A06 v4, A08 v2, A08-iso v2). As referências são
   `closure.instruments`.
5. **Reconstrução determinística.** Só roda se o passo 4 passar. Executa
   `c1v3_conditions` sobre as respostas retidas e compara, por (rank, condição), o
   status e o `result_sha256` com:
   - as 52 linhas `per_variant` do fechamento P·r1;
   - os itens `a08iso.{original,V2}` do fechamento A08-iso.

**Degradação.** Quando uma equivalência não é comprovada, o par passa a mostrar
**só a estrutura selada**: status e código de motivo. Isso vale para um par
divergente, para software diferente (`SOFTWARE_IDENTITY_MISMATCH`), para decisão
divergente (`DECISION_HASH_MISMATCH`) e para falha da reconstrução
(`RECONSTRUCTION_FAILED`). Menções, eventos e trechos só aparecem com
`content_verified = true`. O panorama informa quantos pares foram reproduzidos.

## 4. Direitos

Valem os mesmos controles do C0/C1-v2: `DISPLAY_INTERNAL` por documento no
instante da consulta, atribuição obrigatória e consulta interna local. A
confirmação do responsável para resultados derivados
([C1-v2 §4](s51-portal-c1v2-integration-v1.md#4-direitos)) cobre os derivados da
C1-v3 nas mesmas condições. Nenhum RightsRecord, grant ou pacote foi criado ou
alterado.

Em documento redigido, a projeção não traz título, conteúdo, Q-v2 nem campos que
revelem conteúdo: tipo upstream, estado do resumo, trechos e correspondências V2.
Se houver qualquer documento redigido, o panorama omite as contagens oficiais dos
critérios e a referência C0/C1-v2, mantendo só o veredito booleano. Assim, nada se
deduz por subtração.

## 5. Contratos

**Overview:**

- envelope com condição `C1-v3`, método `LLM_GPT_OSS_20B_C1V3_R1`, corpus e
  SHA-256 do fechamento;
- `conclusion`: desfecho, `selected = null`, ordem, A08-iso sem piora pareada,
  estado r2, chamadas e vagas não usadas, classificação da avaliação;
- `criteria`: H0/C1/C2/C3 por variante, com contagens só sem redação;
- `reference`: C0 e C1-v2;
- `design`: populações, variantes, chamadas;
- `evaluator`;
- `incidents`: apenas código e escopo;
- `verification`;
- `availability`;
- `items`: os 13 de P13, com desfechos por condição, referência C1-v2 e Q-v2;
- `limitations`.

**Detail:**

- identidade com as populações do documento, `display` e conteúdo;
- `conditions`: estrutura selada, `content_verified`, A06/A08 pela mesma
  allowlist do C0, evidências literais e Q-v2;
- `c1v2_reference`: desfechos e Q-v2 de C0 e C1-v2;
- `verification` e `limitations`.

Nenhuma resposta bruta, prompt, `request_sha256`, `session_id`, caminho privado
ou texto livre do avaliador é exposto.

No frontend, os contratos Zod são estritos (`s51-contracts.ts`) e rejeitam:

- variante selecionada ou desfecho diferente do oficial;
- conteúdo sem `content_verified`;
- evidência sem vínculo literal;
- derivados em documento redigido.

O detalhe é descartado se o corpus ou o fechamento divergirem do panorama.

## 6. Endpoints e CLI

- `GET /api/s51/overview?condition=C1-v3`
- `GET /api/s51/document?condition=C1-v3&id=<sha256>`

Uma identidade C1-v3 não resolve em outra condição (`404`). Sem as opções abaixo,
a condição responde `503` e o portal informa a indisponibilidade.

```sh
.venv/bin/python -m demo.s38.server \
  --historical-bundle "$ARIES_S35_OUTPUT" --prospective-bundle "$ARIES_S37_OUTPUT" \
  --s51-corpus "$ARIES_S51_E23_CORPUS" \
  --s51-corpus-sha256 67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89 \
  --s51-c0-results "$ARIES_S51_C0_OUTPUT" \
  --s51-c1v2-batch "$ARIES_S51_C1V2_BATCH" \
  --s51-c1v2-ledger "$ARIES_S51_C1V2_LEDGER" \
  --s51-c1v2-manifest-sha256 "$ARIES_S51_C1V2_MANIFEST_SHA256" \
  --s51-c1v3-closure "$ARIES_S51_C1V3_CLOSURE" \
  --s51-c1v3-closure-sha256 e0c6dc5cce6cedbcae33e72d8701da77523dcdd2009c5ddc11a73bd20c268260 \
  --s51-c1v3-decisions "$ARIES_S51_C1V3_A06" "$ARIES_S51_C1V3_A08" "$ARIES_S51_C1V3_ISO" \
  --s51-c1v3-qv2-reveal "$ARIES_S51_C1V3_QV2_REVEAL" \
  --host 127.0.0.1 --port 8766
```

As quatro opções C1-v3 vão juntas e exigem a C1-v2 configurada. O processo roda
na raiz que contém `data/`.

## 7. Portal

`/experiments` ganha a vista **C1-v3 · r1 encerrada**, ao lado de C0, C1-v2 e
Comparação. Ela mostra:

- **Conclusão:** "Nenhuma configuração satisfez todos os critérios
  pré-registrados", com `NONE_ELIGIBLE_AND_SATISFACTORY`, `selected = null`, o
  aviso de que não é uma execução sobre os 23 documentos e a nota sobre a r2.
  Nenhuma variante aparece como vencedora, nem mesmo a que tem mais menções ou
  resumos.
- **Critérios:** tabela H0/C1/C2/C3 × variante com "Atende" ou "Não atende".
- **Desenho:** populações, chamadas, verificação ("conteúdo reproduzido… X de
  Y"), avaliador Q-v2 identificado como automatizado e exploratório, não gold, e
  incidentes.
- **Documentos de P13:** desfechos A06/A08 por variante e A08-iso, com filtros por
  categoria, população (P10/P7) e busca.
- **Detalhe:** seletor de condição, texto preparado com destaque das evidências
  aceitas, menções, eventos e resumo, cartão Q-v2 e uma tabela com o documento em
  todas as condições, incluindo C0 e C1-v2 como referência.

## 8. Testes

**Python:** `tests/test_s51_portal_c1v3.py` (6). Usa fechamentos, decisões e
revelação Q-v2 autorais sobre o lote C1-v2 autoral, com reconstrução injetada.
Cobre:

- panorama, detalhe e servidor, com os bytes do ledger inalterados e uma
  identidade C1-v3 que não resolve na C1-v2;
- par não reproduzido degradando para estrutura;
- software divergente resultando só em estrutura;
- falhas de integridade com `409`: fechamento, fechamento anterior, Q-v2,
  `selected` e corpus;
- redação: sem conteúdo, Q-v2 ou contagens oficiais;
- identidades obrigatórias na construção.

**Frontend:** `tests/s51-c1v3.test.tsx` (9). Cobre contratos, desfecho oficial,
critérios, filtro por população, abertura do detalhe, troca de condição,
evidência no texto, retorno do foco e indisponibilidade. Também foram atualizados
a allowlist de fixtures e o layout Chrome: 204 combinações sem overflow, incluindo
C1-v3 e o detalhe.

## 9. Homologação real (17/11/2026)

Servidor S38 sobre os pacotes privados, consultado por HTTP local:

- **Panorama C1-v3:** `200`, com `NONE_ELIGIBLE_AND_SATISFACTORY`,
  `selected = null`, r2 `NOT_EXECUTABLE_UNDER_E1_V1`, 54 chamadas e 10 vagas não
  usadas.
- **Populações:** P13 = 13, P10 = 10, P7 = 7; 13 documentos exibíveis e 0
  redigidos.
- **Integridade:** fechamento, Q-v2 e software conferidos; conteúdo reproduzido
  em **66 de 66** pares.
- **Reconstrução:** as 52 linhas P·r1 reproduzem status e hash selados.
- **Evidências e privacidade:** 92 evidências literais conferidas contra o texto
  preparado, nos 13 detalhes, e nenhum caminho ou campo privado nas respostas.
- **Isolamento e regressão:** uma identidade C1-v3 consultada como C1-v2 dá `404`;
  C0 e C1-v2 continuam `200`.
- **Somente leitura:** o hash agregado do ledger C1-v2, do lote, dos três
  fechamentos, das três decisões e da revelação Q-v2 ficou igual antes e depois.

## 10. Limitações científicas

- O Q-v2 é um avaliador automatizado e exploratório, não gold nem validação
  humana.
- "Aceito" é validade estrutural, não correção científica.
- O E23 é um conjunto de desenvolvimento, sem afirmação de generalização.
- As populações P13/P10/P7 não são comparáveis aos denominadores de 23 do C0 e da
  C1-v2.
- A conclusão oficial é negativa e nenhuma variante foi selecionada, congelada ou
  promovida.

## 11. Pendências

- Commit, push e PR aguardam autorização.
- Direitos e autorizações seguem as datas de validade dos registros selados.
