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
