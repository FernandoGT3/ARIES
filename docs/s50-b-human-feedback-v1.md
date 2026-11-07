# S50-B — feedback humano auditável local

## Adendo de publicação — 06/11/2026

Código publicado no commit `3a8feb1451c124a5f164e8a0618375848993a8dd`, parent
`7971392683112619a01a5d40bd8f84e5d3b769d6`;
[Quality 42289766113](https://github.com/FernandoGT3/ARIES/actions/runs/42289766113)
quality/frontend completed/success. Substitui a pendência Git/CI do checkpoint
abaixo: TECHNICALLY_IMPLEMENTED / PUBLISHED / CI_VERIFIED / TEST_ONLY_VALIDATED /
VISUAL_REVIEW_PENDING. Operação continua local e opt-in, sem deploy institucional.
Participação humana científica e avaliação permanecem NOT_PERFORMED.

## Escopo e decisão arquitetural

Incremento local para FR-008, parcela de FR-009 e Phase 9/P9-01; publicação
Git/CI pendente. S50-A/A09 permanecem consultas e recomendações. Um feedback não
altera A05/A06/A08, score A09, direitos, índices ou grafo. Alertas permanecem
`alert_authorized=false`; avaliação científica `NOT_PERFORMED`.

A auditoria identificou que S15–S24 oferecem contratos de anotação independente,
pacotes cegos e importação por checkpoint, sem autenticação HTTP do portal.
Reutilizá-los como feedback operacional confundiria protocolo e proveniência.
Os repositórios SQLite de documentos são tipados e têm schemas históricos próprios.
S50-B reutiliza SQLite, transações `BEGIN IMMEDIATE`, unicidade e fingerprint
canônico já utilizados pelo projeto; mantém um arquivo privado separado.
Não acrescenta infraestrutura externa nem migra os bancos anteriores.

`demo/s50_b/` utiliza `demo.s50.presentation.Presentation` para reabrir cada origem
canonicamente. O S38 não recebe POST. Um servidor loopback separado, iniciado
explicitamente, oferece apenas duas rotas. O Vite exige `ARIES_FEEDBACK_TARGET`
HTTP em `127.0.0.1` com porta explícita. Sem configuração, `/feedback` retorna 403.
O middleware S50-B precede o guard read-only e marca internamente apenas pedidos
validados; um header do navegador não pode criar essa marca. As cinco rotas
`/api` continuam GET/HEAD, com credenciais removidas pelo proxy histórico.

## Autenticação local e proteção HTTP

Configuração privada fora dos bundles e do store, sob `data/`, arquivo 0600,
operador proprietário, sem symlinks/hardlinks. Schema `s50-local-auth-v1`:

```json
{"schema":"s50-local-auth-v1","operators":{"OPERADOR_LOCAL":"SHA256_DO_TOKEN"}}
```

O administrador local provisiona um token aleatório de ao menos 32 bytes
(`secrets.token_urlsafe(32)`), entrega-o por canal privado e registra somente seu
SHA-256. Nunca usar senha humana como token. O servidor relê a configuração a cada
pedido: remoção do operador revoga acesso. Não há senha no bundle, cookie ou
localStorage. A UI mantém o bearer em memória até encerrar autenticação ou desmontar
o detalhe. Não transmitir tokens em argumentos de shell ou URLs. Isso autentica
posse de credencial local; não prova identidade civil, vínculo institucional,
participação de especialista ou assinatura jurídica. Sem TLS, o uso é limitado
ao computador local confiável; não expor por rede ou túnel.

Host exato, Origin exata no backend, Fetch Metadata, header customizado
`X-ARIES-Feedback: 1`, ausência de cookies e bearer são obrigatórios. O Vite aceita
GET same-origin sem Origin (comportamento normal do navegador), preserva Fetch
Metadata e fixa Origin do backend após validar o pedido. POST exige Origin
explícita e `application/json`. Não há CORS. Rotas/métodos distintos são rejeitados.
POST tem teto de 16 KiB e timeout de leitura de 5 segundos. Logs não imprimem
credenciais, justificativas, URLs documentais ou exceções privadas.

## Contrato, identidade e taxonomia

`GET /feedback/context?source=<origem>&id=<query_identity>` autentica e reabre
o resultado, rejeita redação/display inválido e retorna a vista, histórico e um
ticket HMAC de dez minutos. A UI compara essa vista àquela efetivamente exibida.
O ticket vincula operador, origem, identidade/versão, lote/plano, bundle, resultado
lógico, arquivo físico do resultado, hash físico do recibo de origem, hashes dos
resultados A05/A06/A08, hash lógico da vista, versões dos contratos, software de
apresentação e feedback e IDs de evidência permitidos. Todos esses valores são
derivados no servidor da origem reaberta canonicamente; o cliente não os fornece.
Reinício do servidor invalida tickets anteriores.
Isso comprova entrega da vista à UI, não atenção ou leitura cognitiva humana.

`POST /feedback/events` aceita somente ticket, assinatura, request_id, decision,
rationale, evidence_ids e supersedes. Identidade enviada como reviewer_id/operator
é rejeitada. Antes de gravar, o servidor autentica novamente, verifica o ticket e
reabre a origem. Mudanças na versão, bundle, resultado, recibo, direitos, agentes
ou vista causam conflito.
O cliente não escolhe paths. Referências precisam pertencer à vista permitida.
O receipt verificado vincula os resultados persistidos completos; a vista não
substitui os verificadores canônicos dos bundles. Revogação externa não conhecida
pelos validadores de origem não é automaticamente descoberta.

| Decisão | Significado operacional |
| --- | --- |
| PERTINENT | Resultado considerado pertinente pelo operador |
| NOT_PERTINENT | Resultado considerado não pertinente |
| INCONCLUSIVE | Evidência insuficiente para decisão |
| INVESTIGATE | Solicitação consultiva de investigação adicional |
| CONTEST | Contestação da interpretação apresentada |

Justificativa não vazia, até 2.000 caracteres, sem controles Unicode; renderização
como texto React, nunca HTML. Não colar dados pessoais, segredos ou conteúdo
protegido. Não existe detector semântico capaz de garantir ausência desses dados
em texto digitado pelo operador. Não são labels S15/S51 nem confirmação de surto.

## Persistência e reabertura

`s50-human-feedback-v1` registra autor validado, timestamp UTC do servidor,
proveniência `HUMAN_FEEDBACK` ou `TEST_ONLY`, decisão, justificativa, referências,
binding, software, hash da requisição, sequência, predecessor global e predecessor
documental. Cada evento possui hash canônico. A correção informa `supersedes` e
cria novo evento. O histórico mantém a ordem, inclusive entre operadores.
Atualizações do software de feedback não apagam histórico do mesmo resultado.

Diretório 0700 sob `data/`, arquivo SQLite 0600, sem symlinks/traversal; sidecars
também são conferidos. Transação `BEGIN IMMEDIATE` serializa concorrência,
`synchronous=FULL` confirma commit antes da resposta. Triggers rejeitam UPDATE e
DELETE. Mesma chave `(operator, request_id)` e mesmo payload devolvem o evento
existente; payload divergente é conflito. Correção concorrente sobre predecessor
obsoleto também conflita. Interrupção antes do commit faz rollback; resposta
perdida depois do commit permite consulta de histórico ou reenvio manual da mesma
requisição. Não há retry automático nem garantia global exactly-once.

`Store.read(directory)` reabre em SQLite `mode=ro`, sem criar schema/arquivos;
confere schema, índices, campos, hashes, sequência e correções. Consulta HTTP
também exige direitos atuais. Hashes detectam alterações inconsistentes, não um
adversário capaz de reescrever todo o banco e seus hashes ou truncar uma cauda sem
checkpoint externo. O administrador do filesystem continua na fronteira de
confiança. Backup privado do banco fechado e retenção do último hash confirmado
permitem comparar versões. Não há certificação de não repúdio.

O store não pode sobrepor uma origem configurada. Banco existente vazio/incompleto
não é reinicializado silenciosamente. Após morte do processo com journal SQLite
pendente, a inicialização do writer faz a recuperação transacional; o verificador
read-only não tenta reparar armazenamento. Para conferir um checkpoint externo:

```sh
PYTHONPATH=src:extensions:experimental:. .venv/bin/python -m demo.s50_b.verify \
  data/PRIVATE_FEEDBACK --expected-head SHA256_CONFIRMADO
```

O fingerprint retornado por `demo.s50_b.core.software()` cobre os módulos Python
do boundary S50-B. Não é um fingerprint do frontend nem substitui o fingerprint
S50-A preservado. A revisão de publicação deve incluir também os diffs frontend.

## Inicialização explícita

Na raiz, após provisionar auth e criar store privado vazio com `mkdir -m 700`:

```sh
export PYTHONPATH="$PWD/src:$PWD/extensions:$PWD/experimental:$PWD"
.venv/bin/python -m demo.s50_b.server \
  --auth data/PRIVATE_AUTH/operators.json \
  --store data/PRIVATE_FEEDBACK \
  --functional "$ARIES_FUNCTIONAL_BATCH_OUTPUT" \
  --prospective "$ARIES_PROSPECTIVE_BATCH_OUTPUT" \
  --port 8767 --test-only
```

Os placeholders não são distribuídos. `--test-only` marca decisões sintéticas;
retirá-lo não concede autorização humana nem comprova participação real. No
terminal Vite, definir `ARIES_FEEDBACK_TARGET=http://127.0.0.1:8767` antes de
iniciar. O [runbook S50-A](s50-a09-local-demo-runbook.md) configura as consultas.
No detalhe, autenticar, registrar decisão e consultar histórico. Após uma decisão,
a próxima submissão é explicitamente uma revisão corretiva. Não chamar isso de
alteração do assessment A09: `NEEDS_HUMAN_REVIEW` e `HUMAN_FEEDBACK_RECORDED`
continuam conceitos separados.

## Validação e limites

Testes S50-B cobrem autenticação, identidade forjada, origem externa, readonly,
direitos, redação, versão, evidências, adulteração, idempotência, concorrência,
rollback e correção. Testes React usam transporte sintético e não comprovam HTTP.
O teste de proxy usa Vite real e backend HTTP sintético; a demonstração privada
separada usa backend Python e bundles canônicos autorais, sem executar agentes.

Não implementa S51, adjudicação, agreement, atualização de modelos, monitoramento
temporal, notificação externa, alertas ou autenticação institucional. Inspeção
visual S50-B e UI/UX completa continuam pendentes. [Roadmap](14-roadmap.md).
