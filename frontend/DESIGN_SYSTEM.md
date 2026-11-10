# Design system ARIES — fundação v1

Tema claro, científico e consultivo. Verde-petróleo identifica a aplicação;
neutros organizam conteúdo, âmbar indica restrição e vermelho falha operacional.
Nenhuma cor, score ou rótulo representa confirmação epidemiológica.

## Tokens e hierarquia

Fonte única: [theme.css](src/styles/theme.css). Tailwind 4 expõe cores/fontes
semânticas via `@theme`; padrões de componentes usam variáveis CSS, sem biblioteca
de temas adicional. Fonte de sistema Segoe UI/Helvetica Neue/Arial, sem rede;
monoespaçada apenas em hashes, IDs e códigos de origem.

| Família   | Convenção                                                                                       |
| --------- | ----------------------------------------------------------------------------------------------- |
| Cores     | ink, muted, teal, surface, canvas, line; teal-soft/hover, warning/error/info e variantes suaves |
| Espaços   | space-1…10: 4, 8, 12, 16, 20, 24, 32, 40 px                                                     |
| Raios     | sm 6,4 px; md 12 px; lg 16 px                                                                   |
| Elevação  | shadow-panel discreta; shadow-dialog para navegação modal                                       |
| Tipo      | xs metadados, sm corpo compacto, base corpo, lg seção, title fluido 25,6–34,4 px                |
| Layout    | sidebar-width 238/210 px; content-max 1440 px; transições em 1200, 900 e 600 px                 |
| Movimento | motion-fast 140 ms; loading 1,3 s; reduced-motion desativa animação/transição                   |

Não usar cores arbitrárias para novos significados. Contraste de texto deve ser
reavaliado ao alterar tokens; foco usa contorno azul de 3 px com offset. Texto
sempre acompanha cor. Tema escuro não implementado; não oferecer seletor parcial.

## Componentes com consumidores

S40 acrescenta filtros nativos compartilhados, cards de evidência, painel literal,
paginação explícita e detalhes expansíveis das etapas. Mantém tokens e stack.
Lotes e páginas anunciam seu alcance; busca literal não se apresenta como busca
global. Inspetor empilha abaixo da lista em tablet/mobile; nenhum offset é
convertido para documento bruto. Contexto recebido usa mark textual após validação
dos comprimentos Unicode, sem calcular novos spans. Fila preserva ordem de origem.

`components/ui.tsx`: Badge, PageHeader, Panel, StatCard, DocumentLink, EmptyState,
LoadingState e ErrorState. Button/Input/Select/Table são elementos HTML semânticos
com padrões CSS compartilhados; não há wrappers genéricos sem necessidade.
`app/Layout.tsx`: sidebar, header, breadcrumb visual, contêiner, origem e sheet
Radix. Tabs, tooltip e dropdown customizados ficam pendentes até haver consumidor;
select nativo cobre a interação atual sem reproduzir widget acessível complexo.

| Estado         | Representação                                                     |
| -------------- | ----------------------------------------------------------------- |
| SUCCEEDED      | Concluída; teal                                                   |
| FAILED         | Falhou / Falha operacional; vermelho                              |
| SKIPPED        | Não executada / Parcial; âmbar ou neutro                          |
| abstained      | Abstenção, distinta de label negativo e falha                     |
| futuro/pending | Não iniciado / ainda não disponível, sem contador fictício        |
| valor nulo     | Indisponível ou travessão com legenda, nunca zero                 |
| score 0/1/2    | Ordinal experimental; nenhuma promoção científica                 |
| evento         | Candidato textual · não confirmado; negação/incerteza preservadas |

Loading usa role=status; erros role=alert; filtros anunciam contagem. Atualização
de consulta esconde dados anteriores durante revalidação. EmptyState distingue
origem vazia de busca sem resultado. Erro genérico S38 nunca vira diagnóstico
inventado de direitos específicos. A ação de nova consulta é sempre explícita.

## Responsividade e acesso

Desktop: sidebar persistente, quatro indicadores e duas colunas. Tablet/mobile:
navegação modal, dois indicadores, depois painéis empilhados. Tabela pode rolar
horizontalmente no seu próprio contêiner, nunca na página inteira. Trechos não
são truncados irreversivelmente. IDs longos quebram linha.

Link de pular ao conteúdo, landmarks, labels, aria-current do Router, foco no main
após navegação, foco/restauração/Escape do Radix e ações nativas de teclado.
Ícones decorativos não substituem texto. Evidências são texto literal; não se
calculam offsets nem se interpolam como HTML. Sem dependência de hover.

