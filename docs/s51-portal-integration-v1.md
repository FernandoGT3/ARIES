# S51-PORTAL-00–03 — integração read-only do E23/C0 ao Portal ARIES

Contrato: `s51-experiment-presentation-v1`. Estado: implementação local, sem
commit/push; homologação real executada em 10/11/2026 contra os pacotes privados.

## 1. Objetivo

Tornar consultáveis no portal os 23 documentos reais do corpus E23 e os
resultados **já persistidos** da condição C0 `RULE_BASELINE`, respeitando os
direitos registrados por documento. Não há novo processamento: a projeção apenas
reabre, valida e seleciona campos permitidos.

## 2. Contexto S51

E23 (S51-A v2) e C0 (S51-B) estão descritos no [roadmap](14-roadmap.md) e no
[protocolo v2](s51-a-protocol-a-v2.md). C1 `gpt-oss-20b` não possui resultados
persistidos; os contratos de prontidão C1
([runner](s51-b-c1-runner-readiness-v1.md), [retomada](s51-b-c1-resumability-v1.md),
[runtime](s51-b-c1-gcp-private-runtime-v1.md)) não são resultados.

## 3. Inventário dos pacotes

Os pacotes ficam em `data/` do checkout principal (ignorado pelo Git) e são
indicados somente pelo operador na CLI:

| pacote | arquivos selados | validador canônico |
| --- | --- | --- |
| freeze E23 (`s51-prospective-corpus-v2`) | `corpus.json` e provas de freeze | `s51_a.corpus.reopen` |
| C0 (`s51-protocol-a-deterministic-results-v1`) | `authorization.json`, `plan.json`, `results.json`, `receipt.json` | `s51_b.adapter.reopen_deterministic` |

Nenhum pacote foi copiado, ligado simbolicamente, reescrito ou reexecutado. Os
hashes de integridade dos dois pacotes foram reconferidos após a homologação:
inalterados.

## 4. Auditoria E23 (S51-PORTAL-00)

- `reopen()` passou com o produtor corrente igual ao produtor selado (o caminho
  de revalidação semântica integral foi executado).
- Identidade lógica `67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89`
  conferida por `fingerprint(corpus)`; schema v2, política
  `s51-exploratory-23-v2`, 23 selecionados (3 NEWS, 10 SCIENTIFIC_ARTICLE,
  10 OFFICIAL_COMMUNICATION).

## 5. Auditoria C0

- `reopen_deterministic()` passou: recibo completo, arquivos com hash, plano e
  autorização vinculados, corpus reaberto, autorização de processamento válida no
  instante observado, 23 linhas revalidadas pelos contratos A05/A06/A08 e resumo
  recomputado igual ao persistido.
- Ordem documental do plano igual à seleção do corpus; vínculo linha↔documento
  por ID, versão, `prepared_id` e hashes.
- Checkpoints observados (não constantes do código): A05 18 `SUCCEEDED`/5
  `ABSTAINED` (11 relevantes, 7 irrelevantes, 5 abstenções); A06 e A08
  11 `SUCCEEDED`/12 `SKIPPED`; 86 menções; 0 eventos candidatos; 33 spans de
  resumo; retry 0; fallback falso; zero destinos externos;
  `scientific_evaluation=NOT_PERFORMED`, `metrics=null`, `gold_reference=false`,
  `alert_authorized=false`.

## 6. Compatibilidade de produtor

O recibo C0 compara `receipt.producer` com `s51_b.adapter.implementation()`. Na
base `origin/main` 845fc6b os arquivos do produtor são idênticos aos selados; a
verificação não foi relaxada nem contornada. Se o produtor mudar, a projeção
falha com `409 VALIDATION_BLOCKED` (testado); uma reabertura histórica exigiria
exportação hash-pinned própria, não implementada aqui.

## 7. Matriz de direitos

Direitos efetivos: `RightsRecord` por documento, finalidade
`S51_PROTOCOL_A_INTERNAL_REVIEW`, `may_store_internal=true`,
`may_display_internal=true`, `may_redistribute=false`, validade até
06/01/2027 (por documento), `revoked=false`, `governance_status=allowed_internal`;
as notas restringem a revisão acadêmica local, privada e não comercial do campo
congelado (resumo ou excerto editorial), sem transmissão, publicação ou
redistribuição. A reavaliação FAO do trilho C1 registra 23 `COVERED` e exige
atribuição em qualquer projeção interna.

