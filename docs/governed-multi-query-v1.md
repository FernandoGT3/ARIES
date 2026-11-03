# P0-B1-D — ponte governada multiconsulta v1

> Continuidade prospectiva: P0-B2-T reutiliza `MultiQuery` no caminho S49 LIVE
> existente somente para fixtures autorais e com direitos por artefato/destino.
> O contrato e os limites estão em
> [`p0-b2-governed-live-projection-v1`](p0-b2-governed-live-projection-v1.md).
> O runner deste documento permanece exclusivamente SIMULATED.

## Ponte histórica para PREPARE individual

`p0-historical-individual-preparation-v1` representa exatamente um bundle
PREPARE produzido por uma revisão anterior. Ele é separado de
`p0-artifact-transition-v1`, que continua reservado ao conjunto histórico de
consultas, contexto e índice. Também não flexibiliza `CURRENT_PREPARATION`: essa
referência ainda exige que o plano reabra pelo produtor corrente.

O plano individual liga diretório/receipt, produtor original e uma exportação Git
hash-pinned. Um subprocesso isolado carrega somente `src/`, `extensions/` e
`experimental/` dessa exportação, executa o verificador original e projeta hashes
lógicos e físicos do plano, aprovação, resultado, receipt, registros e snapshot.
A prova selada é comparada a uma revalidação separada dos RawDocument e
PreparedDocument pelas interfaces públicas atuais. O fingerprint do consumidor
não substitui o produtor na prova; uma mudança legítima do consumidor exige nova
referência/composição e volta a executar a validação da interface.

`HISTORICAL_INDIVIDUAL_PREPARATION` acrescenta ao compositor produtor, consumidor,
plano, aprovação, prova, registros e posição. A referência reconstrói ainda a
referência `CURRENT_PREPARATION` original e confere seu hash. Assim, decisões
prospectivas de direitos já vinculadas àquela referência permanecem exatas sem
ser reemitidas ou ampliadas. Receipt, produtor, prova, posição ou registro
divergente falham fechados. A prova nunca contém autorização de execução e não é
aceita por `Approval.check()`.

N2 e C1R foram verificados privadamente contra a exportação do commit
`e99abd941e0d2f7064d02dbfb4b19af5329ae776`, cujo produtor é
`0ffdd2a5e0bd97dbdb2b4f7dc7a1cf074e9ba965bfc65e720a6559f61ccbd3cc`.
As provas independentes preservam seus registros originais. Uma composição
read-only das seis posições, usando o bundle histórico anterior mais essas duas
referências, passou direitos, inventários, isolamento e políticas correntes.
Nenhum manifesto ou plano novo foi persistido e nenhuma fase documental ou
agente foi executado.

## Persistência compacta prospectiva após o primeiro piloto

A primeira `EXECUTE_SIMULATED` real de 31/10/2026 permanece imutável como
`PARTIAL_RESULT / FINAL_PERSISTENCE_FAILED / NO_CANONICAL_REOPEN`. Seus seis
`record-N.json` foram validados individualmente, mas o resultado expandido teria
1.407.612 bytes e excedeu o limite S39 de 1 MiB antes de `result.json` e
`receipt.json`. Esses arquivos ausentes não podem ser completados ou resselados
retroativamente.

Prospectivamente, `p0-governed-multi-query-result-v2` persiste somente seis
referências compactas: posição, nome e hashes lógico/físico do registro, identidade
do snapshot, status, rota e projeções de status/orçamento. Os estados completos
continuam exclusivos em `record-N.json`. O receipt cobre plano, decisão, agregado
e os seis registros. `reopen()` exige o conjunto exato, valida novamente cada
estado com `validate_state()`/`item_result()`, recompõe a projeção compacta e
devolve a mesma visão expandida em memória, sem encoder, FAISS, agente ou
inferência. Resultados expandidos v1 curtos continuam distinguíveis e reabríveis;
novas escritas usam somente v2. Persistência de `FAILED`, `INVALID_RESPONSE` ou
`SKIPPED` é evidência técnica válida, nunca promoção do agente.