Validação local inclui 1440/1024/768/390 px, inspeção de capturas e navegação móvel.
Não constitui auditoria integral de WCAG 2.2 AA. Leitor de tela, zoom ampliado,
usabilidade com pesquisadores e auditoria acessível completa permanecem futuros.

## S41: contagens, contexto e foco

`CountDistribution` é uma figura com figcaption e lista legível. Cada valor
numérico permanece em texto; barras são decorativas (aria-hidden) e usam o mesmo
teal sem mapear score para risco. Base documental explícita da origem consultada;
chave ausente não produz barra de zero. Tabela de estados usa caption, cabeçalhos
com scope e região de rolagem local acessível. Não há biblioteca nova de gráficos.

Filtros ativos usam rótulos e valores textuais, sem depender apenas de cor; botão
“Limpar filtros” preserva o contrato de ordenação. Intervalos de página são
anunciados. Atalhos das etapas são links para details, que abrem e recebem foco
no summary após validar a resposta. Inspetor tem foco programático e retorno ao
botão exato; não é um modal ou uma região live excessivamente verbosa. Título do
browser acompanha a rota. CSS de navegação pertence somente à primary-navigation,
evita herança de cores do sidebar em links contextuais.

Identificadores e texto longo quebram linha; qualificadores recebidos mantêm seus
valores literais com destaque. Menu modal pode rolar; topbar cresce com texto
ampliado; indicadores viram coluna única abaixo de 360 px. Tokens preservados.

## UX-01: semântica de estados e leitura documental

Tradução de códigos fica em `services/s50-presentation.ts` (funções puras;
componentes não traduzem códigos localmente). Cada valor traz rótulo,
descrição conservadora, tom e o código original; código desconhecido recebe
rótulo neutro e o código visível. Ausência é "não informado", nunca zero ou "não".

`StatusPill` (`components/ui.tsx`): pílula com ícone, texto e tom
(`positive` teal, `neutral` cinza, `attention` âmbar, `error` vermelho, `info`
azul). `compact` usa o rótulo curto em tabelas cujo cabeçalho já dá contexto;
`showCode` exibe o código. Abstenção usa `attention`, não `neutral`; "não
executada" usa `neutral`, não `error`.

Seleção de conjunto por rádio nativo descrito em `fieldset`. Tabelas S50 usam
`.table-scroll` posicionado (contém conteúdo `sr-only`) e viram cartões ≤ 768 px
via `data-label`. Detalhe na mesma página: foco no `h2` do documento, linha com
`aria-current`, retorno devolve foco ao botão de origem; sem região live ampla.
Diagnóstico e códigos originais ficam em `<details>`. Ver
[auditoria UX-01](../docs/s50-ux-audit-v1.md).

## UX-02: achados, evidências e inspetor

Vínculos achado ↔ evidência e A09 ↔ evidência vêm de
`services/s50-investigation.ts`, somente por identificador explícito; vínculo
ausente, ambíguo ou incompatível é exibido como texto, nunca como link.

Eventos candidatos: cartão com acento lateral neutro (âmbar só com negação ou
incerteza explícitas), trecho em serifa e aviso "não é confirmação
epidemiológica". Menções: linhas agrupadas por categoria, ação discreta.
Controle segmentado (`.segmented`, botões `aria-pressed`) para tipo/etapa;
filtros só quando os dados os sustentam; identificadores sob demanda.

Explorador: lista (`.evidence-index`, botões `aria-pressed`) + inspetor
(`.inspector-region`, `sticky` no desktop, empilhado ≤ 1100 px). Navegação
externa foca o título do inspetor e oferece retorno ao acionador; clique na
lista no desktop mantém o foco na lista. Ver
[UX-02](../docs/s50-ux-02-v1.md).

## UX-03: contexto recuperado (RAG)

Modelagem em `services/s50-rag-investigation.ts`: referência correlaciona com
trecho só por `chunk_id`/`id` (regra `s48-context-v1`), com um único hit;
demais casos são “sem associação” com motivo explícito. Consumo é do agente,
nunca de um trecho.

