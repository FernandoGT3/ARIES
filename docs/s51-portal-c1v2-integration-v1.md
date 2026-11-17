# S51-PORTAL — integração read-only da C1-v2 e comparação C0 × C1-v2

Contratos: `s51-experiment-presentation-v2` (C1-v2) e
`s51-condition-comparison-v1` (C0 × C1-v2). O contrato C0
`s51-experiment-presentation-v1` ([integração E23/C0](s51-portal-integration-v1.md))
não mudou. Estado: implementação local; homologação real somente leitura em
14/11/2026; sem commit ou push.

## 1. Objetivo e escopo

Permitir que o pesquisador explore no portal (`/experiments`) os resultados
**primários selados** da condição C1-v2 sobre os 23 documentos do E23, compare-os
com o C0 documento a documento e consulte evidências, estados e limitações, sem
reprocessamento. Fora do escopo, por desenho: diagnóstico F, revisão Q
automatizada, variantes C1-v3, C1-v1 (encerrada no rank 1), métricas e gold.

## 2. Arquitetura reutilizada

| Peça | Origem | Mudança |
| --- | --- | --- |
| Reabertura do corpus | `s51_a.corpus.reopen` | nenhuma |
| Reabertura C1-v2 | `s51_b_c1.gcp_resumability.reopen_gcp_live_resumable` | nenhuma |
| Direitos por documento, evidências literais, allowlist de A05/A06/A08 | `demo/s51/presentation.py` (`display_state`, `_Evidence`, `C0Presentation._stage`) | nenhuma no contrato C0 |
| Adaptador C1-v2 | novo `demo/s51/c1v2.py` (`C1V2Presentation`) | novo |
| Comparação | novo `demo/s51/comparison.py` (`Comparison`) | novo |
| Endpoints | `demo/s38/server.py` | rota de comparação e opções CLI |
| Portal | `S51Experiments`, `S51DocumentView`, novos `S51Comparison`, `S51Failure` | vistas e união de contratos |

Nenhum código foi acrescentado a `extensions/s51_b_c1/` ou
`extensions/s51_b_c1_operational/`, que entram nas assinaturas da C1.

## 3. Reabertura e integridade (falha fechada)

A cada consulta, `C1V2Presentation`:

1. reabre o corpus e exige a identidade configurada (`67009260…`);
2. abre o ledger original **somente** por URI SQLite `mode=ro` (sem escrita,
   journal ou arquivos auxiliares), copia um instantâneo consistente pela API de
   backup para um diretório temporário fora de `data/`, exige que o dump SQL da
   cópia seja igual ao do original e passa a cópia a
   `reopen_gcp_live_resumable()`. A transação idempotente do validador canônico
   ocorre apenas na cópia descartável; produtor e validador não foram alterados.
   O SHA-256 do original é conferido antes e depois
   (`S51_C1V2_LEDGER_CHANGED` caso contrário);
3. exige manifesto com o SHA-256 configurado pelo operador, lote `COMPLETE`, um
   checkpoint por documento selecionado, todas as sessões `TERMINATED`, retry 0
   e fallback falso;
4. exige autorização GCP não revogada, com `STORE_PRIVATE_GCP_RESULTS` e não
   expirada no instante da consulta;
5. confere vínculo checkpoint↔documento, `executor_mode=LIVE` e ausência de
   referências RAG;
6. aplica os direitos `DISPLAY_INTERNAL` de cada documento no instante da
   consulta (mesma regra do C0; derivado segue o documento).

O produtor selado (`3e823d85…`) coincide com o código corrente, e a verificação
não foi relaxada.

## 4. Direitos

Os documentos e campos exibidos são os mesmos do C0: `normalized_title` e
`prepared_text` do E23, com `DISPLAY_INTERNAL` para revisão acadêmica local e
privada, válidos até 06/01/2027. A autorização da C1-v2 registra retenção apenas
de resultados privados e o suplemento de direitos GCP está `COVERAGE_COMPLETE`;
a reavaliação FAO da C1 exige atribuição em qualquer projeção interna, o que o
detalhe exibe.

**Confirmação do responsável (14/11/2026).** Na conversa de execução desta
integração, o responsável confirmou que os resultados derivados da C1-v2 cabem em
`DISPLAY_INTERNAL` nas mesmas condições aplicadas ao C0: revisão acadêmica local e
privada, atribuição obrigatória, direitos vigentes verificados por documento no
instante da consulta, sem publicação externa nem redistribuição. É uma confirmação
da interpretação dos registros existentes, não uma autorização nova: nenhum
artefato científico, RightsRecord, grant histórico ou pacote foi criado ou
alterado.

## 5. Desfechos por etapa

O status selado `SUCCEEDED` nunca é exibido como "concluído" ou "correto". A
projeção deriva um desfecho descritivo:

| Desfecho | Origem selada | Leitura |
| --- | --- | --- |
| `VALID` | `SUCCEEDED` | estruturalmente válido; não implica correção |
| `VALID_EMPTY` | A06 `SUCCEEDED` com 0 menções e 0 eventos | vazio não comprova ausência no texto |
| `REJECTED` | `INVALID_RESPONSE` | o modelo respondeu fora do contrato |
| `OPERATIONAL_ERROR` | `OPERATIONAL_ERROR` | sem observação do modelo |
| `BLOCKED_BEFORE_SEND` | `PREFLIGHT_FAILED` | controle prévio impediu o envio |
| `SKIPPED_NOT_FORWARDED` | `SKIPPED` por A05 | não encaminhado |
| `SKIPPED_UPSTREAM_FAILURE` | `SKIPPED` por falha anterior | não tentado |

Em documento redigido, `VALID_EMPTY` vira `VALID` (o vazio seria um derivado).
Motivos em texto livre recebem códigos estáveis (`CONTRACT_ERROR`,
`RELATION_WITHOUT_LOCAL_EVIDENCE`, `MISSING_OR_UNKNOWN_KEYS`); qualquer motivo não
mapeado vira `UNMAPPED_REASON` e nunca é exposto.

## 6. Endpoints e CLI

- `GET /api/s51/overview?condition=C1-v2`
- `GET /api/s51/document?condition=C1-v2&id=<sha256>`
- `GET /api/s51/comparison?baseline=C0&condition=C1-v2`

Condições reconhecidas: `C0`, `C1-v2` e `C1-v3` (esta servida desde a
[integração C1-v3](s51-portal-c1v3-integration-v1.md); sem configuração → 503).
`C1` genérica e `C1-v1` são desconhecidas (400). Parâmetros estritos; comparação
exige exatamente o par C0/C1-v2 e as duas condições configuradas (senão 503).
Identidades de consulta incluem condição, corpus e manifesto: uma identidade C1-v2
não resolve na C0 (404). Erros de contrato continuam `409 VALIDATION_BLOCKED`
sanitizado.

```sh
.venv/bin/python -m demo.s38.server \
  --historical-bundle "$ARIES_S35_OUTPUT" --prospective-bundle "$ARIES_S37_OUTPUT" \
  --s51-corpus "$ARIES_S51_E23_CORPUS" \
  --s51-corpus-sha256 67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89 \
  --s51-c0-results "$ARIES_S51_C0_OUTPUT" \
  --s51-c1v2-batch "$ARIES_S51_C1V2_BATCH" \
  --s51-c1v2-ledger "$ARIES_S51_C1V2_LEDGER" \
  --s51-c1v2-manifest-sha256 "$ARIES_S51_C1V2_MANIFEST_SHA256" \
  --host 127.0.0.1 --port 8766
```

As três opções C1-v2 vão juntas e exigem o corpus. O processo roda na raiz que
contém `data/`.

## 7. Contratos

- **C1-v2 overview:** envelope (`condition="C1-v2"`,
  `condition_method="LLM_GPT_OSS_20B_C1V2"`, `manifest_sha256`), `corpus`,
  `execution` (lote, modelo, identidade do modelo, produtor, sessões, janela
  observada, métodos), `summary` (estados, desfechos, rótulos, menções, eventos,
  trechos, tentativas, tokens com completude, segundos de inferência),
  `availability`, `validity`, `items`, `limitations`.
- **C1-v2 detail:** igual ao C0, mais `outcome` e `operations` por etapa
  (`attempted`, `attempt_status`, `model_response`, tokens de entrada e saída,
  `usage_recorded`, `inference_seconds`). Sem payload, prompt, resposta,
  `request_sha256`, `session_id` ou evidência de runtime.
- **Comparação e direitos:** documento não exibível em qualquer das condições
  vira linha redigida, sem título, rótulos, desfechos ou contagens, e fica fora
  de **todos** os agregados (tabela cruzada, κ, estratos, A06/A08), que somam só
  `pairing.compared`; `pairing.redacted` informa quantos ficaram de fora. Assim,
  nenhum resultado se deduz por subtração em estratos pequenos. Filtros por
  concordância nunca selecionam o redigido, e as identidades cruzadas abrem
  apenas detalhes redigidos nas duas condições.
- **Comparação:** pareamento exato por `candidate_id`, `prepared_id`,
  `prepared_sha256` e `content_sha256`; A05 com tabela cruzada, pares decididos,
  concordâncias, κ de Cohen (descritivo, `null` se indefinido), concordância exata
  e estratos; contagens A06/A08 por desfecho, termos e trechos em comum; linhas
  por documento com as duas identidades de consulta. Linha redigida não traz
  rótulos nem desfechos.