O ajuste SIMULATED de A08 é opt-in e ligado ao plano pela política
`governed-simulated-summary-v1`. Ele seleciona no máximo três sentenças literais
completas, em ordem, totalizando até 1.200 caracteres; preserva cláusulas de
negação/incerteza, usa o título integral somente como fallback e produz
`NO_SUITABLE_SENTENCE` quando não existe unidade admissível. O parser S49, o modo
LIVE e o `SyntheticExecutor` histórico sem opt-in não foram flexibilizados.

Diagnóstico read-only dos requests consumidos confirmou que A05 excedeu 16.000
caracteres por 4.871 em N1R, 1.006 em N2 e 1.629 em C1R. O primário permaneceu
integral; contexto e referências RAG explicam a parcela variável. N2/C1R caberiam
com os dois primeiros chunks ranqueados; N1R ainda excederia com um chunk e só
caberia sem contexto. Isso não autoriza remover contexto: uma eventual seleção
deve ser uma política explícita, determinística, vinculada ao plano e registrar
hits omitidos. Nenhuma nova execução real foi realizada.

### Orçamento prospectivo A05/A06/A08

`governed-agent-budget-v3` é uma política explícita do plano composto SIMULATED:
A05, A06 e A08 recebem limite de 32.000 caracteres de mensagens, enquanto o
documento primário continua limitado a 8.000. Os três chunks multiconsulta, RRF,
metadados, referências e conteúdo permanecem integrais. `InputPolicy`, executor e
`GraphPorts` aplicam a mesma projeção serializada; 32.001 falha antes da chamada.
O modo LIVE e as políticas históricas v1/v2 continuam em 16K/16K/16K e
16K/16K/32K, respectivamente.

Os A05 históricos preservados medem N1R 20.871, N2 17.006 e C1R 17.629. Uma
fixture autoral de 7.707 caracteres, com três chunks e upstream que inclui
extração longa, mediu A05 19.253, A06 17.303 e A08 26.341. Portanto 32K acomoda a
sequência observada e a projeção adversa sem remover RAG; não há justificativa
para 64K neste incremento.

## Composição prospectiva de bundles e direitos

`governed_multi_query.manifest` acrescenta os contratos
`p0-composed-manifest-v1`, `p0-preparation-reference-v1` e
`p0-context-reference-v1`. Uma referência corrente reabre o PREPARE/INDEX pelo
produtor atual; uma referência histórica reexecuta o verificador original
hash-pinned e confere a prova selada. A composição declara posições 0–5 e rejeita
duplicação, ausência, ordem implícita, estratos incorretos, recibos alterados ou
produtores divergentes. Os registros continuam em seus três bundles: a visão
lógica não copia documentos nem constitui outro PREPARE.

`p0-prospective-use-rights-v1` é uma referência privada separada, vinculada à
identidade, versão, hashes de snapshot/conteúdo/preparado, direitos originais e
referência PREPARE. A decisão delimita embeddings temporários de consulta,
recuperação local contra R1, processamento SIMULATED e exibição técnica interna.
Ela mantém indexação persistente de consultas, S50 e TRANSMIT como false. O grant
histórico fica intacto; a execução, se futuramente autorizada, usa uma visão
derivada que conserva exatamente o RawDocument e PreparedDocument. TEST_ONLY é
aceito apenas para fixtures autorais. Expiração, revogação, artefato divergente ou
decisão ausente bloqueiam o manifesto.

O inventário `p0-reserved-inventory-v2` distingue `CONSTITUTED`,
`REFERENCE_ONLY` e, exclusivamente para S51, `NOT_CONSTITUTED`. Este último exige
`members=null`, as sete identidades exatas do piloto/contexto, hash das exclusões,
evidência datada e compromisso de confrontá-las quando a amostra for constituída.
Não afirma isolamento contra membros ainda inexistentes. Inventários históricos
somente referenciados permanecem bloqueadores até normalização canônica.