| Campo | Fonte | Direito necessário | Permitido | Tratamento |
| --- | --- | --- | --- | --- |
| Identidade, versão, categoria, posição, fonte (id) | E23/C0 | metadado técnico | sim | sempre exibido |
| Estado operacional A05/A06/A08 e motivo | C0 | metadado técnico | sim | sempre exibido (códigos sanitizados) |
| Título normalizado, texto preparado | PreparedDocument | `DISPLAY_INTERNAL` vigente + campo em `fields` | sim (23/23) | exibido; redigido se direito inativo |
| Nome da fonte, datas de publicação/coleta, atribuição, licença | RawDocument/rights | idem | sim | exibido somente se exibível |
| Decisão/rótulo/motivo A05 e spans | C0/A05 | derivado do campo exibível | sim | allowlist; redigido com o documento |
| Menções, eventos e spans A06 | C0/A06 | idem | sim | allowlist; texto conferido contra o campo |
| Resumo, spans e vínculos A08 | C0/A08 | idem | sim | allowlist; texto conferido contra o campo |
| URL original, aliases, DOI/PMID, texto original bruto, metadata_json | RawDocument/record | minimização | não necessário | nunca projetado |
| Autorizações, aprovador, evidências/notas de direitos, caminhos, plano privado, durações | pacotes | não destinados à projeção | não | nunca projetado |

## 8. Decisões contratuais

- A exibição local e privada no portal, ao próprio operador, é tratada como
  `DISPLAY_INTERNAL` na finalidade registrada. Esta interpretação dos registros
  existentes foi confirmada explicitamente pelo responsável em 10/11/2026, na
  conversa de execução desta integração. Não é uma nova autorização: nenhum
  grant, RightsRecord ou pacote foi criado ou alterado, e redistribuição,
  transmissão e publicação continuam não autorizadas.
- Resultado derivado segue o direito do documento: documento redigido não expõe
  título, texto, rótulos, contagens, evidências ou atribuição.
- A autorização de armazenamento C0 (`STORE_PRIVATE_RESULTS`) precisa estar
  ativa no instante da consulta; expirada ou revogada, a condição inteira bloqueia.

## 9. Arquitetura da projeção

`demo/s51/presentation.py` (`C0Presentation`) — a cada consulta:
`reopen_deterministic` → confere que `plan.corpus_path` é o diretório configurado
→ `reopen` do corpus → identidade igual à configurada → schemas → autorização
ativa → direitos por documento no instante atual → allowlist. Não importa nem
chama classificador, extrator, sumarizador, StateGraph, retriever, encoder, LLM,
transporte ou GCP; não escreve nada. Custo medido ≈0,2 s por consulta.

Identidade de consulta: SHA-256 de versão de apresentação, condição, corpus,
plano, posição, candidato, documento, versão e hash preparado. Uma identidade C0
nunca resolve outra condição.

## 10. Endpoints

> Atualização de 14/11/2026: a C1-v2 foi integrada com contratos próprios e a
> comparação C0 × C1-v2 ([integração C1-v2](s51-portal-c1v2-integration-v1.md)).
> Desde então, `condition=C1` genérica é desconhecida (400) e `C1-v3` responde
> 503. O contrato C0 abaixo permanece inalterado.

Acrescentados ao servidor S38, sem alterar rotas S35/S37/S50:

- `GET /api/s51/overview?condition=C0`
- `GET /api/s51/document?condition=C0&id=<sha256>`

Parâmetros estritos; `condition` desconhecida → 400; `C1` (reconhecida, sem
adaptador) ou C0 não configurada → `503 S51_CONDITION_UNAVAILABLE`; identidade
inválida → 400; inexistente → 404; falha de contrato → `409 VALIDATION_BLOCKED`
sanitizado. Host/Origin/Fetch Metadata, CSP, `no-store` e GET/HEAD herdados.

CLI (as três opções juntas, ou nenhuma):

```sh
.venv/bin/python -m demo.s38.server \
  --historical-bundle "$ARIES_S35_OUTPUT" --prospective-bundle "$ARIES_S37_OUTPUT" \
  --s51-c0-results "$ARIES_S51_C0_OUTPUT" \
  --s51-corpus "$ARIES_S51_E23_CORPUS" \
  --s51-corpus-sha256 67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89 \
  --host 127.0.0.1 --port 8766
```

O processo deve rodar na raiz que contém `data/` (exigência do armazenamento S39).

## 11. Schemas

