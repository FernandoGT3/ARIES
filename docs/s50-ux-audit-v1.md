# UX-01 — Apresentação semântica e experiência inicial de investigação (S50)

Incremento de interface sobre a rota `/s50`, sem novo número de milestone. Atua
somente no frontend (`frontend/`); contratos S50-A
([read-only](s50-a-read-only-presentation-v1.md)), A09
([fechamento](s50-a09-technical-closure.md)) e S50-B
([feedback](s50-b-human-feedback-v1.md)) permanecem inalterados. Desenvolvido na
branch `feat/s50-ux-ui`, a partir de `origin/main` `3868119`, de forma
independente da frente S51-B.

Estado: **IMPLEMENTED / VERIFIED LOCALLY (fixtures autorais)**. Não houve
avaliação de usabilidade com pesquisadores, auditoria WCAG integral nem uso de
bundles reais.

## 1. Problemas confirmados no código (antes)

Defeitos semânticos:

- Contagens ausentes viravam zero: `extraction.mentions/events` ausentes
  exibiam `0`; `rag.agents.*.included/sent/cited` ausentes exibiam `0`
  (`S50Results.tsx`, `?.length ?? 0`).
- `retrieval_consumed` ausente era exibido como "não" (`value ? "sim" : "não"`).
- Classificação mostrava `label ?? decision` cru (`relevant`, `abstained`,
  `classified`); estados (`COMPLETE`, `SKIPPED`, `INVALID_RESPONSE`),
  proveniência (`SIMULATED`) e avaliação (`NOT_PERFORMED`) apareciam como códigos.
- Overview não mostrava a avaliação científica nem a situação A09 já retornada
  por item (`a09.score`, `requires_human_review`).

Defeitos de interface e acessibilidade:

- Classes `.table-scroll` e `.data-table` usadas pela tabela S50 não existiam
  no CSS. Em 390 px a página inteira rolava horizontalmente (`scrollWidth` 630 px
  medido no checkout `main`).
- `.detail-grid` e `.notice` definidos duas vezes no tema; a segunda definição
  sobrescrevia a primeira silenciosamente (mantidos para outras páginas).
- Detalhe inteiro dentro de `aria-live="polite"` (região live excessiva).
- Ao abrir um documento, o detalhe surgia abaixo da dobra e o foco permanecia
  no botão; nenhum sinal visível de abertura, sem ação de retorno à lista.
- Seletor de origem era um `<select>` compacto sem descrição das origens.

Limitações do contrato (não resolvidas na UI, por decisão):

- Não há título, fonte completa ou data no overview; a identificação na lista
  usa apenas `document_id`/`document_version`. A busca local cobre só esses campos.
- `classification.reason_code` não possui vocabulário fechado na projeção; é
  exibido como código.
- Contagens de classificação, revisão e prioridade do lote são derivadas dos
  itens efetivamente retornados; `batch.counts` agrupa apenas `status`.

## 2. Decisões de UX/UI

- Detalhe permanece na mesma página (sem rota, modal ou painel lateral novos),
  com foco programático no título do documento, rolagem até ele (suave, salvo
  `prefers-reduced-motion`), linha marcada com `aria-current` e "Em leitura",
  botão "Voltar à lista" que devolve o foco ao botão "Abrir" exato.
- Troca de origem por grupo de rádio nativo com descrição (`fieldset/legend`);
  continua cancelando consultas, removendo cache `s50` e descartando a seleção.
- Hierarquia do detalhe: identidade/contexto → resultado da análise (resumo A08
  e etapas A05/A06/A08) ao lado da situação consultiva A09 → evidências
  permitidas → RAG e diagnóstico técnico em `<details>` (divulgação progressiva)
  → feedback S50-B inalterado.
- Códigos originais continuam acessíveis: pílula com código opcional, "Detalhes
  técnicos A09", "Identificação técnica do lote" e "Diagnóstico técnico e
  códigos originais" (valores ausentes aparecem como "não retornado").
- Tabela vira lista de cartões ≤ 768 px (rótulos por `data-label`); em
  1024 px usa rótulos compactos de processamento e cabe sem rolagem.
- Nenhuma biblioteca nova; tokens existentes; cor sempre acompanhada de texto e
  ícone.

## 3. Componentes reaproveitados

`PageHeader`, `Panel`, `StatCard`, `EmptyState`, `LoadingState`, `ErrorState`
(`components/ui.tsx`), `CountDistribution` (S41), `A09Consultative` (refinado),
`S50Feedback` (sem alteração), `s50Api`, schemas zod S50 e `createQueryClient`
(invalidação por erro preservada).

## 4. Alterações realizadas

