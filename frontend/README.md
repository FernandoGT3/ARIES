# ARIES frontend — portal de consulta (S38 · S50-A · S50-B · S51)

Fundação da aplicação consultiva duradoura. Dashboard, documentos, detalhe e
evidências preservam as consultas S38 existentes. A rota S50-A consome separadamente
as projeções read-only de lotes persistidos. React não executa
análise, validação científica, aquisição ou escrita em bundles. S36/S38 permanecem
intactos. [ADR-042](../docs/15-decisions.md#adr-042--fundação-frontend-independente-e-consulta-s38).
A navegação separa três áreas: consulta documental (S35/S37 via S38, com seletor
de origem), lotes persistidos (S50-A, com revisão S50-B opcional) e plataforma.
[UX-05](../docs/portal-ux-05-v1.md) descreve a organização e o roteiro de demonstração.

## Instalação e execução

Ambiente verificado: Node 22.17.0 / npm 10.9.2; Python 3.12 e venv do projeto.
Compatibilidade declarada Node >=22.13 <23; utilizar 22.17
ou versão 22 posterior compatível. Dependências exatas em package.json/lockfile.

Na raiz, configure os dois bundles existentes e autorizados:

```sh
PYTHONPATH=src:extensions:experimental:. .venv/bin/python -m demo.s38.server \
  --historical-bundle "$ARIES_S35_OUTPUT" \
  --prospective-bundle "$ARIES_S37_OUTPUT" \
  --s50-functional-batch "$ARIES_FUNCTIONAL_BATCH_OUTPUT" \
  --s50-prospective-batch "$ARIES_PROSPECTIVE_BATCH_OUTPUT" \
  --host 127.0.0.1 --port 8766
```

Em outro terminal, na raiz:

```sh
cd frontend
npm ci --ignore-scripts
npm run dev
```

Abra `http://127.0.0.1:5173/`. Porta fixa, sem troca automática. Ctrl+C em ambos
os terminais encerra a sessão. Nenhum bundle é criado por estes comandos. Sem
origem válida, a interface apresenta erro; não substitui resultados por mocks.
Os caminhos privados permanecem exclusivamente na CLI do operador.

A rota `/experiments` consulta o corpus E23 e a condição C0 do S51 quando o
servidor recebe também `--s51-c0-results`, `--s51-corpus` e
`--s51-corpus-sha256` (executar na raiz que contém `data/`); a C1-v2 e a
comparação C0 × C1-v2 exigem também `--s51-c1v2-batch`, `--s51-c1v2-ledger` e
`--s51-c1v2-manifest-sha256`; a C1-v3 (r1 encerrada) exige ainda
`--s51-c1v3-closure`, `--s51-c1v3-closure-sha256`, `--s51-c1v3-decisions` e
`--s51-c1v3-qv2-reveal`. Sem eles, a página informa que a condição não está
configurada. Contratos e limites em [S51-PORTAL](../docs/s51-portal-integration-v1.md),
[S51-PORTAL C1-v2](../docs/s51-portal-c1v2-integration-v1.md) e
[S51-PORTAL C1-v3](../docs/s51-portal-c1v3-integration-v1.md).

Variáveis não secretas:

| Nome                    | Padrão                          | Limite                                                                                                                                               |
| ----------------------- | ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ARIES_API_TARGET`      | `http://127.0.0.1:8766`         | Somente HTTP/127.0.0.1, porta explícita, sem caminho, credenciais ou query; variável do processo Vite.                                               |
| `VITE_API_BASE`         | `/api`                          | Somente `/api` nesta versão; outros valores falham. Configura a base do cliente, sem autorizar destinos externos.                                    |
| `ARIES_FEEDBACK_TARGET` | ausente (feedback desabilitado) | Opcional. Mesmas restrições de `ARIES_API_TARGET`; aponta para o servidor S50-B. Sem ela, `/feedback` responde 403 e a revisão aparece indisponível. |

`ARIES_API_TARGET=http://127.0.0.1:8767 npm run dev` permite outra porta local do
mesmo backend. Não usar `--host 0.0.0.0`, túnel público ou alterações do guard.
`.env` não é necessário. Nenhum segredo deve receber prefixo `VITE_`.

## Arquitetura e stack

React 19.3.1, TypeScript 5.9.3, Vite 8.3.4, Tailwind 4.3.3, Router 7.18.4,
Query 5.104.3, Lucide 1.57.0, Radix Dialog 1.3.1 e Zod 4.6.7.
ESLint 10.12.0, Vitest 5.0.5 e Prettier 3.9.10; versões completas no manifesto.
Radix é usado onde resolve foco/modal; não se gerou catálogo shadcn sem consumidores.

```text
src/app/          providers, origem, router e shell
src/components/   elementos compartilhados de apresentação
src/features/     dashboard, documentos, evidências, triagem, execuções, S50-A e S51
src/services/     cliente HTTP e projeções Zod/TypeScript isoladas S38/S50-A/S51
src/styles/       tokens semânticos e padrões responsivos
dev/              fronteira same-origin do proxy de desenvolvimento
tests/            fixtures exclusivamente autorais e testes offline
```

HTTP: GET overview(kind), document(kind,id), evidence(kind,id,stage,index).
S50-A acrescenta GET s50/overview(source) e s50/document(source,id), sem aceitar
caminhos do navegador. [Contrato e demonstração](../docs/s50-a-read-only-presentation-v1.md).
Timeout 30 s, abort, sem retries, sem redirects, credenciais omitidas, no-store.
Respostas inválidas/erros são sanitizados, sem logs de conteúdo. Projeção valida
campos consumidos, envelope, versões, identidades e estados; não recalcula ciência.
S35 usa document_id, S37 usa selection_key; nunca deduplicar por ID sem versão.
prepared_id/score nulos permanecem nulos. Abstenção não é falha operacional.

Query conserva somente memória, gcTime=0/staleTime=0, sem persistência. Erro de
consulta remove dados em cache da mesma origem. Troca de
origem cancela consultas, limpa cache e navega ao dashboard. Reconsulta oculta a
vista anterior enquanto verifica, inclusive no foco da janela; erro não exibe
snapshot anterior. Não há polling nem consulta a registro externo de revogações;
uma mudança só é conhecida quando o validador da origem a recebe e a próxima
consulta reabre o contrato. Não há localStorage, sessionStorage, IndexedDB nem
service worker.

## Funcionalidade e limites

- Visão geral: agregados de origem e contagens de etapas, sem métricas científicas.
- Documentos: busca textual local, filtros de fonte/classificação, detalhe, spans
  revalidados, qualificadores e proveniência. Sem título no contrato, a UI identifica
  explicitamente o trecho do resumo ou usa document_id como identificação segura.
- Evidências: filtros por documento/versão, fonte, classificação, prioridade e
  revisão. Páginas de até **3 documentos**; clique em **Carregar referências**.
  Filtre etapa/categoria dentro do lote e carregue até **8 trechos** por página.
  Busca literal abrange apenas a página carregada, explicitamente identificada.
  Não há índice transversal persistente, prefetch ou carregamento irrestrito.
  Chamadas são seriais; mudar página/filtro/origem ou sair cancela o lote.
- Painel de evidência usa o endpoint S38, preservando campo, versão, intervalo
  Unicode e referência. Contexto só aparece quando recebido; comprimentos são
  conferidos por codepoints (`[...text]`), sem slicing UTF-16 ou matching fuzzy.
  Detalhe do documento e explorador reutilizam EvidenceView. Erro esconde a origem
  inteira, cancela consultas concorrentes e não admite resposta tardia.
- Triagem preserva a ordem recebida e mostra motivos, classificação, extração,
  trecho do resumo, revisão futura, alert_authorized=false e links consultivos.
  Nenhuma aprovação/rejeição ou anotação; filtros não reordenam a fila.
- Detalhe: cinco etapas com estados, erros sanitizados, métodos/versões, hashes,
  referências e timestamp da classificação quando expostos. Falha operacional,
  abstenção, ausência de extração/resumo, prioridade nula e score zero são distintos.
- Execuções: agregados/hash lógico, origem e contrato. S35 expõe modo, UUID e
  duração; S37 não os expõe no overview atual. Software, início/fim, tempos por
  etapa e comprovação de replay não estão expostos. Não se consultam recibos por
  caminhos privados. Duração de consolidação recebe rótulo próprio, sem comparação
  com execução. Métodos por documento ficam no detalhe; ausentes nunca viram zero.
- Experimentos continua futuro. Configurações informa o ambiente sem simular operação.
- Nenhuma anotação, alerta autorizado, LLM, avaliação ou promoção de gates.

Vite é exclusivamente desenvolvimento local: guard antes do proxy, GET/HEAD por
allowlist, Host/Origin exatos e Fetch Metadata; S38 mantém seu próprio guard.
Cookies/autorização não são encaminhados. Texto é renderizado por React, nunca
HTML do documento. Links somente http(s), sem credenciais e com noreferrer.
Localhost não é autenticação institucional nem isolamento entre usuários do SO.

O build produz `dist/`, ignorado no Git. **Distribuição integrada de produção
pendente:** requer servir assets e API na mesma origem, fallback SPA, CSP adequada,
política de acesso e no-store. `vite preview` não faz parte da operação suportada
e não configura o guard/proxy; não usar para consultar dados privados.

## Qualidade

```sh
npm run test
npm run typecheck
npm run lint
npm run format:check
npm run build
```

Os testes não usam corpus, rede ou credenciais. `npm run format` formata somente
este diretório.

Verificação de layout em navegador real (opt-in, requer o Google Chrome
instalado; `CHROME_BIN` aponta outro executável):

```sh
npm run test:layout
```

Sobe um Vite próprio em 127.0.0.1 com respostas autorais TEST_ONLY
(`tests/layout/fixture-api.json`), abre o Chrome em modo headless e mede
overflow em 11 rotas, 6 larguras (320–1440 px) e texto a 100%/200% pela
preferência de fonte do navegador. Sem rede externa, credenciais ou dados
reais. `-- --shots <dir>` grava capturas de página inteira fora do
repositório. Não faz parte do workflow Quality. Ver
[UX-05 §17](../docs/portal-ux-05-v1.md#17-fechamento-reflow-páginas-históricas-inspeção-e-acessibilidade). Suíte Python e links continuam na raiz, conforme
[development.md](../docs/development.md#fundação-do-frontend--s39-ui).
O workflow Quality possui job frontend independente com Node 22.17.0,
`npm ci --ignore-scripts` e os cinco checks acima. Ele usa somente lockfile e
fixtures sintéticas, sem backend, bundles privados, segredos ou publicação de
artefatos. A execução remota desta alteração só pode ser declarada após o push e
a conclusão do run correspondente ao SHA publicado.

[Design system e acessibilidade](DESIGN_SYSTEM.md). [S40 e checks locais](../docs/development.md#investigação-consultiva--s40-ui).
S41-UI está implementado localmente; veja o [registro](../docs/development.md#experiência-analítica-e-refinamento--s41-ui).
Usabilidade com pesquisadores, comparação científica e distribuição requerem tarefas próprias.

## Experiência analítica S41-UI

Mesmos comandos, dependências e contrato. Dashboard e Execuções usam
`CountDistribution`: barras CSS com legenda/base e valores textuais completos;
ausência = Indisponível, sem barra; zero é explícito. Dashboard acrescenta fontes,
scores, eventos/falhas e tabela dos três estados por etapa. Contagens de estados
são projeções dos itens validados da mesma origem, sem cálculo de métricas científicas.

Filtros de Evidências/Triagem mostram o recorte ativo e permitem limpar sem
reordenar. Posição na fila é a original, anterior ao filtro. Paginação anuncia
intervalo e mantém limites 3/8. Inspecionar leva foco ao painel; “Voltar ao trecho
selecionado” retorna ao acionador. Link da evidência abre a etapa do documento
validado. Os cinco atalhos do detalhe expandem seus metadados; resumo e eventos
possuem acesso direto às evidências recebidas, sem criar spans ou contexto.

Execuções mostra somente o bundle atual, nunca um histórico fictício. A capacidade
futura de comparação está na separação entre serviços/contratos e apresentação,
nos métodos/versões expostos por documento e nos componentes reutilizáveis;
não há comparação baseline–LLM, dados GCP, cálculo científico ou painel simulado.
Catálogo/paginação no backend e distribuição integrada exigem outra tarefa.

Verificação: 93 testes frontend, checks próprios, 24 combinações tela/largura,
teclado/foco, bloqueio de bundle incompatível e regressão Python. Textos a 200%
foram verificados em emulação; não é auditoria WCAG integral nem estudo com
usuários. Sem novos endpoints/cache/dependências. Detalhes, build medido e limites
em [development](../docs/development.md#experiência-analítica-e-refinamento--s41-ui).