No frontend, Zod estrito e discriminado por `condition` (`s51-contracts.ts`); o
detalhe é descartado se corpus e plano/manifesto divergirem do panorama.

## 8. Portal

`/experiments` passa a ter três vistas: **C0**, **C1-v2** e **Comparação**, e
mostra C1-v3 como indisponível. Trocar de vista cancela e descarta as consultas
S51 em memória.

- **C1-v2:** contexto da condição; cartões (relevantes, A06/A08 estruturalmente
  válidas sobre executadas, rejeições); distribuições de desfecho por etapa;
  indicadores operacionais (tentativas, tokens de entrada enviados, tokens de saída
  marcados como parciais, inferência); lista dos 23 com pílulas de desfecho e
  filtro por desfecho A06/A08.
- **Detalhe:** o mesmo leitor do C0, com desfecho, motivo traduzido e
  indicadores da tentativa por etapa; evidências literais destacadas no texto;
  direitos e atribuição.
- **Comparação:** aviso "concordância não é acurácia", cartões, tabela cruzada
  A05 com diagonal marcada, estratos, A06/A08 e lista pareada dos 23 com filtros e
  abertura do detalhe em qualquer condição.

## 9. Testes

- `tests/test_s51_portal_c1v2.py` (14), incluindo prova de leitura estrita do
  ledger (arquivo `0444` e diretório `0555` durante overview, detalhe e
  comparação; toda conexão ao original por `mode=ro`; bytes, mtime e listagem
  inalterados) e redação na comparação (agregados sem o redigido, identidades
  cruzadas redigidas nas duas condições): lote autoral **produzido pelo produtor
  canônico** com executor autoral que injeta resposta não JSON e exceção
  (rejeição A06/A08 e erro operacional A05); reabertura sem reprocessamento,
  contagens contra os checkpoints, evidências literais, ausência de campos
  privados, endpoints e parâmetros, isolamento de identidade entre condições,
  comparação, manifesto divergente, autorização expirada, redação por documento,
  referências inesperadas, checkpoint adulterado, desfechos, motivos e κ.
- `tests/test_s51_portal.py` ajustado ao novo conjunto de condições.
- Frontend: `tests/s51-c1v2.test.tsx` (15), contratos, cliente, troca de vista,
  filtros, detalhe, erro operacional, comparação e indisponibilidade; allowlist do
  proxy; layout Chrome em 180 combinações sem overflow (inclui C1-v2, detalhe e
  comparação).

## 10. Homologação real (14/11/2026)

Servidor S38 com os pacotes privados sob `strace`: overview C1-v2 200 `no-store`;
43 tentativas (31 aceitas, 11 rejeitadas, 1 erro operacional), 69.367 tokens de
entrada enviados, 23 sessões `TERMINATED`; desfechos A05 22 válidos/1 erro, A06 1
válido com menção, 6 válidos vazios, 6 rejeitados, A08 2 válidos e 5 rejeitados;
36 evidências literais conferidas; comparação 16/17 concordâncias entre decididos,
κ 0,876, concordância exata 16/23 e interseção A06 vazia, todos iguais à
[comparação documentada](s51-b-c0-c1v2-comparison-v1.md) e ao
[encerramento](s51-b-c1-c1v2-closure-v1.md). Nenhum termo privado nas respostas,
zero conexões de rede e um único `execve`. Ledger, os 188 arquivos do lote, o E23
e o C0 ficaram byte a byte inalterados. No navegador: troca de vistas, lista dos
23, abertura do par em C1-v2, 375 px sem overflow e console limpo. Nenhuma captura
de documento privado foi publicada.

## 11. Limitações científicas

Sem gold e sem métricas supervisionadas; concordância não é acurácia e C0 não é
referência. "Válido" é validade estrutural. Respostas rejeitadas não guardam a
resposta nem o usage, por isso tokens de saída são parciais. O documento com erro
operacional não tem observação do modelo. Estratos de 3, 10 e 10 documentos:
diferenças descritivas. A taxonomia de motivos do A05 difere entre condições.

## 11a. Verificações finais (14/11/2026)

Reexecutadas sobre os pacotes reais, só por leitura: 25 conexões ao ledger
original, todas `mode=ro`; ledger, mtime e listagem de `data/` inalterados;
nenhum diretório temporário remanescente; lote (188 arquivos), E23 e C0
íntegros; C1-v2 `COMPLETE` com 23 sessões `TERMINATED` e contagens iguais às
seladas; comparação com 23 pares comparados, 0 redigidos, 16/17 e κ 0,876.

## 12. Pendências

- Revogação apenas nos registros selados; direitos e autorização expiram em
  06/01/2027 (documentos redigidos e condição bloqueada depois disso).
- Commit, push e PR aguardam autorização.
