# A09-P3 — fila consultiva e integração ao portal v1

**Estado: IMPLEMENTED / VERIFIED LOCALLY; verificação offline supervisionada sobre a
saída real da A09-P2 em 16/11/2026.** Branch `feat/a09-consultative-e23`, sobre o
commit P2 `ce15015578a812ed6c979810946b4b31e4f05376`. A fila apresenta avaliações
consultivas derivadas; não é risco epidemiológico, confirmação de surto nem alerta.
Avaliação científica: `NOT_PERFORMED`. FR-007/FR-009 (apresentação); P8-01 parcial;
OQ-009 aberta.

## 1. Arquitetura da apresentação

| Camada | Arquivo | Papel |
| --- | --- | --- |
| Adaptador read-only | `demo/a09/presentation.py` (novo) | Reabre a saída A09-P2, fixa o manifesto, aplica direitos correntes e projeta por allowlist |
| API local | `demo/s38/server.py` | Três rotas `/api/a09/*`; adaptador importado só quando configurado |
| Proxy de desenvolvimento | `frontend/dev/security.ts` | Allowlist das três rotas |
| Contrato e cliente | `frontend/src/services/a09-contracts.ts`, `api.ts` | Schemas Zod estritos e vínculo ao manifesto |
| Vocabulário | `frontend/src/services/a09-presentation.ts` | Rótulos, áreas, semântica do score, filtros |
| Interface | `frontend/src/features/A09Queue.tsx` | Visão "Priorização consultiva · A09" na página Experimentos |
| Reuso S51 | `S51Experiments.tsx`, `S51DocumentView.tsx` | Nova opção de visão; prop opcional `initialEvidence` |

Arquivos que **não** podem mudar sem invalidar identidades e não foram tocados:
`extensions/a09_consultative/` (identidade de software da P2, `69bc994d…`, igual à
registrada no manifesto real), `demo/s51/*.py` (identidade da apresentação S51,
`4155383f…`), `src/aries/prioritization/` e os pacotes da C1/F/C1-v3. Nenhuma
assinatura inclui `demo/s38/`, `demo/a09/` ou o frontend.

## 2. Contrato da API

`a09-consultative-queue-presentation-v1`, GET somente, parâmetros estritos:

| Rota | Parâmetros | Resposta |
| --- | --- | --- |
| `/api/a09/overview` | nenhum | Documentos únicos, avaliações, áreas, distribuição por condição, assessments S34, validade, limitações |
| `/api/a09/queue` | `condition` ∈ {`C0`, `C1-v2`} | Itens da condição na posição E23 e grupos por área (`s34`, `unscored`) |
| `/api/a09/document` | `condition`, `id` (`record_id`, 64 hex) | Avaliação: motivo, critérios, score, suporte, revisão, etapas de origem, limitações |

- `400`: parâmetro extra, ausente, repetido, condição desconhecida (inclusive `C1-v3`)
  ou identidade inválida.
- `404`: registro de outra condição.
- `503`: A09 não configurada.
- `409 VALIDATION_BLOCKED` (mensagem neutra): qualquer falha de contrato, integridade
  ou direitos.
- `403`: Host ou Origin fora do loopback.

Todas as respostas mantêm `Cache-Control: no-store`, CSP e `nosniff` do servidor.
Nenhum caminho de arquivo é aceito ou devolvido. O servidor é configurado pelo
operador com `--a09-output` e `--a09-manifest-sha256`, além das opções S51 de
corpus, C0 e C1-v2. Sem elas, as rotas respondem 503 e nenhum dado de demonstração
é exibido.

A resposta de detalhe usa `query_identity` = `record_id` (verificado pelo cliente) e
leva a identidade S51 em campo separado, `s51_query_identity`, para não confundir
identificador de apresentação com identificador científico.

## 3. Estrutura da fila

Áreas semânticas, derivadas de `review.indication` da P1:

| Área | Indicação | Conteúdo típico |
| --- | --- | --- |
| Revisão indicada | `REQUIRED` | S34 com score > 0, extração generativa a apreciar, abstenção, A06 válido e vazio |
| Pendências técnicas | `NOT_DETERMINED` | Rejeição contratual, erro operacional, etapa não executada |
| Sem revisão indicada | `NOT_INDICATED` | Irrelevante, S34 com score 0 |

`NOT_DETERMINED` não é prioridade baixa e `NOT_INDICATED` não comprova ausência de AMR.
A visão geral distingue 23 documentos únicos de 46 avaliações documento–condição.

## 4. Ordenação

- Dentro de cada área, dois grupos que nunca se misturam.
- Grupo **S34**: score decrescente e desempate lexicográfico por `prepared_id`, a regra
  da fila S34 (`aries.prioritization.workflow.queue_for`).
- Grupo **sem score**: posição no E23.
- Condições são filas separadas; não há ranking entre C0 e C1-v2 nem pesos de estado,
  fonte ou evento.

## 5. Direitos correntes

Cada consulta executa:

1. `reopen_derived` da saída P2: selos, recibo, manifesto, software, registros,
   índice e contagens;
2. comparação do `manifest_sha256` com o fixado pelo operador;
3. `availability`, que reabre E23/C0/C1-v2 pelas projeções S51 e aplica
   `validate_processing_authorization` e `display_state` no instante da consulta.

O estado de exibição persistido na P2 não é usado. Se o documento não for exibível
agora, o suporte vira `REDACTED`, sem `target_id`, `evidence_id` nem qualificadores.
Autorização expirada, revogada ou incompatível bloqueia a resposta inteira (409),
sem cache no navegador nem resposta anterior.

## 6. Integração com o detalhe S51

O botão "Documento" e "Ver trecho no documento" abrem o `S51DocumentView` existente,
com as mesmas consultas (`s51/overview`, `s51/document`) e o mesmo vínculo de corpus
e execução da página de experimentos. Os direitos S51 são reaplicados por aquela
rota. `initialEvidence` só seleciona o trecho se a resposta S51 contiver o mesmo
`evidence_id`. Evidência ausente, ambígua, incompatível ou redigida é explicada sem
botão de navegação. Ao fechar, o foco volta ao botão que abriu o detalhe.

## 7. Revisão humana

A fila mostra indicação (`REQUIRED`, `NOT_INDICATED`, `NOT_DETERMINED`) e realização
(`NOT_OBSERVED`), separadamente. O S50-B vincula feedback a linhas S50-A
(`functional_batch`/`prospective_batch`, `bundle_sha256`, `result.json`). Não
existe vínculo seguro e inequívoco com condições S51 nem com `record_id` da A09-P2.
Por isso `review.performed` permanece `NOT_OBSERVED` e nenhum registro S50-B é
lido. A integração fica como pendência delimitada (seção 11).

## 8. UI/UX e acessibilidade

- Visão integrada à página Experimentos, ao lado da comparação. Reutiliza
  `Panel`, `StatCard`, `StatusPill`, tabelas `s51-table`, barra de filtros, estados
  de carregamento/erro/indisponibilidade (`S51Failure`) e o detalhe S51.
- Títulos semânticos (`h2` da visão e do detalhe, `h3` por área), tabelas com
  `caption`, regiões rolantes rotuladas e focáveis, filtros com `label`, botões com
  `aria-label` que nomeiam posição e condição.
- Foco vai ao título ao abrir a justificativa e volta ao acionador ao fechar.
- Tons neutros para pendência técnica e informativos para revisão; nada usa a cor
  de erro grave. Texto acompanha todo ícone e cor.
- Linguagem para o pesquisador: motivo e score descritos em português; códigos em
  "Rastreabilidade técnica" (`<details>`). Nenhum rótulo de risco, surto confirmado
  ou alerta.

## 9. Testes e resultados (16/11/2026)