O envelope `p0-composed-execution-v1` só pode ser projetado quando o manifesto
estiver `READY_FOR_EXECUTION_PLAN`. Mesmo assim, `governed_multi_query.run` mantém
a decisão independente `EXECUTE_SIMULATED`; nenhuma aprovação PREPARE, INDEX,
transição ou direito posterior a substitui. O rascunho real de 31/10/2026 ficou
`BLOCKED`: faltam direitos N2/C1R para EMBED temporário, PROCESS_SIMULATED e
DISPLAY interno, além da normalização de CALIBRATION_60 e inventários históricos.
Nenhum plano executável ou HUMAN_DECISION foi criado.

O manifesto fixa ainda a política multiconsulta completa, inclusive RRF e limites,
`governed-primary-input-v1` e `governed-a08-budget-v2`. Uma projeção composta só
gera plano com essa política multiconsulta e com A08 v2 explícito; divergências
falham antes de qualquer decisão ou execução. O fingerprint corrente inclui S48,
P0-A, P0-B1-T e todos os módulos `governed_multi_query` envolvidos.

## Estado corrente após PREPARE editorial

N2 e C1R foram preparados e reabertos em bundles privados após decisões PREPARE
específicas. Com A1/A2/N1R/C2 históricos, existem seis consultas preparadas; R1
permanece o único contexto indexado. Essa preparação não concede EMBED, DISPLAY,
PROCESS_SIMULATED ou TRANSMIT a N2/C1R, não congela o manifesto e não autoriza
EXECUTE_SIMULATED. As seções cronológicas abaixo preservam corretamente os estados
anteriores em que os planos ou decisões ainda estavam pendentes.

Extensão local `governed_multi_query`, schema `p0-governed-multi-query-v1`.
Relaciona a admissão [P0-A](prospective-batch-v1.md) à recuperação
[P0-B1-T](multi-query-retrieval-v1.md). Sem novo grafo, índice, encoder ou agente.
Não altera os runners históricos nem admite REAL_DOCUMENT pelo contrato TEST_ONLY.

## Fronteiras e decisões

PREPARE e INDEX continuam usando `prospective_batch.workflow`: PreparationService,
ingestão local e índice S48. Cada fase exige sua decisão privada por hash.
`governed_multi_query.workflow.plan(base, policy)` envolve um `execution_plan`
P0-A efetivo, reabre seus recibos de preparação/indexação e acrescenta política
multiconsulta e fingerprint próprio. A decisão EXECUTE_SIMULATED deve apontar para
o hash desse envelope, não para o plano P0-A interno.

`run(plan, approval, encoder, tokenizer, output)` aceita somente SIMULATED,
TRANSMIT=false e seis posições governadas. Reutiliza `Approval`: TEST_ONLY admite
somente fixtures autorais; REAL_DOCUMENT requer HUMAN_DECISION efetiva. A API não
emite decisões. Aprovação geral de desenvolvimento/aquisição não aprova essas fases.

Cada posição preparada usa `MultiQuery`, `SemanticRetriever`, WordPiece fixado,
RRF e o mesmo StateGraph S42/S48 com `GraphPorts`/`SimulatedExecutor` S49. Primário
integral, modelos, prompts, parsers e A09 permanecem intactos. Falha de recuperação,
prompt, abstenção ou irrelevância conserva os estados e SKIPPED legítimos. Não há
parâmetro de executor externo ou transporte LIVE. Limites P0-B1-T e o teto S49 de
16.000 caracteres continuam independentes. Segmentação não autoriza truncamento.

## Persistência

Plan/approval/result e seis registros privados são selados em diretório exclusivo
S39, fora dos diretórios protegidos. Plano divergente ou bundle incompleto bloqueia.
`reopen(output, tokenizer, revoked=False)` confere arquivos, decisões, hashes,
software, origem, estados, contexto e provas por segmento sem encoder, FAISS ou
agentes. Retokenização é verificação local; não é inferência. Expiração de uma
decisão impede nova execução; reabertura histórica valida o vínculo, mantendo os
direitos ativos. Não há garantia distribuída exactly-once.

