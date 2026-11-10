# UX-05 — Consolidação da experiência do Portal ARIES

Incremento transversal de frontend, sem novo número de milestone. Consolida o
portal histórico (S35/S37 via S38) e a área S50 (UX-01 a UX-04) numa única
experiência. Contratos S38, S50-A e S50-B, backend, agentes, A09, RAG, direitos
e guards ficam inalterados.

Estado: **IMPLEMENTED / VERIFIED LOCALLY (fixtures autorais)**. Não houve
avaliação com pesquisadores nem auditoria WCAG integral.

## 1. Objetivo e escopo

Fazer o portal se comportar como um sistema só. O pesquisador deve saber
onde está e de que origem vêm os dados, navegar entre as duas áreas sem
confundir seus contratos e ler páginas históricas e S50 com a mesma linguagem
visual e semântica. A demonstração acadêmica é preparada a partir das
capacidades reais.

## 2. Inventário das rotas

| Rota | Contrato | Finalidade |
| --- | --- | --- |
| `/` | S38 (S35 ou S37) | Panorama da origem consultada |
| `/documents` | S38 | Lista com busca e filtros locais |
| `/documents/:identity` | S38 | Detalhe, etapas, evidências revalidadas |
| `/evidence` | S38 | Exploração por lotes explícitos |
| `/triage` | S38 | Fila consultiva na ordem de origem |
| `/runs` | S38 | Proveniência do bundle consultado |
| `/s50` | S50-A + S50-B | Lotes persistidos, leitura documental, revisão |
| `/experiments` | — | Indisponível por decisão de escopo |
| `/settings` | — | Informações da aplicação |
| `*` | — | Página não encontrada |

## 3. Diagnóstico transversal (Fase 0, antes de qualquer mudança)

Método:
- leitura de `App`, `Layout`, `context`, das páginas históricas, das páginas
  S50, dos componentes compartilhados, de `theme.css` e dos testes;
- baseline no navegador embutido com servidor autoral TEST_ONLY no scratchpad,
  que imita S38, S50-A e S50-B com os formatos das fixtures de teste
  (`frontend/tests/fixtures.ts`), em 1440/1024/768/390/320 px;
- medidas do DOM em todas as rotas.

O baseline não registrou overflow horizontal global. Essa medida, porém,
comparava `innerWidth` com `scrollWidth`, comparação que a emulação móvel
mascara (seção 9); a remedição correta foi feita no estado final, na revisão
pré-commit (seção 16). Os problemas priorizados são de arquitetura da
informação, consistência semântica e legibilidade.

### Matriz de problemas

