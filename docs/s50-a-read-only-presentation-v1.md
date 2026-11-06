# S50-A — apresentação read-only de lotes persistidos

## Checkpoint de encerramento técnico

[S50-A/A09 encerrados no escopo demonstrado](s50-a09-technical-closure.md).
Aceite desktop e caso experimental A09 preservados; checks finais de UI/UX adiados.
O [S50-B local](s50-b-human-feedback-v1.md) usa boundary e persistência próprios,
sem mudar este envelope read-only nem recalcular o assessment. A09 continua
`review_performed=NOT_OBSERVED` na projeção histórica; o painel de feedback mostra
separadamente os eventos humanos. [Runbook](s50-a09-local-demo-runbook.md).

## Decisão arquitetural

S50-A estende o servidor local S38 com uma interface isolada e versionada. O
adaptador em `demo/s50/` aceita somente diretórios configurados pelo operador na
CLI, reabre cada consulta com o validador canônico da origem e projeta uma
allowlist para o portal. Ele não lê diretamente documentos, bancos, prompts ou
recibos para completar a apresentação.

As origens permanecem distintas:

| origem configurada | contrato reaberto | contrato de apresentação |
| --- | --- | --- |
| `FUNCTIONAL_BATCH` | `functional-batch-query-v1` | `s50-a-presentation-v1` |
| `PROSPECTIVE_BATCH` | `prospective-batch-query-v1` | `s50-a-presentation-v1` |

Os endpoints S35/S37 e seus schemas não foram ampliados. O shell React reutiliza
componentes visuais e o cliente HTTP same-origin, enquanto `s50-contracts.ts`
mantém schemas Zod próprios.

## Fluxo read-only

```mermaid
flowchart LR
  O[Diretório definido na CLI] --> R[reopen canônico da origem]
  R -->|falha| X[409 sanitizado e nenhum conteúdo]
  R --> P[projeção S50-A allowlisted]
  P --> A[GET same-origin /api/s50]
  A --> Z[Zod S50-A]
  Z --> U[portal consultivo]
```

Cada requisição repete a reabertura. Revogação explicitamente fornecida ao
contrato de origem, expiração que o próprio validador trata como ativa,
adulteração, hash divergente, artefato incompleto e incompatibilidade de software
falham antes da projeção. S50-A não consulta registro externo de revogações. A
reabertura prospectiva preserva ainda a semântica histórica de aprovações já
consumidas (`active=false`); ela não transforma validade operacional expirada em
novo direito. O adaptador não coleta, prepara, gera embeddings, indexa, recupera,
executa o StateGraph ou chama agentes. A identidade de seleção é um SHA-256
derivado de origem, lote, posição e identidade documental completa, incluindo
ID e versão; o navegador nunca fornece um caminho de arquivo.

## Endpoints

- `GET /api/s50/overview?source=FUNCTIONAL_BATCH`
- `GET /api/s50/overview?source=PROSPECTIVE_BATCH`
- `GET /api/s50/document?source=<origem>&id=<sha256>`

Parâmetros ausentes, extras, repetidos ou inválidos são rejeitados. O servidor
preserva Host/Origin/Fetch Metadata, CSP, `Cache-Control: no-store`, limite de URL
e métodos somente leitura do S38. As falhas não incluem caminhos ou mensagens
internas.

O overview contém identidade do lote, proveniência, chamadas reais, estado de
avaliação científica, contagens e itens. O detalhe contém identidade documental,
estados A05/A06/A08, erros sanitizados, resultados permitidos, evidências,
metadados RAG, A09 consultivo e limitações. Campos ausentes permanecem ausentes;
`SIMULATED` não vira `LIVE`, e `contract_validated=true` não vira validação
científica. Ambos vinculam `presentation_sha256` à implementação local
`s50-a-software-v1`.

## Direitos e minimização

`functional_batch.project()` e `prospective_batch.project()` já aplicam
`display_fields`; seus validadores reabrem grants, permissões e vínculos
persistidos conforme o contrato de cada origem. S50-A não possui cadastro externo
de direitos ou revogações. Ele exige coerência adicional: uma linha redigida não
pode conter resultado de agente. Nesse caso, a UI mostra identidade e metadados
permitidos, indica a redação e não oferece outra rota para o texto.

Quando o conteúdo é exibível, somente campos tipados dos resultados já projetados
são copiados. Evidências preservam spans, texto literal disponível, negação,
incerteza e limitações. RAG expõe IDs, hashes, rank, score e estados observados;
o texto irrestrito do chunk não é incluído. Prompts, respostas brutas, usage,
tokens, grants, credenciais, URLs/URIs internas e diretórios não fazem parte do
contrato.

A09 exige `alert_authorized=false`. Para resultados generativos sem política
elegível, `score` permanece `null`; somente uma origem canônica
`S34_COMPATIBLE` pode preservar 0/1/2 como prioridade ordinal consultiva. Ausência
de score não é zero, probabilidade, risco ou confirmação epidemiológica.

## Portal

### A09 — explicabilidade consultiva prospectiva

A projeção acrescenta `processing.a09_explanation` opcional, identificado por
`s50-a09-explanation-v1`; o objeto estrito `processing.a09` publicado permanece
inalterado. Assim, o frontend novo aceita envelopes anteriores sem a explicação,
e o cliente publicado ignora o novo campo irmão sem rejeitar o A09. Não há mudança
no contrato de origem, no priorizador, na gramática ou no cálculo 0/1/2. O adaptador
lê o assessment persistido e confere sua
representação selada, método/versão, score e vínculos disponíveis de identidade e
hashes upstream. Não chama `assess()` nem `decide()` para explicar a avaliação.