**Backend** — `tests/test_a09_p3.py`, 6 testes sobre pacotes C0/C1-v2 autorais com
saída P2 derivada uma vez:

- leitura sem derivação, recálculo S34, agentes, `evaluate` ou gravação (todos
  monkeypatched para falhar);
- fontes e saída P2 byte a byte iguais e nenhuma entrada nova em `data/`;
- contagens, áreas, grupos e score nulo em C1-v2;
- `s51_query_identity` igual à identidade da projeção S51;
- ausência de texto, caminhos e rótulos alarmistas;
- ordenação S34 por score e `prepared_id`, sem score por posição;
- pino de manifesto e adulteração (409 neutro);
- direitos expirados (409) e redação corrente;
- validação de rotas (400/403/404/503, `no-store`);
- isolamento de importações.

```bash
set -o pipefail; python -m pytest tests/test_a09_consultative.py tests/test_a09_p2.py tests/test_a09_p3.py tests/test_s51_portal.py tests/test_s51_portal_c1v2.py tests/test_s38_p.py tests/test_demo_ui.py tests/test_s50_a.py tests/test_s50_priority.py tests/test_s51_b.py tests/test_prioritization.py tests/test_s47.py -q -p no:cacheprovider; echo "pytest_exit=$?"
```

Resultado: **283 aprovados, `pytest_exit=0`**, 218,57 s. Ruff, formatação e mypy
(`src`, pacote P2 e `demo/a09`) sem pendências.

**Frontend** — `tests/a09-queue.test.tsx`, 8 testes:

- contratos aceitam as fixtures e recusam score fora de S34, score em C1-v2, área
  incoerente e `alert_authorized=true`;
- documentos versus avaliações;
- três áreas e tabelas S34 e sem score separadas;
- C1-v2 sem score;
- filtros e limpeza;
- justificativa com foco no título e retorno ao acionador;
- trecho autorizado aberto no detalhe S51 existente (`<mark>`), com retorno do foco;
- estados 503, 409 e manifesto divergente sem dados;
- ausência de linguagem de risco ou alerta.

`tsc`, ESLint e Prettier sem pendências. Vitest com todo o frontend: 24 arquivos,
**339 testes, `vitest_exit=0`**. Verificação de layout: 180 combinações sem overflow
(páginas existentes; não percorre a visão A09). Build de produção concluído.

**Suíte Python integral: continua PENDENTE** (porta 8080 do teste S49; dívida técnica
registrada na A09-P1). Não foi executada neste incremento.

## 10. Verificação real offline (supervisionada)

O servidor rodou na raiz cujo `data/` contém os pacotes, com o código desta branch
no `PYTHONPATH`, em `127.0.0.1:18766`. O Vite rodou em `127.0.0.1:5173`. Nenhum dos
dois usou a porta 8080, e a C1-v3 não foi tocada. Bundles S35/S37 exigidos pelo
servidor: `data/s35p-functional-v1` e `data/s37p-run-v2`.

| Condição | Encaminhamentos observados | Áreas |
| --- | --- | --- |
| C0 (23) | 11 `S34_COMPATIBLE` (score 1), 7 `NOT_RELEVANT`, 5 `ABSTAINED` | revisão 16 (11 S34 + 5 sem score), técnica 0, sem indicação 7 |
| C1-v2 (23) | 9 `NOT_RELEVANT`, 7 `PROCESSING_ERROR`, 6 `INCOMPLETE`, 1 `NEEDS_HUMAN_REVIEW` | revisão 7, técnica 7, sem indicação 9 |

- Visão geral: 23 documentos, 46 avaliações, 11 assessments S34, 23 exibíveis por
  condição, nenhuma revisão registrada.
- 46 detalhes consultados (200). As 34 referências com `evidence_id` (33 C0, 1 C1-v2)
  existem nos detalhes S51 reais correspondentes. Nenhum caminho absoluto ou `data/`
  nas respostas.