Overview: envelope (`presentation_version`, `presentation_sha256`, `condition`,
`condition_method`, `corpus_sha256`, `plan_sha256`), `corpus`, `execution`,
`summary` (copiado do pacote validado), `availability`, `validity`
(`NOT_PERFORMED`, `metrics=null`, RAG `NOT_EXECUTED`, A09 `NOT_PART_OF_CONDITION`,
feedback `NOT_AUTHORIZED`, alertas falsos), `items`, `limitations`. Detalhe:
`identity`, `display`, `content`, `stages` A05/A06/A08, `evidence`, `validity`,
`limitations`. Zod estrito em `frontend/src/services/s51-contracts.ts`.

## 12. Integração frontend

Rota `/experiments` (área Plataforma, UX-05), carregada sob demanda:
seletor de condição (C1 desabilitado e explicado), contexto do corpus/condição,
cartões e distribuições operacionais, lista dos 23 com filtros locais (categoria,
classificação, exibição, busca), detalhe com identidade, direitos e atribuição,
texto preparado com destaque do span selecionado, A05, A08 (resumo, trechos,
menções referenciadas por ID persistido), A06 (menções e eventos), proveniência,
limitações e diagnóstico técnico em divulgação progressiva. Sem A09, RAG,
feedback S50-B ou alertas.

## 13. Identidade e cache

React Query com chaves `["s51", condição, …]`; o detalhe inclui corpus e plano do
panorama e é descartado se divergir (`IDENTITY_MISMATCH`). Falha de revalidação
apaga o conteúdo S51 anterior (cache compartilhado do portal). Somente memória;
sem `localStorage`, `sessionStorage` ou cookies.

## 14. Segurança

Caminhos apenas pela CLI; symlink e `..` rejeitados; nenhuma rota de arquivo;
respostas sem caminhos, autorizações, aprovadores, notas de direitos, URLs
originais ou prompts (testado). Proxy Vite aceita apenas os dois novos GET.

## 15. Testes

- Python: `tests/test_s51_portal.py` (20 casos): reabertura sem reprocessamento
  (classify/extract/summarize/execute/preflight/LLM/retriever/encoder/grafo/
  `urlopen` proibidos), contagens contra o pacote, texto de evidência contra o
  campo, endpoints/parâmetros/cabeçalhos, expiração por documento no instante da
  consulta, autorização expirada, estados de direitos (revogado, finalidade,
  negado, desconhecido, expirado), adulteração, arquivo ausente, produtor
  incompatível, corpus divergente, caminho divergente, schema, identidade
  duplicada, caminhos e identidade por condição.
- Frontend: `tests/s51.test.tsx` (17), allowlist em `security.test.ts`, fixtures
  de layout validadas pelos schemas e verificação Chrome.

## 16. Homologação real

Servidor S38 com os pacotes reais sob `strace`: overview 200 com `no-store` e
CSP; 23 detalhes consultados; contagens observadas iguais à seção 5; 23
exibíveis; 137 evidências com texto literal conferido; nenhum termo privado nas
respostas; C1 → 503; condição inválida → 400; identidade desconhecida → 404;
Host estranho → 403. Nenhuma chamada `connect` de rede (apenas tentativas ao
socket local do nscd) e um único `execve`. No navegador (portal via proxy Vite):
23 linhas, abertura, destaque literal, foco no texto e retorno ao botão de
origem, 375 px sem overflow, sem armazenamento no navegador nem erros de console.
Nenhuma captura de documento privado foi publicada.

## 17. Limitações científicas

Sem gold, accuracy, precision, recall, F1, validação por especialistas,
confirmação epidemiológica ou comparação C0/C1. Abstenção não é irrelevância;
zero eventos não comprova ausência epidemiológica.

## 18. Compatibilidade futura C1

> Concluída para a C1-v2 em 14/11/2026: [integração C1-v2](s51-portal-c1v2-integration-v1.md).

`KNOWN_CONDITIONS` já reconhece C1, que responde 503 até existir um adaptador
próprio. Uma integração C1 exigirá pacote persistido com reabertura canônica,
correspondência ao E23, direito de exibição, proveniência e campos próprios; o
schema Zod aceita somente `C0` até lá. Nenhum dashboard comparativo foi criado.

## 19. Pendências

- Revogação conferida apenas nos registros selados; não há registro externo.
- Direitos expiram em 06/01/2027; depois disso os documentos aparecem redigidos e
  a condição bloqueia quando a autorização C0 expirar.
- Commit, push e PR aguardam autorização.

## 20. Decisão de encerramento

`S51_PORTAL_C0_INTEGRATED_LOCALLY / REAL_HOMOLOGATION_PASS /
SCIENTIFIC_EVALUATION_NOT_PERFORMED / C1_DISABLED`; interpretação de exibição
interna confirmada pelo responsável em 10/11/2026 (seção 8).