Os registros integrais são evidência privada, não uma API de exibição. S50-A deverá
aplicar `display_fields` e direitos antes de apresentar conteúdo; esta extensão não
conecta o frontend. S51-A poderá referenciar planos, inventários e recibos, sem
métricas supervisionadas ou resultados científicos fabricados. S50/S51 independentes.

## Aquisição pontual

`editorial.extract` é um extrator local limitado a uma subárvore HTML única,
selecionada e revisada pelo operador. Não possui rede ou crawler. Usa HTMLParser,
decodifica entidades, conserva limites de blocos e exclui mídia/script/style.
Ausência, ambiguidade ou excesso de volume falham; regra e seletor são registrados.
Não substitui os coletores PubMed/RSS: eles não representam diretamente o HTML
editorial destas páginas. Nenhum link, imagem ou anexo é seguido.

O pedido delimitou A1/A2 (abstracts PLOS), N1R/N2 (notícias institucionais GOV.UK),
C1R/C2 (comunicados GOV.UK/ECDC) e contexto ECDC separado. Não representa diversidade
de imprensa independente. N1 original e C1 original permanecem históricos.

A inspeção de 30/10/2026 obteve HTTP 200 nos sete recursos e nos robots.txt dos
três hosts, sem retry ou redirect. Cinco snapshots editoriais foram persistidos
privadamente: A1/A2/N1R/C2/R1. N2 e C1R têm falas de organizações externas sem
licença individual identificada: admissão integral bloqueada. Não houve recorte
silencioso ou substituição. Resolver escopo editorial explícito e representação
contratual antes da preparação desses itens. Licença não equivale a decisão de fase.

N1R conserva publicação 13/11/2025 e atualização 29/06/2026. Datas desconhecidas
permanecem null; a aquisição não é data do evento. R1 conserva a data de publicação
indicada em metadata da fonte, sem inventar atualização. Atribuição/licença,
seletor, transformações e hashes acompanham cada snapshot. Não foram materializados
PreparedDocuments nem executados embeddings ou agentes sobre textos reais.

## Checkpoint PREPARE

Os dois planos PREPARE foram aprovados por decisão humana vinculada aos hashes e
executados em 30/10/2026. A1, A2, N1R, C2 e contexto R1 ficaram PREPARED; recibos
foram reabertos sem reprocessamento. Isso não constitui aceite do piloto de seis
posições. O plano INDEX de R1 foi materializado para revisão, sem embeddings.
EXECUTE_SIMULATED continua sem plano final ou decisão.

As sete identidades são exclusões prospectivas de S51; não são membros da futura
amostra. S51 ainda não possui os 30 membros neste pacote. Menção ao plano UK NAP
por N1R/N2/C1R é relação de política, não identidade documental automática. A revisão
humana de grupos/inventários continua obrigatória; EXCLUDE_RELATED não foi relaxado.

WordPiece real mediu 3/3/10/5 segmentos para A1/A2/N1R/C2 e um para R1. N1R tem
7.707 caracteres de entrada e falha `INPUT_TOO_LARGE` no limite S37 de 4.000;
multiconsulta não contorna esse gate. A1/A2/C2 passaram o envelope A05 sem contexto.
A06/A08 e contexto exato dependem de índice/upstream e não foram fabricados. Após
INDEX: reabrir índice MiniLM/ONNX real. Depois: formar as seis posições e solicitar
EXECUTE_SIMULATED por hash. P0-B2 exige escopo e autorização próprios para geração.

## INDEX R1 e extração editorial prospectiva

Em 30/10/2026, após aprovação específica do plano INDEX, R1 foi indexado com
MiniLM/ONNX fixado: nove chunks, 384 dimensões, nove vetores no FAISS existente.
Índice privado `1439343f80e0cd508d334b7bd31447aca661aac7bfa3683b6f4f49def192cdc8`.
Reabertura independente passou com `Encoder.encode` bloqueado. Nenhuma consulta,
agente ou geração foi executada. A verificação de isolamento cobre os inventários
conhecidos e as exclusões prospectivas; S51 ainda não tem amostra de 30 membros.
Os checkpoints PREPARE/INDEX anteriores permanecem históricos e imutáveis.