| Arquivo | Responsabilidade |
| --- | --- |
| `frontend/src/services/s50-presentation.ts` (novo) | Camada semântica pura: proveniência, avaliação, acesso, estados de processamento/etapas, erros, classificação, A09 (rótulos movidos de `A09Consultative`), qualificadores, evidências, RAG, campos opcionais, identidade, resumo e filtros locais |
| `frontend/src/features/S50Results.tsx` | Panorama: seletor de conjunto, contexto do lote, indicadores, composição, listagem com busca/filtros locais, foco e retorno |
| `frontend/src/features/S50DocumentView.tsx` (novo) | Leitura documental com hierarquia, foco no título e divulgação progressiva |
| `frontend/src/features/A09Consultative.tsx` | Mesma regra A09, apresentação reorganizada; traduções vindas da camada semântica |
| `frontend/src/components/ui.tsx` | `StatusPill` (texto + ícone + tom; variante compacta e código opcional) |
| `frontend/src/app/Layout.tsx` | Rótulo de navegação "Resultados de lotes" |
| `frontend/src/styles/theme.css` | Estilos UX-01 anexados; contenção da tabela; cartões responsivos |
| `frontend/tests/s50-presentation.test.ts` (novo) | Regras semânticas unitárias |
| `frontend/tests/s50.test.tsx` | Testes S50 atualizados ao novo comportamento e novos cenários |

## 5. Semântica dos estados

| Entrada | Apresentação | Não significa |
| --- | --- | --- |
| `score=null` | "Prioridade não calculada" + motivo A09 | prioridade 0 |
| `score=0` | "Prioridade 0" — sem sinal suportado pela gramática limitada | ausência de resistência |
| `score=1/2` | "Prioridade 1/2", ordinal consultivo | probabilidade ou risco epidemiológico |
| `decision=abstained` / `ABSTAINED` | "Abstenção" (âmbar) | irrelevante |
| `SKIPPED` / `NOT_EXECUTED` | "Não executada" (neutro) | falha operacional |
| `INVALID_RESPONSE`, `OPERATIONAL_ERROR`, `FAILED` | erro (vermelho) com motivo sanitizado | resultado científico negativo |
| `review_status`/`requires_human_review` | indicada / não indicada / não observada | revisão realizada (sempre "não observada") |
| `alert_authorized=false` | "Alertas desabilitados" | — nenhum caminho habilita alerta |
| evento extraído | "Evento candidato · não confirmado" | evento epidemiológico confirmado |
| lista/booleano ausente | "não informado" | zero / "não" |
| código desconhecido | rótulo conservador + código original | qualquer significado presumido |
| `SIMULATED`, `TEST_ONLY/SIMULATED` | "Execução simulada", "Dados de teste · execução simulada" | LIVE ou resultado científico |

## 6. Testes executados

Na worktree, Node v22.17.0, `frontend/`:

- `npm run typecheck` — sem erros.
- `npm run lint` — sem erros.
- `npm run format:check` — conforme.
- `npm run test` — 11 arquivos, 157 testes aprovados (antes do UX-01: 144).
- `npm run build` — concluído.
- Python (`.venv` do checkout principal, `PYTHONPATH` da worktree):
  `pytest tests/test_s50_a.py tests/test_s50_priority.py tests/test_s50_b.py` —
  82 aprovados (backend não modificado).

Cenários cobertos por teste automatizado: relevante, irrelevante, abstenção,
classificação indisponível; etapa concluída, não executada, resposta inválida,
campo ausente; score 0/1/2/null, revisão indicada/não observada, alerta
desabilitado; documento exibível e redigido, `SIMULATED`, avaliação não
realizada; abertura, foco no título, retorno com foco ao botão, troca de origem
com cancelamento e descarte do detalhe, erro de backend sanitizado, carregamento,
busca e filtros locais. Erro operacional (`OPERATIONAL_ERROR`) é coberto no teste
unitário da camada semântica, não em renderização.

## 7. Inspeção visual

Executada no navegador embutido contra um servidor local de fixtures autorais
TEST_ONLY (scratchpad, fora do repositório) via proxy Vite, comparando o
checkout `main` (antes) e a worktree (depois). Verificações por geometria do DOM:

| Largura | Antes (`main`) | Depois |
| --- | --- | --- |
| 1440 px | — | sem overflow global; tabela sem rolagem |
| 1024 px | — | sem overflow global; tabela cabe (701 px) |
| 768 px | — | sem overflow; tabela em cartões |
| 390 px | overflow global (`scrollWidth` 630) | sem overflow (`scrollWidth` 390); foco no título após abrir |

A inspeção encontrou e corrigiu: quebra de rótulos de estado caractere a
caractere em 1024 px e `caption` acessível escapando do contêiner de rolagem.
As capturas do painel ficaram limitadas a ~800 px de largura; 1440/1024 foram
avaliadas por geometria e capturas parciais. Zoom de texto 200%, leitor de tela
e contraste formal dos novos pares de cor **não** foram verificados.

## 8. Pendências

- Inspeção humana em bundles reais `FUNCTIONAL_BATCH`/`PROSPECTIVE_BATCH`
  (runbook S50) e nas larguras acima; avaliação com pesquisadores.
- Contraste medido dos novos pares (`status-*`, `interpretation-note`), zoom 200%
  e leitor de tela.
- Feedback S50-B mantém a apresentação anterior (formulário sem estilo próprio,
  decisões como códigos) — fora do escopo do UX-01.
- Tradução de `reason_code` da classificação depende de vocabulário estável.

## 9. Próximos incrementos (UX-02, proposta)

- Exploração de evidências: ligação entre trecho, menção/evento e referências
  A09, com navegação por teclado entre evidências.
- Apresentação de RAG por agente (incluído/enviado/citado) como tabela legível.
- Experiência do feedback S50-B (formulário, histórico, estados de envio).
- Persistência de filtros na URL e ordenação local explícita.