| Antes | Depois |
| --- | --- |
| Score nulo descrito genericamente | Motivo distingue extração experimental, abstenção, irrelevância, incompletude, falha e ausência de observação. |
| Estado técnico e revisão ambígua | Rótulos legíveis, necessidade de revisão separada de revisão realizada (não observada). |
| Justificativa S34 aninhada ausente no painel | Política, versão, razão, limitações e hash da avaliação expostos por allowlist, quando presentes. |
| Referências de suporte não conectadas | IDs persistidos de menções/eventos ligam somente à evidência permitida já projetada; ausência não é reconstruída de texto livre. |
| Qualificadores sem motivo de exclusão A09 | Eventos negados/incertos preservam razão de exclusão de score 2; candidatos continuam não confirmados. |

`eligibility` distingue `ELIGIBLE`, `NOT_ELIGIBLE` e `NOT_OBSERVED`;
`review_status` distingue `REQUIRED`, `NOT_INDICATED` e `NOT_OBSERVED`.
`review_performed=NOT_OBSERVED` não afirma que um pesquisador revisou o resultado.
`reference_status` distingue `AVAILABLE`, `NOT_AVAILABLE` e `REDACTED`.
O overview preserva exatamente o A09 publicado e não inclui a explicação. O detalhe
usa os IDs das evidências
exibíveis. Campos de texto, avaliação integral e conteúdo não autorizado não são
copiados para a explicação. Linhas redigidas omitem IDs de suporte e revisões de
eventos. Referências ausentes permanecem explicitamente indisponíveis.

Scores legados sem assessment permanecem como metadado da origem, mas não ganham
política, justificativa ou elegibilidade comprovada artificialmente. Os lotes
experimentais atualmente aceitos pelas duas origens exigem score nulo: os testes
0/1/2 usam assessments S34 autorais isolados, não um novo modo de admissão de lote.
Não se amplia o runner para servir casos incompatíveis com seu contrato.

Score 0 não comprova ausência epidemiológica; scores 1/2 são prioridades de
revisão. Eventos A06 permanecem candidatos textuais, sem normalização ou
confirmação independente. `alert_authorized=false` é invariável. Revisão
autenticada e feedback pertencem ao S50-B; calibração e métricas científicas
continuam dependentes de avaliação independente.

O aceite anterior permanece `S50_A_DESKTOP_VISUAL_PASS / FINAL_CHECKS_PENDING`:
detalhe redigido, troca de origem, mobile e teclado aguardam verificação manual.
Testes automatizados desta extensão não encerram essas pendências.

A rota `/s50` oferece seleção da origem, overview do lote, lista de documentos e
detalhe das etapas, evidências, RAG, A09 e limitações. Não há aprovação, feedback,
edição, alerta ou ação operacional. Trocar origem cancela requisições e remove o
cache S50; qualquer falha de revalidação remove dados S50 anteriores. O cache é
apenas em memória, com `gcTime=0`, `staleTime=0`, sem polling ou persistência.

## Demonstração local

Com quatro diretórios já existentes e autorizados:

```sh
PYTHONPATH=src:extensions:experimental:. .venv/bin/python -m demo.s38.server \
  --historical-bundle "$ARIES_S35_OUTPUT" \
  --prospective-bundle "$ARIES_S37_OUTPUT" \
  --s50-functional-batch "$ARIES_FUNCTIONAL_BATCH_OUTPUT" \
  --s50-prospective-batch "$ARIES_PROSPECTIVE_BATCH_OUTPUT" \
  --host 127.0.0.1 --port 8766
```

Em outro terminal, executar `cd frontend && npm run dev` e abrir
`http://127.0.0.1:5173/s50`. O comando só reabre resultados; não cria bundles nem
reprocessa dados. Fixtures autorais dos testes demonstram ambas as origens.

## Falhas e limites

- `409 VALIDATION_BLOCKED`: origem rejeitou direitos, integridade ou software.
- `503 S50_SOURCE_UNAVAILABLE`: origem não foi configurada.
- `400`: parâmetros ou identidade inválidos.
- `404`: endpoint inexistente ou identidade não encontrada, sanitizado pelo
  boundary existente.

S50-A não constitui autenticação institucional, S50-B, monitoramento temporal,
avaliação científica, inferência, aquisição ou processamento de documentos. A
interface local continua limitada ao usuário e às permissões do processo no
host. Distribuição multiusuário exige autenticação e política de acesso próprias.

## Verificação

Regressões Python cobrem reabertura das duas origens, zero reprocessamento,
identidade, redação, adulteração, revogação injetada no contrato de origem,
software incompatível,
abstenção/SKIPPED, A09 nulo, RAG não enviado, caminhos e parâmetros. Vitest cobre
navegação, overview/detalhe, evidências e qualifiers, redação, A09, erro,
cancelamento, descarte de cache e preservação S35/S37. Os gates do repositório
permanecem pytest, Ruff, format, mypy, compileall, links/diff e os cinco checks
frontend.

A apresentação atual não incorpora automaticamente os resultados LIVE históricos
da P0-B2 v8: somente as duas projeções de lote configuradas na CLI são elegíveis.
A exibição do A09 existente também não conclui sua integração funcional, validação
de critérios ou calibração científica.