| # | Página/componente | Problema e evidência | Impacto | Grav. | Solução | Esforço |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `Layout` (sidebar) | Lista plana “EXPLORAR” mistura a consulta S38 e a área S50 (“Resultados de lotes”) sem indicar contratos distintos | O pesquisador pode supor que S50 e S35/S37 são o mesmo conjunto | P1 | Grupos com rótulo de área e contrato | Baixo |
| 2 | `Layout` (seletor de origem) | O seletor S35/S37 aparece em `/experiments`, `/settings` e na 404 (`source-kind` presente nas três) | Sugere um controle global que não afeta essas páginas | P1 | Seletor só nas rotas S38 | Baixo |
| 3 | `Layout` (breadcrumb) | “Workspace › Página” é uma hierarquia fictícia; o detalhe aparece como “Documentos” | Não orienta, nem identifica o documento aberto | P2 | Contexto real: área › página › documento | Baixo |
| 4 | `Layout` (mobile) | Abaixo de 600 px a barra superior mostra só o menu e “Consulta local”; o nome da página desaparece | No celular não se sabe onde se está | P1 | Nome da página e da área na barra móvel | Baixo |
| 5 | `Layout` (título da aba) | O detalhe histórico fica “Documentos · ARIES”; a 404 fica “Página · ARIES” | Abas e histórico do navegador ficam ambíguos | P2 | Título com o documento e com “Página não encontrada” | Baixo |
| 6 | `Layout` (rodapé da sidebar) | “Ambiente local · S41-UI” está desatualizado | Informação incorreta sobre a versão | P3 | Texto do protótipo atual | Baixo |
| 7 | `Dashboard` | Título “Uma visão conectada da informação.” é genérico; não diz que a página só cobre a origem S38; a origem aparece duas vezes (seletor + legenda) | Pode parecer panorama de todo o ARIES | P1 | Título e subtítulo com o escopo; ligação explícita à área S50 | Baixo |
| 8 | `DocumentDetail` | O título “Siga o caminho da evidência.” é genérico e a identidade do documento vira texto técnico pequeno; aparecem códigos crus (`PROSPECTIVE_S37`, `explicit`/`not_detected`, `resistance_detection`, estado da prioridade) | Leitura técnica e inconsistente com o S50 | P1 | Identidade como título; reuso das traduções S50 do mesmo vocabulário, com o código em segundo plano | Médio |
| 9 | `Triage` | Códigos crus no cartão (`RESISTANCE_MENTION_ONLY`, `SUPPORTED_EXTRACTION · SUMMARIZED`, badge `alert_authorized=false`); não distingue esta fila da revisão S50-B | Difícil de interpretar; risco de confundir com revisão registrada | P1 | Rótulos traduzidos + código; nota sobre a revisão S50-B | Baixo |
| 10 | `Runs` | Origem, modo e avaliação aparecem como códigos (`PROSPECTIVE_S37`, `EXISTING_RESULTS_CONSOLIDATION`, `NOT_PERFORMED`) | Proveniência pouco legível | P2 | Rótulos traduzidos com código e hash em segundo plano | Baixo |
| 11 | `Unavailable` (Experimentos) | O texto cita “O S39-UI estabelece…”, que está desatualizado | Informação incorreta | P2 | Texto real sobre C0/C1 sem dados fictícios | Baixo |
| 12 | `Settings` | “S39-UI · fundação v1”; omite S50-A/S50-B, proxy de feedback e token em memória | Informação incompleta e desatualizada | P2 | Inventário real de contratos e limites | Baixo |
| 13 | `S50DocumentView` | Após UX-01–04 o detalhe ficou longo (identidade, análise, A09, achados, evidências, RAG, diagnóstico, revisão) e não tem índice | Difícil chegar à revisão ou ao RAG | P1 | Índice de seções com âncoras reais e foco | Médio |
| 14 | `theme.css` | Textos de 0,6–0,68 rem (≈9,6–10,9 px) em badges, notas, cabeçalhos de tabela, rodapé e tags: 5 a 22 elementos abaixo de 11,5 px por rota | Legibilidade, sobretudo com texto ampliado | P2 | Piso de 0,72 rem (`--text-xs`) nos textos de conteúdo | Baixo |
| 15 | `theme.css` | `.detail-grid` e `.notice` definidos duas vezes; a primeira definição é parcialmente sobrescrita | Regressões silenciosas ao editar | P3 | Uma definição por seletor, preservando o resultado efetivo | Baixo |

### Itens que permanecem intactos

Guards same-origin e do proxy de feedback; limpeza e cancelamento ao trocar a
origem; validação zod; revalidação de evidências S38; carregamento explícito
em `/evidence`; ordem da fila; direitos e redação; toda a lógica UX-01 a UX-04
(semântica, vínculos, RAG, idempotência S50-B).

### Priorização e plano

- **UX-05A:** P1 de navegação (problemas 1, 2, 4, 13) e P2 de contexto (3, 5).
  Arquivos: `Layout.tsx` e `S50DocumentView.tsx` (as âncoras ficaram em
  contêineres próprios; `ui.tsx` não precisou mudar).
- **UX-05B:** legibilidade e CSS (14, 15) em `theme.css`.
- **UX-05C:** páginas (7–12) em `Dashboard`, `DocumentDetail`, `Triage`,
  `Runs`, `Unavailable`, reutilizando traduções de `s50-presentation.ts`
  apenas onde o vocabulário é o mesmo contrato de extração/A09.
- **UX-05D:** testes de navegação, origem, títulos e índice; validação
  responsiva.
- **UX-05E:** roteiro demonstrativo (seção 12).

## 4. Decisões de arquitetura da informação

- **Três áreas com rótulo e contrato visíveis.** Consulta documental (S35/S37
  via S38) agrupa Visão geral, Documentos, Evidências, Triagem e Execuções.
  Resultados persistidos (S50) contém “Lotes e revisão”. Plataforma reúne
  Experimentos e Configurações. Contagens e identidades nunca se somam entre
  áreas, e a interface não cria links entre contratos.
- **Origem só onde há consulta S38.** O seletor “Origem dos resultados” aparece
  apenas nas cinco páginas documentais e explica que os lotes S50 têm origem
  própria. A lógica de troca (cancelar consultas, limpar o cache, remontar e
  voltar à Visão geral) ficou intocada.
- **Localização real em vez de breadcrumb fictício.** O topo mostra área ›
  página e, no detalhe histórico, área › Documentos (link) › identificador. No
  mobile, a área é ocultada mas a página continua visível. O título da aba
  segue o mesmo padrão (`<id> · Documento · ARIES`, `Página não encontrada ·
  ARIES`).