Observações por agente: cartões `.trace-card` alinhados por `subgrid` (matriz
no desktop, pilha abaixo de 900 px). Agente sem observação usa borda tracejada
e “Não observado”. Glossário das observações é lista de termos, sem setas.
Explorador reutiliza `.explorer-grid`/`.evidence-item`/`.inspector`; item sem
associação usa `.is-unmatched` (borda tracejada âmbar + texto do motivo).
Score aparece como “similaridade”, sem limiares nem categorias. Tabelas
pequenas do inspetor viram blocos com `data-label` abaixo de 600 px. Ver
[UX-03](../docs/s50-ux-03-v1.md).

## UX-04: revisão consultiva (S50-B)

Estado da revisão em `services/s50-feedback.ts` (`reviewReducer` puro, ações
fora de fase ignoradas). Decisões aparecem como rádios nativos em cartões
(`.decision-option`, `:focus-within`, `.is-selected` com barra), só as
autorizadas pelo contexto, sem pré-seleção salvo opção única. Campos usam
`.field`, `.field-help`, `.field-error` (ícone + texto, `aria-invalid` e
`aria-describedby`) e `.field-count` (âmbar acima de 90%, vermelho acima do
limite). Evidências para feedback usam `.evidence-choice` (checkbox, etapa,
tipo, trecho).

Resultados transacionais usam `.feedback-outcome`/`.feedback-notice` com tons
limitados ao escopo (`positive`, `attention`, `info`, `error`), título focável
e texto explícito. A tentativa incerta é mostrada congelada (`.attempt-summary`).
Histórico em `.feedback-timeline`: registro inicial e correção diferenciados
por texto, e o evento novo destacado. Ver [UX-04](../docs/s50-ux-04-v1.md).

## UX-05: navegação global e consolidação

A navegação lateral tem três grupos (`.nav-group`, `role="group"`): Consulta
documental (S35/S37), Resultados persistidos (S50) e Plataforma. O contrato
aparece em `.nav-contract`, sob o rótulo do grupo. A barra superior mostra a localização real (área
› página › documento) e, no mobile, só a página. O seletor de origem S35/S37
fica numa barra própria (`.source-bar`) presente apenas nas rotas S38. O
detalhe S50 tem `.section-index` fixo, com âncoras reais e foco no título de
destino. Conteúdo e barra lateral têm piso `--text-xs` (0,72 rem); só código
técnico monoespaçado fica abaixo. Códigos técnicos ao lado de rótulos legíveis
usam `.inline-code`. Para o reflow com texto ampliado, grids de coluna única
declaram `minmax(0, 1fr)` em vez da trilha implícita, faixas de cartões usam
mínimos em `rem` (`auto-fit`) e tabelas largas rolam no próprio contêiner.
Overflow se mede com `clientWidth` contra `scrollWidth`, nunca com
`innerWidth` (a emulação móvel o alarga). Ver [UX-05](../docs/portal-ux-05-v1.md).

Fechamento UX-05 (texto ampliado e consistência):

- a raiz usa `font-size: 100%` e respeita a preferência de fonte do navegador;
- media queries em `em` (75 / 68,75 / 62,5 / 56,25 / 48 / 37,5 / 26,25 /
  22,5em, iguais a 1200…360 px no padrão), para que o layout compacto entre
  também com a fonte ampliada;
- até 37,5em os tokens `--space-*` ficam em `px`, com os mesmos valores do
  padrão: com texto ampliado só o texto cresce;
- larguras de layout e de leitura em `rem`; controles de formulário cedem à
  coluna (`min-width: 0`, `max-width: 100%`);
- tabelas que não cabem na própria coluna viram cartões por consulta de
  contêiner em `rem` (`.document-table`, `.stage-counts`, `.rag-hit-table`),
  com rótulos via `data-label`. Rolagem horizontal local só no índice S50;
- filtros de investigação em `.filter-panel`, compactos como os de
  Documentos e S50; cartões de trecho com `.evidence-card-head` e
  `.evidence-card-foot`;
- `npm run test:layout` verifica, em navegador real, overflow e rolagem local
  indevida.

Revisão orientada por [WCAG 2.2](https://www.w3.org/WAI/WCAG22/quickref/), sem
certificação: seis telas × 1440/1024/768/390 px sem overflow global; texto raiz
200% no dashboard em 1440/390/320 px; teclado, foco/restauração, estados, labels,
landmarks, tabelas/figuras e preferência reduced-motion. Contrastes dos seis
pares de tokens amostrados entre 5,54:1 e 12,32:1. Capturas privadas inspecionadas.
Zoom nativo completo, leitores de tela e avaliação com pesquisadores permanecem
não realizados. [Procedimento e resultados](../docs/development.md#experiência-analítica-e-refinamento--s41-ui).