`editorial_ranges.excerpt` acrescenta regra `reviewed-editorial-ranges-v2`:
URL HTTPS/canonical, hash integral da resposta, seletor único, hash do texto v1,
faixas INCLUDE/EXCLUDE contíguas e ordenadas cobrindo todo o texto, hashes por
faixa e razões obrigatórias. Offsets são codepoints Unicode no texto extraído
pela regra v1, não bytes HTML. As faixas respeitam limites de linhas normalizadas;
não provam automaticamente suficiência semântica. Fatias incluídas permanecem
literais, com separador declarado de dois LF e offsets correspondentes na saída.
Resultado é explicitamente `editorial_excerpt`, nunca texto integral.
Qualquer alteração da resposta exige nova revisão da regra, mesmo mudança
incidental. `verify` recompõe a saída para detectar adulteração; não concede direitos.
Somente fixtures autorais exercitaram essa regra, inclusive negação e Unicode.
Nenhum snapshot ou PREPARE N2/C1R foi criado.

N2 contém falas ABPI/IFPMA; C1R contém fala RUMA. A condição de terceiro não prova
exclusão automática da OGL: falta comprovar a permissão do provedor para licenciar
tais falas. A [orientação oficial sobre exceções OGL](https://www.nationalarchives.gov.uk/information-management/re-using-public-sector-information/uk-government-licensing-framework/open-government-licence/exceptions-to-ogl/)
preserva essa distinção. Os textos institucionais dos candidatos descrevem,
respectivamente, o plano AMR e resultados VARSS/uso veterinário; por inspeção,
parecem suficientes para um escopo editorial representativo, sujeito à revisão
das faixas efetivas. Não substituir candidatos nem aprovar recortes automaticamente.

## N1R: unidade do limite e alternativas

### Evolução prospectiva de entrada, 30/10/2026

`plan(base, input_policy=InputPolicy())` opta explicitamente por
`governed-primary-input-v1`. A política aceita limite primário entre 4.000 e 8.000
codepoints e mantém exatamente 16.000 caracteres nas mensagens. Ausência da
política conserva o caminho legado de 4.000. A política completa participa do
hash do plano e da aprovação, não de uma variável global ou opção implícita.

`input_policy.payload` reutiliza `s37_gcp.protocol.request` com Settings explícito,
mantendo as mensagens S49 originais. Hooks opcionais em `SimulatedExecutor` e
`GraphPorts` usam a mesma construção na execução e na verificação. Não há segundo
executor ou StateGraph. `LiveExecutor` não recebeu hook; GraphPorts LIVE rejeita
a adaptação. Ambos os pontos compartilhados proíbem troca de mensagens e mantêm
o teto de 16.000, inclusive se um builder diferente for fornecido em Python.

Cada etapa valida seu envelope antes de incrementar chamadas. Excesso mantém
OPERATIONAL_ERROR/EXECUTOR_FAILED e SKIPPED legítimos; a projeção prospectiva
`input_budgets` acrescenta código explícito INPUT_TOO_LARGE, S49_PROMPT_BUDGET,
PASS ou NOT_ATTEMPTED por etapa. A reabertura recompõe a projeção e rejeita
adulteração mesmo com recibo resselado. PASS é somente orçamento, não sucesso
de parser ou evidência científica. Nenhum primário é resumido, cortado ou dividido.

Fixture autoral de 7.707 caracteres, upstream simulado validado pelo parser:

| Etapa | Sem contexto | Com contexto curto | Resultado de orçamento |
| --- | --- | --- | --- |
| A05 | 13.153 | 13.505 | PASS |
| A06 | 11.202 | 11.554 | PASS |
| A08 | 20.240 | 20.592 | S49_PROMPT_BUDGET antes da chamada |

Esses números pertencem à fixture, não ao N1R. Outra fixture curta permite as
três etapas; Unicode com expansão JSON pode bloquear já A05. O suporte prospectivo
não comprova que o N1R real completará A08. Nenhum agente foi executado sobre N1R.
Não foram introduzidos processamento por seções, novo modelo ou mudanças de parser.

**Compatibilidade de artefatos:** os dois hooks mudam fingerprints correntes
herdados. Os 29 arquivos privados de PREPARE/INDEX anteriores permanecem intactos
e foram reabertos com as fontes originais preservadas. O verificador corrente
rejeita a mistura com PREPARATION_PLAN_MISMATCH, como exigido pelo contrato.
Não houve atualização retroativa de plano, recibo, decisão ou fingerprint.
Antes de um plano de execução real, falta uma admissão explícita da transição
de versões, com prova de equivalência das fronteiras não alteradas e vínculo
ao índice R1 existente. Não reconstruir R1 nem repetir PREPARE automaticamente;
não flexibilizar o verificador para aceitar qualquer software antigo.

A seleção editorial concreta N2/C1R foi proposta privadamente por blocos da página,
sem materializar HTML, snapshots ou offsets/hash inexistentes. Proposta: narrativa
institucional/background e notas científicas integrais; excluir falas diretas
com suas introduções e elementos administrativos. Falas institucionais são
excluídas por escopo uniforme; cobertura das falas externas continua sem prova
específica. Qualificadores e dados divergentes devem permanecer. Regras executáveis,
aquisição, direitos e PREPARE dependem de revisão e autorização próprias.

O restante desta seção preserva o diagnóstico anterior à implementação.

`s37_gcp.protocol.request` compara `len(normalized_title)+len(prepared_text)`
ao limite default de 4.000 codepoints. N1R preserva 60 + 7.647 = 7.707.
`s49.protocol.http_payload` chama esse gate com `Settings()` antes de substituir
as mensagens e verificar 16.000 caracteres no total de seus conteúdos serializados.
Os 256 tokens MiniLM são outro limite, resolvido pela multiconsulta, sem alterar
o primário. O mesmo construtor atende SIMULATED; não houve chamada de agente.
O diagnóstico atual montou somente A05 sem contexto: 13.241 caracteres de mensagens,
não uma requisição enviada nem comprovação de A06/A08.

| Alternativa | Decisão prospectiva |
| --- | --- |
| A: recorte editorial | Viável apenas após revisão representativa, direitos e novo snapshot/plano; não recortar para caber arbitrariamente. |
| B: adaptador prospectivo | Preferida para preservar N1R integral. Exige autorização própria: limite explícito de primário, identidade/fingerprint próprio, gates nos caminhos de execução e reabertura, teste do envelope completo mantendo parser e teto S49. |
| C: seções/consolidação | Aumenta chamadas e modifica unidade experimental; desproporcional antes de avaliar B. |
| D: substituição | Reserva se B não couber nos envelopes e A perder representatividade; decisão humana necessária. |

Não foi implementado bypass: aumentar somente 4.000 para 8.000 não comprova que
contexto e resultados upstream cabem em 16.000. Faltam envelopes downstream
admissíveis, sem fabricar resultados para o documento real. S37/S49 permanecem
intactos. Testes autorais verificam fronteiras 4.000/4.001 e 16.000/16.001.

Próximos gates: revisar regras e direitos de N2/C1R, autorizar snapshots e PREPARE
correspondentes; decidir tratamento de N1R; fechar seis posições e revisar um novo
plano EXECUTE_SIMULATED da ponte. INDEX R1 não concede essas autorizações.

## Transição governada dos artefatos PREPARE/INDEX

`extensions/governed_multi_query/transition.py` implementa
`p0-artifact-transition-v1` para a única fronteira histórica necessária ao
P0-B1-D. O perfil produtivo fixa exatamente o fingerprint do produtor e o hash de
uma exportação privada das fontes originais. Não há allowlist genérica nem regra
"software antigo é compatível".

O verificador extrai essa exportação em diretório temporário, rejeita links e
caminhos inseguros e executa, em processo Python isolado, os verificadores
PREPARE/INDEX originais. A prova registra planos, decisões, resultados, snapshots,
recibos, software, fontes e índice. Em seguida, o código corrente valida novamente
os registros, permissões, finalidade, isolamento, direitos e o índice pela
interface pública atual. Os hashes lógicos das duas verificações precisam coincidir.

O resultado fica em diretório privado separado e exclusivo. A reabertura repete
as duas verificações e detecta alterações mesmo que alguém ressele arquivos. A
projeção read-only devolve os quatro PreparedDocuments de consulta, R1 e seu índice,
sempre com `execution_authorization=false`; não cria Approval, plano de fase,
snapshot, embedding ou execução. Revogação ou expiração falham fechadas.

Em 30/10/2026, a verificação somente leitura dos artefatos existentes confirmou:

- produtor histórico `efd2b5564623b0dcc0a43916b30c0e0e9ce220f6cb48d31f5b455cded7c8fc15`;
- destino prospectivo `24fe219d3f1d7fe3e5f01b80b45e97756a2dd9a6090b809af1b7db482fda22b9`;
- plano de transição `f61dc5d093ebe7f1e6f45b9102ef68dc74875da1478e9137222eeb3f84c3a6e2`;
- quatro consultas preparadas, um contexto e o índice R1 existente
  `1439343f80e0cd508d334b7bd31447aca661aac7bfa3683b6f4f49def192cdc8`;
- nenhuma reconstrução de R1, chamada de agente ou autorização de execução.

Os fingerprints históricos S49 v18, functional_batch v1 e P0-A continuam ligados
às respectivas baselines. Fingerprints correntes descrevem o checkout local e não
substituem evidências históricas. Para um futuro EXECUTE_SIMULATED ainda faltam os
seis documentos fechados, decisões de direitos/fase atuais, plano completo, prova
de orçamento por etapa e aprovação humana específica. O vínculo de transição é
somente uma evidência de compatibilidade delimitada.

## Testes da composição

## A08: orçamento prospectivo v2 e aquisição editorial

`A08Policy()` opta por `governed-a08-budget-v2`, serializada no plano e na decisão
de fase. `InputPolicy()` v1 permanece 8.000/16.000; S37 mantém 4.000 como padrão.
V2 permite até 32.000 somente para `agent=summarization`, mantendo classificação e
extração em 16.000. A unidade é `sum(len(content))` das mensagens exatas: codepoints
Unicode do JSON já serializado, incluindo escapes. Não é contagem de bytes nem de
tokens. Executor e GraphPorts recebem explicitamente o limite A08 e exigem builder
prospectivo; LIVE o rejeita. Nenhum prompt/parser ou primário é modificado.

A projeção `input_budgets` v2 registra limite, consumo, unidade, versão e código;
a reabertura a recompõe. Bloqueios ocorrem antes de incrementar chamadas.
Fixture autoral de 7.707 caracteres com contexto curto produziu 13.505/11.557/20.598
caracteres para A05/A06/A08, todos dentro da política v2. Pequenas diferenças em
relação à medição histórica decorrem das identidades serializadas da fixture.
O executor sintético histórico seleciona o documento inteiro para A08: nesse caso
o parser continua rejeitando a saída acima de 1.200. Uma resposta autoral separada
selecionando uma sentença literal completa passou pelo mesmo parser. Não equivale
a execução N1R real ou qualidade científica.

Composição A08 dessa fixture: instruções 1.369, documento 7.772, classificação
952, extração 9.838, RAG 214, referências 154 e sintaxe/identidades 299. As categorias
de valores incluem seu escaping JSON; o residual fecha exatamente o envelope.
Evidências literais upstream repetem conteúdo primário: simplificar sua projeção
pode ser investigado prospectivamente, preservando vínculos e qualificadores.
Nenhuma remoção automática foi aplicada aos prompts históricos.

A receita local `aries-gcp-endpoint/guest/setup_vm.sh` configura `--ctx-size 32768`
e `--parallel 1`. S37 usa `max_tokens=1024`, seed 37 e temperatura 0. O tokenizer
generativo é o do GGUF fixado, não WordPiece. A reserva 4.096 incluindo reasoning
em S29 pertence a outro perfil histórico e não é presumida para S49/GCP.
P0-B2 precisa verificar runtime efetivo, template, tokens do envelope completo e
reserva reasoning/final; 32.000 caracteres não provam capacidade LIVE. Nenhum
endpoint foi consultado nesta tarefa.

N2/C1R responderam HTTP 200 e canonical esperado em aquisição delimitada; os HTMLs,
faixas, textos e atribuição permanecem privados. Recortes de 4.857/5.600 caracteres
preservam os temas/condições do plano e os resultados/ressalvas VARSS e amicacina.
Falas diretas são omitidas pelo escopo editorial aprovado; não se afirma proibição
automática OGL. A representação inclui OGL v3, com cobertura de terceiros não
demonstrada. Nenhum anexo ou outra fonte foi adquirido.

### Admissão prospectiva de `editorial_excerpt`

O bloqueio `CONTENT_SCOPE_REQUIRED` foi removido somente para a prova fechada
`p0-editorial-excerpt-admission-v1`. `validate_candidate` reabre a resposta
adquirida, verifica URL/versão/hash, aplica o mesmo `reviewed-editorial-ranges-v2`
e compara faixas completas, offsets, hashes, motivos, texto recomposto, omissões,
metadata e identidade do RawDocument. Direitos de armazenamento e permissões
USE_SNAPSHOT/PREPARE continuam obrigatórios. Os cinco escopos históricos não
recebem esse campo e não mudam.

N2 e C1R passaram por essa validação sem nova aquisição ou alteração textual.
Foram gerados planos PREPARE privados separados, com hashes lógicos
`39d9921e0d2b5b3d24906bb08a2053e238d3d13ca6d06c1dc98739b6d34e6905`
e `a9c0cb01860c7f7adb99f6ff5a1ee8f65599bd0c9cd42735dccf5033125e48fd`.
Eles são objetos para revisão: não há HUMAN_DECISION, PREPARE executado ou
autorização de INDEX/EXECUTE_SIMULATED. Rascunhos BLOCKED anteriores permanecem
históricos; o escopo nunca é renomeado para full_text.
O produtor fixado nos planos é `prospective_batch` corrente, fingerprint
`0ffdd2a5e0bd97dbdb2b4f7dc7a1cf074e9ba965bfc65e720a6559f61ccbd3cc`.
O destino prospectivo seria `governed_multi_query`, fingerprint corrente
`d71fdc94c66c2bc64a361871fedf2bc64e9a92064002cebd56385fc5ac185125`;
essa referência não é transição, decisão ou autorização de execução.
Uma materialização anterior ficou supersedida antes de aprovação quando o gate
de permissão privada da resposta passou a integrar o software; o diretório v2 é a
proposta final. Ambos permanecem sem autorização e sem execução.

A mudança de hooks altera o fingerprint corrente: a prova anterior de transição
permanece intacta e é rejeitada pelo verificador corrente. Um novo vínculo usa o
mesmo produtor/verificador histórico exato, revalida interfaces e preserva o hash
lógico da prova original. Ele continua sem autorização de execução. O futuro plano
de seis posições deverá consumir explicitamente esse vínculo e os recibos novos;
a projeção de elegibilidade sozinha não substitui `validate_base` nem Approval.

### Testes históricos da composição

`tests/test_governed_multi_query.py` usa somente fixtures autorais e TEST_ONLY:
grafo completo, fases erradas, origem real rejeitada por decisão de teste, limites,
rotas, adulteração mesmo resselada, concorrência, bundle incompleto e reabertura
sem execução. Extração HTML usa texto autoral. Regressões P0-A/P0-B1-T preservadas.
O encoder do teste de composição é substituído; não alegar embeddings reais dos
documentos selecionados. Resultados de execução e hashes: checkpoint em
[desenvolvimento](development.md#p0-b1-d--ponte-governada-local).