- **Índice de seções no detalhe S50.** Navegação fixa no topo com âncoras reais
  (Documento, Análise e A09, Achados, Evidências, Contexto RAG, Diagnóstico,
  Revisão). “Revisão” só aparece quando o documento não está redigido. O clique
  leva o foco ao título da seção, sem rastrear a rolagem.

## 5. Modificações da navegação (UX-05A)

| Arquivo | Mudança |
| --- | --- |
| `frontend/src/app/Layout.tsx` | `navigationGroups` e `locate()`; grupos com `role="group"`; localização real; seletor condicionado à área; títulos de aba; rodapé atualizado |
| `frontend/src/app/App.tsx` | Detalhe, Triagem, Execuções e (no fechamento) Evidências carregados sob demanda (chunk principal 514,9 → 469,8 kB, sem o aviso de 500 kB); as cinco páginas sob demanda (inclusive S50) têm estado de carregamento e fronteira de falha própria |
| `frontend/src/features/S50DocumentView.tsx` | `SectionIndex` e âncoras nos blocos existentes |

## 6. Consolidação visual (UX-05B)

- **Piso de legibilidade:** os textos de conteúdo abaixo de 0,72 rem (badges,
  eyebrows, notas de indicadores, cabeçalhos de tabela, rodapés, tags de
  agente, contagens, rótulos da matriz RAG, sinalizadores do explorador)
  passaram a `--text-xs`. Na revisão pré-commit o piso passou a valer também
  na barra lateral (rótulos de grupo, contrato e subtítulo da marca) e no
  identificador da localização. Medido no navegador: de 5–22 elementos abaixo
  de 11,5 px por rota para **zero** em todas as rotas, no conteúdo e na barra
  lateral. Ficam abaixo do piso apenas códigos técnicos monoespaçados (0,68–0,7
  rem em diagnósticos e JSON bruto; `.identifier` relativo, 0,92 em).
- **CSS:** removidas a primeira definição de `.detail-grid` (totalmente
  sobrescrita) e a primeira de `.notice`, cujo único efeito restante
  (`margin-top`) foi movido para a definição efetiva. O resultado visual se
  mantém.
- **Novos padrões:** `.nav-group`/`.nav-contract`, localização em lista
  ordenada, barra de origem como cartão com ajuda, `.section-index` (fixa no
  topo, rolagem horizontal local) e `.inline-code` para códigos auditáveis ao
  lado de rótulos legíveis.
- Nada foi reescrito por estética; tokens e identidade foram mantidos (sem tema
  escuro).

## 7. Harmonização das páginas (UX-05C)

- **Visão geral:** título “Panorama da origem consultada”; o subtítulo nomeia
  a origem e diz que os lotes S50 não entram nos números, com link para eles.
- **Detalhe histórico:** o identificador vira o título (h1); badges legíveis
  (origem, versão, publicação declarada); tipo de evento, negação e incerteza
  traduzidos pelas mesmas funções do S50 (mesmo vocabulário do contrato de
  extração), com o código ao lado; estado e motivo da prioridade traduzidos
  pelos rótulos A09.
- **Triagem:** a justificativa traduzida vem com o código; estados de extração
  e resumo aparecem como rótulos; “Alertas desabilitados” ocupa o lugar do
  badge técnico (o código `alert_authorized=false` fica nas referências);
  uma nota distingue esta fila da revisão registrada S50-B.
- **Execuções:** origem, modo e avaliação científica aparecem traduzidos com o
  código original; o hash fica em fonte monoespaçada com quebra.
- **Experimentos:** texto atualizado e acesso às duas áreas reais; nenhum
  gráfico ou resultado C0/C1/E23.
- **Configurações:** inventário real dos contratos (S38, S50-A, S50-B) e dos
  limites (token só em memória, sem persistência no navegador, sem login
  institucional).
- Documentos, Evidências e a área S50 mantêm o comportamento; mudaram só pelos
  padrões globais.

## 8. Acessibilidade (UX-05D)

Grupos de navegação com nome acessível; `aria-current="page"` na página e no
item da localização; seletor de origem com `aria-describedby`; índice S50 como
`nav` nomeado, com foco no título de destino (no diagnóstico, que não tem
título, no próprio `<summary>`, que continua na ordem de Tab); menu modal Radix preservado
(Escape e retorno de foco cobertos pelos testes existentes); `aria-hidden` nos
ícones decorativos do layout. Não há declaração de conformidade WCAG integral.