- Rejeições reais: `C1-v3`, identidade inválida e parâmetro extra (400), Host
  `localhost` (403), registro de outra condição (404), todos com `no-store`.
- Interface no navegador interno:
  - visão geral e fila com os números acima;
  - justificativa da posição 6 com foco no título;
  - "Ver trecho no documento" abriu o detalhe S51 real com o trecho marcado e o foco
    no texto; "Voltar à lista" devolveu o foco ao acionador;
  - fila C1-v2 com 7/7/9 e scores "não aplicável";
  - ativação por Enter no botão focado;
  - nenhum erro no console e nenhuma expressão de risco ou alerta.
- Antes e depois: 209 arquivos da saída P2 e das fontes byte a byte iguais;
  `data/` com o mesmo número de entradas; `reopen` da P2 com o mesmo manifesto
  `1bdbe092…`.

Não verificado nesta sessão: leitor de tela, contraste medido, aparência do foco
por teclado (`:focus-visible`) e visual em largura móvel da visão A09.

## 11. Limitações e pendências reais

- Encaminhamentos derivados e consultivos; score S34 ordinal e lexical, existente só
  em C0. Na saída real, todos os 11 scores são 1, porque C0 não tem eventos.
- O desempate S34 por `prepared_id` produz uma ordem que não segue a posição no E23
  (ex.: 11, 12, 10, 6…). É a regra S34, explicada na legenda da tabela.
- Cada consulta reabre P2 e as fontes S51 (cerca de 0,8 s na visão geral real).
- Ligação com S50-B: exige um tipo de origem S50-B vinculado a `record_id`,
  `manifest_sha256` e condição, com direitos e finalidade próprios. Fora deste
  incremento.
- Suíte integral pendente (porta 8080); layout automatizado não cobre a visão A09.
- Tabela da fila usa rolagem horizontal em larguras estreitas (região rolante
  rotulada, como as tabelas S51).

## 12. Continuidade para A09-P4

A09-P4 integra a C1-v3 somente depois de artefatos selados. O caminho é uma nova
derivação P2 versionada que reconheça a condição, um novo manifesto fixado pelo
operador e a inclusão da condição em `A09_CONDITIONS` do servidor e no
contrato do frontend. `VALID_PARTIAL` já é suportado pela P1. Nada desta P3 consulta
ou executa a C1-v3.

## 13. Adendo de homologação — 16/11/2026

Checkpoint sem ampliação de escopo. Nenhum defeito funcional comprovado; nenhuma
alteração de código de produção. Acrescentados somente três testes frontend.

**Integridade.** A saída A09-P2 reabre com o manifesto
`1bdbe09258d5e686be0da25bd68a61bfb7b7036a8756207ca55770f3283e3341`. Os 209 arquivos da
saída P2 e das fontes E23/C0/C1-v2 ficaram byte a byte iguais antes e depois de todas
as verificações. Identidades inalteradas: C1-v2 `3e823d85…`, C1 `4ace3c45…`, F
`db2b775a…`, C1-v3 `9eabc416…`, S51 `4155383f…` e software P2 `69bc994d…`, igual ao
registrado no manifesto. Contratos P1, produtores e condições científicas não foram
tocados.

**Suíte Python integral.** Executada em 16/11/2026, das 19:19:43 às 19:47:47, com a porta 8080 livre e sem processo C1-v3 ativo, sem `-x` e com o código de saída do pytest registrado diretamente: `python -m pytest -q -p no:cacheprovider -rfE > log 2>&1; echo $?`. Resultado: **3.267 aprovados, 5 ignorados, 0 falhas, 82 subtestes aprovados, `pytest_exit=0`, 1.682,53 s**. Os ignorados são opt-in ou dependem de artefatos privados ausentes no worktree; os motivos individuais não constam do relatório `-rfE`. Isso encerra a pendência de regressão integral aberta na A09-P1. A dívida técnica do teste S49 de porta fixa continua: ele passou porque a porta estava livre, não porque a dependência foi removida.