## 9. Responsividade e reflow

**Método.** Overflow global é `document.documentElement.scrollWidth` maior que
`clientWidth`. Não se usa `innerWidth`: na emulação móvel o Chrome alarga a
viewport de layout até caber o que transborda, e `innerWidth` acompanha
`scrollWidth` (seção 16). Rolagem horizontal dentro de um contêiner próprio
também é contada, exceto no índice de seções S50, uma faixa de atalhos.

**Verificação automatizada em navegador real.** `npm run test:layout`
(seção 17) abre o Google Chrome instalado, em modo headless, sobre um Vite
próprio com respostas autorais TEST_ONLY validadas pelos contratos. Cobre 11
rotas (inclusive o detalhe S50 aberto e a 404), as larguras 1440, 1024, 768,
640, 390 e 320 px e o texto a 100% e a 200%. O texto ampliado usa a
preferência de fonte do navegador (`Page.setFontSizes`), o mesmo mecanismo do
usuário.

**Resultado no estado final:** as 132 combinações ficam sem overflow global e
sem rolagem horizontal local fora do índice S50.

| Texto | 320 px | 390 px | 640 px | 768 px | 1024 px | 1440 px |
| --- | --- | --- | --- | --- | --- | --- |
| 100% | sem overflow | sem overflow | sem overflow | sem overflow | sem overflow | sem overflow |
| 200% | sem overflow | sem overflow | sem overflow | sem overflow | sem overflow | sem overflow |

**Zoom nativo e reflow em 320 px CSS.** Para o layout, o zoom nativo de 200%
numa janela de 1280 px equivale a uma viewport de 640 px CSS, e o de 400% a
320 px CSS (referência de reflow). Essas larguras estão na matriz. O
atalho de zoom do navegador em si não foi acionado: a ferramenta disponível
não o permite. A equivalência vale para o layout e as media queries; não
substitui a verificação manual do zoom.

## 10. Comparação antes/depois

Mesmo servidor autoral, mesmos dados, mesmos viewports.

| Dimensão | Antes | Depois | Evidência |
| --- | --- | --- | --- |
| Navegação | Lista plana “EXPLORAR”; S50 como “Resultados de lotes” ao lado das páginas S38 | Três áreas com rótulo e contrato (S35/S37, S50, Plataforma) | Teste de grupos; captura 1440 px |
| Origem | Seletor S35/S37 em todas as rotas, inclusive 404 | Só nas cinco rotas S38, com ajuda contextual | Teste parametrizado em 10 rotas; medição no DOM |
| Localização | “Workspace › Documentos” no detalhe; oculta no mobile | “Consulta documental · S35/S37 › Documentos › s37-004”; página visível no mobile | Teste de localização; captura 390 px |
| Título da aba | “Documentos · ARIES” no detalhe; “Página · ARIES” na 404 | `<id> · Documento · ARIES`; “Página não encontrada · ARIES” | Testes |
| Hierarquia | Dashboard “Uma visão conectada da informação.”; detalhe “Siga o caminho da evidência.” | Títulos com escopo e identidade | Testes de heading; capturas |
| Legibilidade | 5–22 textos < 11,5 px por rota | 0 em todas as rotas | Medição no DOM |
| Semântica | Códigos crus na Triagem, no detalhe e em Execuções | Rótulos legíveis com código auditável | Testes de tradução com código |
| Leitura S50 | Detalhe longo sem índice | Índice fixo com 6–7 âncoras reais e foco; o título de destino fica 34–38 px abaixo do índice (77 px com texto a 200%) | Teste de âncoras e foco; medição no navegador em 1440 e 390 px |
| Reflow | Medida mascarada pela emulação (seção 9) | Sem overflow global nem rolagem local indevida em 11 rotas × 6 larguras × texto 100%/200% | `npm run test:layout` em navegador real; testes de regras CSS |
| Desempenho | Chunk principal 514,9 kB com aviso | 469,8 kB, sem aviso | Saída do `npm run build` |

As capturas do baseline e do resultado ficaram na área de inspeção da sessão,
fora do repositório. O painel do navegador estava oculto, o que limita parte das
capturas; as afirmações acima se apoiam também nas medidas do DOM.

## 11. Testes

`npm run typecheck`, `lint`, `format:check` e `build` sem erros. No estado
final, `npm run test` aprova 21 arquivos e **291 testes** (255 anteriores e 36
novos), e `npm run test:layout` aprova as 132 combinações em navegador real
(seção 17). Dos novos, 23 estão em `tests/portal-ux05.test.tsx`, 2 em
`tests/portal-ux05-lazy.test.tsx`, 6 em `tests/portal-ux05-closure.test.tsx`
e 5 em `tests/layout-fixtures.test.ts`. Os novos cobrem:
- navegação: grupos, página ativa e `locate()`, inclusive URI malformada;
- seletor de origem em 10 rotas;
- localização e títulos de aba;
- índice S50: âncoras existentes, foco e omissão sob redação;
- páginas: Visão geral, Execuções, qualificadores do detalhe, Configurações e
  Experimentos;
- reflow: regras CSS que impedem os overflows da seção 16 (o jsdom não calcula
  layout; a medição fica no procedimento da seção 9);
- páginas sob demanda: falha de importação contida com navegação preservada e
  foco em `main` ao entrar em Triagem.

Os testes de reflow e da fronteira de falha falham quando a correção é
removida (verificação por mutação).

Python com o `.venv` do checkout principal e o `PYTHONPATH` da worktree:
`tests/test_s38_p.py`, `test_s50_a.py`, `test_s50_priority.py` e
`test_s50_b.py`, com 112 aprovados. Não há diff em `demo/`, `src/`,
`extensions/` nem `experimental/`.

Nenhum teste anterior foi alterado. Os de Triagem que verificam
`TEST_REVIEW_REASON` e `alert_authorized=false` continuam passando porque os
códigos permanecem no DOM. A jornada histórica (Visão geral → Documentos →
Detalhe → Evidências → voltar → trocar a origem) foi percorrida no navegador.

## 12. Roteiro de demonstração (TCC II)

Pré-requisitos e inicialização ficam nos documentos existentes:
[runbook S50-A/A09](s50-a09-local-demo-runbook.md) (bundles autorizados,
servidor S38 com as duas origens e os dois lotes) e
[S50-B](s50-b-human-feedback-v1.md#inicialização-explícita) (servidor de
feedback, `ARIES_FEEDBACK_TARGET`, token provisionado fora do repositório).

| # | Passo | Rota e contrato | O que mostrar | Limite a declarar |
| --- | --- | --- | --- | --- |
| 1 | Visão do ARIES | `/` · S37 | Áreas da navegação; panorama da origem; seletor | Números só desta origem |
| 2 | Consulta documental | `/documents` → detalhe · S37 | Busca local, identidade, etapas | Rótulos experimentais |
| 3 | Classificação e análise | detalhe · S37 | Classificação, resumo extrativo, prioridade | Sem avaliação científica |
| 4 | Evidências históricas | `/evidence` · S37 | Lote explícito, trecho revalidado | Carregamento limitado |
| 5 | Mudança de área | `/s50` · S50-A | O seletor some; os lotes têm origem própria | **Não** é continuação da mesma execução S37 |
| 6 | Menções e eventos | detalhe S50 → Achados | Eventos candidatos, qualificadores | Candidato ≠ evento confirmado |
| 7 | Evidências S50 | Evidências | Navegação achado ↔ evidência | Só vínculos explícitos |
| 8 | Contexto RAG | Contexto RAG | Matriz por agente, inspetor | Recuperado ≠ influente |
| 9 | Priorização | Análise e A09 | Score ou ausência, revisão indicada | Score ≠ risco; nulo ≠ 0 |
| 10 | Feedback humano | Revisão · S50-B | Autenticação local, decisão, justificativa, confirmação | Consultivo, não validação |
| 11 | Histórico | Revisão | Linha do tempo, correção como novo evento | Sem edição nem exclusão |
| 12 | Limitações | Configurações | Contratos, limites, ausência de alertas | Protótipo acadêmico |

**Checklist:**
- Node 22 e `npm ci` em `frontend/`; `.venv` do projeto.
- Bundles autorizados sob `data/` e verificados por reabertura (runbook).
- Servidor S38 com as quatro origens; Vite com `ARIES_API_TARGET`.
- Para a revisão: servidor S50-B e `ARIES_FEEDBACK_TARGET`.
- Token entregue por canal privado; nunca projetado, gravado em vídeo,
  documentado ou digitado em URL.
- Conferir as 9 rotas; a área S50 com um documento exibível e outro redigido.
- Encerrar a autenticação ao terminar; Ctrl+C nos servidores.
- Nada de mocks no caminho operacional: o servidor autoral usado nesta
  inspeção existe só no scratchpad da sessão.

## 13. Limitações

- Inspeção feita com servidor autoral TEST_ONLY, não com bundles reais.
- O índice S50 não destaca a seção visível durante a rolagem (não rastreia a
  rolagem, por decisão de simplicidade).