**Frontend.** Vitest com todo o frontend: 24 arquivos, **342 testes aprovados,
`vitest_exit=0`**; `tsc`, ESLint e Prettier sem pendências. Os três testes novos de
direitos e cache, em `a09-queue.test.tsx`, usam fixtures autorais. Depois de uma
consulta bem-sucedida, o servidor passa a responder 409 e:

- a fila e a justificativa somem na revalidação seguinte;
- a fila de uma condição já vista não volta do cache: há nova consulta, recusada;
- o trecho S51 aberto pela fila é removido.

Isso comprova a remoção dos dados quando uma **nova consulta** recebe 409. A garantia
vem de `gcTime: 0`, `staleTime: 0`, revalidação ao focar a janela e da limpeza por
família de consulta no `QueryCache`. **Não** comprova revogação instantânea entre
consultas: conteúdo já exibido permanece na tela até a próxima consulta, troca de
condição ou retorno de foco à janela.

**UI/UX real** (navegador interno, saída P2 real, servidor em `127.0.0.1:18766`, Vite
em `127.0.0.1:5173`, porta 8080 não usada):

| Verificação | Resultado observado |
| --- | --- |
| Cobertura | 23 posições, uma vez cada, em C0 e em C1-v2 (desktop e mobile) |
| Teclado | Espaço seleciona a visão; ordem de Tab lógica (distribuição, condição, três filtros, regiões e botões por linha). Enter abre a justificativa (foco no título) e expande a rastreabilidade. Enter em "Ver trecho no documento" abre o detalhe S51 com a menção marcada e foco no texto. "Voltar à lista" devolve o foco ao acionador da evidência e "Fechar justificativa" ao botão da linha. Filtro operado por setas: "Mostrando 7 de 23" |
| Foco visível | Contorno sólido de 2,86 px em todas as paradas (`:focus-visible`); opções de condição com contorno de 3 px no rótulo (`:focus-within`). Contraste do contorno com o painel: 4,19:1 |
| Contraste medido | Fórmula WCAG sobre cores computadas, 18 tipos de texto da visão: todos ≥ 4,5:1. Mínimo 5,54:1 (textos secundários de 10,6–11,5 px); texto de tabela 12,32:1; pílulas 6,11:1 e 6,82:1 |
| Desktop 1366×900 | Sem rolagem horizontal da página; nenhuma das 4 tabelas precisa de rolagem |
| Mobile 375×812 | Sem rolagem horizontal; tabelas viram cartões com rótulos por campo; justificativa e detalhe S51 sem transbordamento; C1-v2 com áreas 7/7/9 e scores "não aplicável" |
| Linguagem e console | Nenhuma expressão de risco calibrado, surto confirmado ou alerta; nenhum erro no console |

**Interpretabilidade.** Confirmado na interface real e nos testes:

- 23 documentos distintos de 46 avaliações;
- filas separadas por condição, sem ranking entre C0 e C1-v2;
- C1-v2 sem score;
- `review.performed=NOT_OBSERVED` em todas as avaliações;
- integração S50-B continua pendente.

Observação não corrigida: o rótulo compacto "S34" na coluna de encaminhamento é
curto; a coluna Motivo o explica por extenso.

**Leitor de tela: `NOT_PERFORMED`.** O Orca está instalado, mas não foi executado,
porque assume fala e teclado de toda a sessão de desktop do usuário. Isso não é
falha funcional. Não se declara conformidade WCAG integral: as medições acima
cobrem contraste, foco, teclado e reorganização, não a experiência com tecnologia
assistiva.

**Pendências.**

- Avaliação com leitor de tela, supervisionada pelo usuário.
- Ligação autenticada com o S50-B.
- Dívida técnica do teste S49 de porta fixa (passa só com a porta 8080 livre).
- A09-P4, que depende de resultados C1-v3 encerrados, selados, canonicamente
  reabríveis e autorizados para nova derivação consultiva versionada.