- A falha de carregamento de uma página sob demanda foi verificada por teste
  (importação rejeitada), não por indisponibilidade real do servidor.
- A auditoria de acessibilidade (seção 17) usa a árvore de acessibilidade e
  o foco do Chrome; não substitui leitor de tela nem avaliação WCAG integral.
- O atalho de zoom nativo não foi acionado; ver seção 9.

## 14. Validações externas pendentes

Dependem de pessoas, dados ou ferramentas que não estavam disponíveis, e não
foram realizadas:
- ensaio do roteiro com os bundles reais autorizados;
- uso com leitor de tela (NVDA, Orca ou VoiceOver) por quem saiba operá-lo;
- zoom nativo do navegador acionado manualmente a 200% e 400%;
- avaliação de usabilidade com pesquisadores, com protocolo próprio.

Não há pendência de implementação de interface conhecida dentro do escopo.

## 15. Recomendações futuras

- Teste moderado com 3–5 pesquisadores usando o roteiro da seção 12, medindo a
  conclusão das tarefas e as dúvidas sobre origem e escopo.
- Revisão da área Documentos/Evidências para alinhá-la ao explorador S50
  (lista + inspetor), mantendo o carregamento explícito.
- Destaque opcional da seção ativa no índice S50, se o teste indicar
  necessidade.

## 16. Revisão final de qualidade (pré-commit)

Revisão direcionada antes do commit, sem ampliar o escopo. Ela partiu de uma
largura de 461 px observada na emulação de 390 px com texto a 200%.

**O que era a medida.** Em `/s50`, com o lote aberto: `clientWidth` = 390,
`scrollWidth` = 461 e `innerWidth` = 461, com a viewport visual em 390. Não era
artefato: o conteúdo transbordava 71 px, e a emulação móvel alargou a viewport
de layout para acomodá-lo. O responsável era “Desabilitados” no resumo do lote.
A mesma medida (`innerWidth` contra `scrollWidth`) escondia outro defeito, já
com texto a 100%: com o detalhe S50 aberto em 390 px, a página chegava a 689
px por causa do índice de seções do UX-05.

| # | Defeito encontrado | Origem | Correção | Regressão |
| --- | --- | --- | --- | --- |
| 1 | O índice S50 (rótulos `nowrap`) define o min-content da coluna implícita de `.s50-detail`: página de 689 px em 390 px, texto a 100% | UX-05 | `grid-template-columns: minmax(0, 1fr)`; o índice rola na própria faixa | Teste das regras CSS e da estrutura; medição |
| 2 | “Desabilitados” no resumo do lote: 461 px em 390 px com texto a 200% | UX-01 | Colunas de `.batch-facts` em `rem` (`auto-fit`, 8 rem) | Medição |
| 3 | A tabela de observações RAG impõe cerca de 657 px ao inspetor: overflow até em 1440 px com texto a 200% | UX-03 | Trilha `minmax(0, 1fr)` em `.rag-inspector`; a rolagem local de `.inspector-relations` foi depois substituída por cartões (seção 17) | Teste das regras CSS; medição |
| 4 | A tag do agente ultrapassa o cartão (11 px em 1440 px, texto a 100%) e a página (1024 px, texto a 200%) | UX-01 | `flex-wrap: wrap` no cabeçalho de `.stage-card` | Teste das regras CSS |
| 5 | Faixa de etapas do detalhe histórico com 5 colunas fixas: o badge sai da página em 640–768 px com texto a 200%, agravado pelo piso de 0,72 rem | S39-UI + UX-05 | Colunas `auto-fit` de 6 rem; a 100% continuam 5 colunas em todas as larguras | Teste das regras CSS; medição |
| 6 | Rótulos de grupo `nowrap`: “S35/S37” ultrapassa a barra lateral em 7 px (900–1200 px) e cria rolagem horizontal | UX-05 | O contrato fica sob o rótulo; o espaço entre grupos cai de 16 para 12 px, e a barra continua sem rolagem a 900 px de altura | Medição |
| 7 | Abaixo do piso declarado: rótulos de grupo (10,9 px), subtítulo da marca (9,9 px) e identificador da localização (10,6 px) | UX-05 | `--text-xs`; identificador com `font-size: inherit` | Medição |
| 8 | Sem fronteira de erro: uma falha ao carregar o código de Detalhe, Triagem ou Execuções desmontaria todo o portal, inclusive a navegação | UX-05 (carregamento sob demanda) | `PageBoundary` nas quatro páginas sob demanda: mensagem própria, botão de recarregar, navegação preservada e reinício ao mudar de rota | Teste com importação rejeitada; mutação confirma a falha sem a fronteira |
| 9 | O link “Diagnóstico” do índice focava o contêiner `div` | UX-05 | Foco no `<summary>`, sem `tabindex`, que continua na ordem de Tab | Teste |

**Verificado sem defeito:**
- carregamento direto e por navegação de `/documents/:id`, `/triage` e
  `/runs`, com estado de carregamento, foco em `main` e título da aba;
- âncoras do índice S50: foco no título e nenhuma sobreposição do índice
  fixo. O título fica 34–38 px abaixo dele, ou 77 px com texto a 200%. O
  `scroll-margin-top` de 4 rem acompanha a fonte;
- contraste do texto pequeno: ≥ 5,14:1 no conteúdo e ≥ 7:1 na barra lateral;
- entrelinha de 1,5–1,55.

**Piso de 0,72 rem.** São 11,52 px, peso 600–650, usados só em texto auxiliar:
sobretítulos, badges, cabeçalhos de tabela, notas e tags. O texto de leitura
usa `--text-sm` ou maior. O piso foi mantido. Subir para 0,75 rem afetaria
componentes densos sem necessidade demonstrada.

**Errata.** Os documentos [UX-02](s50-ux-02-v1.md), [UX-03](s50-ux-03-v1.md)
e [UX-04](s50-ux-04-v1.md) afirmavam ausência de overflow com texto a 200%.
Essas afirmações usavam a mesma medida mascarada e receberam nota de
correção. O estado correto está na seção 9.

**Escopo.** O diff contra a base `dc5f836` se limita a `frontend/src`, aos
testes do frontend, à documentação e ao CHANGELOG. Não mudam contratos
(`services/contracts`), guards (`frontend/dev`) nem backend (`demo/`, `src/`,
`extensions/`, `experimental/`). O trabalho S51 publicado em paralelo em
`main` (`56baa22`) não tem arquivos em comum com este incremento.

## 17. Fechamento (reflow, páginas históricas, inspeção e acessibilidade)

Etapa final do UX-05, sem novo milestone. Corrige o que a seção 16 deixou como
limitação e revisa as páginas históricas.

### Causas e correções

| # | Problema | Causa | Correção |
| --- | --- | --- | --- |
| 1 | A preferência de fonte do navegador era ignorada | `:root { font-size: 16px }` em unidade absoluta | `font-size: 100%` (16 px no padrão) |
| 2 | Com fonte ampliada, o layout de desktop (barra lateral, várias colunas) continuava com texto dobrado; a barra lateral rolava na horizontal | Media queries em `px` não reagem à fonte | Media queries em `em` (75em = 1200 px no padrão); as consultas `matchMedia` acompanham |
| 3 | No mobile com texto ampliado, o espaçamento aninhado consumia mais da metade da largura | Tokens `--space-*` em `rem` dobram com a fonte e se somam | Até 37,5em, tokens em `px` com os mesmos valores do padrão |
| 4 | Filtros do explorador S50 com a largura do conteúdo | Coluna flexível de várias linhas: cada item fica com a largura natural | Coluna de uma linha no mobile |
| 5 | Filtros RAG e campo de autenticação S50-B mais largos que a coluna | `select` e `input` têm largura intrínseca | Controles com `min-width: 0` e `max-width: 100%`; trilha `minmax(0, 1fr)` no campo |
| 6 | Tag de agente, estados e botões de evidência fora do cartão | `nowrap` e `flex-shrink: 0` | Quebra permitida apenas quando não cabe |
| 7 | Painel “Classificação” do detalhe histórico estreito de 601 a 900 px | Regra base posterior anulava a de 900 px desde o S39-UI | Regra de coluna única efetiva até 56,25em |
| 8 | Títulos de página em 320 px com texto ampliado | Palavra mais larga que a coluna num cabeçalho em coluna | `overflow-wrap: anywhere` no `h1` |
| 9 | Tabela de Documentos escondia Processamento e Prioridade sob rolagem no mobile | Tabela sem adaptação | Consulta de contêiner: abaixo de 40rem as linhas viram cartões com rótulos |
| 10 | Tabela “Da fonte ao resultado” cortada em 1024 px | Mesma causa, painel estreito | Cartões abaixo de 26rem, três estados por linha |
| 11 | Tabela de observações RAG rolava na horizontal | Rolagem usada como solução | Cartões por consulta de contêiner, sem rolagem |
| 12 | Lista de evidências S50 rolava na horizontal | Trilha implícita do grid e cabeçalho sem quebra | `minmax(0, 1fr)` e quebra no cabeçalho do item |
| 13 | Seletores de Documentos truncados com fonte ampliada | `max-width: 215px` | `13.5rem`; demais larguras de texto e layout em `rem`, com o mesmo valor a 100% |

As capturas a 200% mostraram que `captureBeyondViewport` repinta sem a
preferência de fonte; as capturas passaram a usar a altura da página como
viewport. A medição já confirmava a fonte de 32 px antes de medir.

### Páginas históricas

`/documents` e `/evidence` foram comparadas com os padrões dos UX-01–04:
- **Filtros** de Evidências e Triagem em painel compacto (`.filter-panel`),
  como Documentos e a lista S50; rótulos pequenos, controles de 40 px e peso
  normal no valor selecionado.
- **Cartões de trecho** com cabeçalho (etapa, categoria, documento), trecho
  literal e rodapé (coordenada, códigos e ação). A altura caiu cerca de 40%.
- **Rótulos legíveis com o código ao lado:** etapa e categoria (vocabulário de
  extração do S50), `· SUCCEEDED` literal trocado por “etapa concluída”,
  opções de filtro traduzidas com o código como valor.
- **Inspetor** (`EvidenceView`, compartilhado com o detalhe): campo,
  origem, etapa, qualificadores de negação/incerteza, identificador da
  preparação e vínculo com a prioridade traduzidos, com os códigos visíveis.
- **Detalhe histórico:** categoria das menções e estado da extração
  traduzidos (`StateValue` agora compartilhado com a Triagem).
- **Execuções:** distribuições com rótulo e código (`CountDistribution`
  aceita `code`); nota separada do painel seguinte.
- Evidências passou a carregar sob demanda, como as demais páginas que usam
  o vocabulário S50. O chunk principal caiu para 469,8 kB.

Os componentes S50 não foram copiados: as páginas históricas mantêm a própria
estrutura e contratos S38.

### Inspeção visual

Capturas de página inteira, em resolução real, de todas as rotas nas seis
larguras e nos dois tamanhos de texto (264 capturas), além das jornadas com
interação: Evidências com trechos carregados e inspetor aberto, e revisão
S50-B completa. Avaliados equilíbrio, tipografia, espaçamento, alinhamento,
consistência e clareza das ações; os problemas encontrados estão na tabela e
na lista acima. As capturas ficaram fora do repositório.

### Acessibilidade e jornadas

Auditoria técnica no Chrome em todas as rotas, com o detalhe S50 aberto e
Evidências carregada: um `h1` por página, sem salto de nível, sem `id`
duplicado, todo campo com rótulo, `main` único e `nav` nomeados. Todas as
paradas de Tab têm nome acessível e indicador de foco visível. Depois de
mudar de rota, o foco vai para `main`, e o Tab segue pelo conteúdo. Jornadas
percorridas em navegador real: consulta histórica (Visão geral, Documentos,
detalhe, Evidências com trechos e inspetor) e S50 (lote, detalhe, achados,
evidências, RAG e revisão S50-B: autenticação, decisão, justificativa,
registro e histórico, com foco em “Registro confirmado”). Regras científicas e
transacionais não mudaram.

### Regressões

- `npm run test:layout` (`frontend/tests/layout/layout-check.ts`): navegador
  real, 132 combinações; falha com overflow global ou rolagem horizontal
  local fora do índice S50. Opt-in porque exige o Chrome; não usa rede nem
  dados reais. `--shots <dir>` grava as capturas.
- `tests/layout/fixture-api.json`: respostas autorais gravadas uma vez a
  partir do servidor TEST_ONLY de inspeção; `tests/layout-fixtures.test.ts`
  as valida pelos esquemas S38 e S50-A.
- `tests/portal-ux05-closure.test.tsx`: rótulos e códigos das páginas
  históricas, preparação das tabelas para cartões e inspetor traduzido.
- Os testes de regras CSS da seção 16 continuam como apoio. O comportamento
  de layout é provado pela medição em navegador.

Resultado: 21 arquivos e 291 testes no frontend; typecheck, lint, formatação
e build sem erros; `test:layout` com 132 combinações aprovadas; Python S38/S50
com 112 aprovados; verificação de links sem problemas.

### Escopo do fechamento

Além de `frontend/src`, dos testes e da documentação, o fechamento acrescenta
o script `test:layout` em `frontend/package.json`, sem dependência nova. Não
mudam contratos, guards, backend, autenticação, idempotência, direitos nem a
frente S51.
