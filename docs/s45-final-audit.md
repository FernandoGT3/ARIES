# S45-F — Auditoria final do conjunto corrigido

Auditoria offline em 23/10/2026. Nenhuma operação cloud, inferência, push ou CI
remoto. Alterações corretivas permanecem locais, sem reescrever os oito commits.

## Baseline Git e escopo

Branch `main`; fetch de origin efetuado; divergência origin/main...HEAD = 0/8.
Origin: `https://github.com/FernandoGT3/ARIES.git`.
Origin/main: `82c43d645bd8c413741b96c08a2357d68858ee19`.
HEAD: `297c30d2c63bed447d5ceabc737bbac18ef36f8e`.
Working tree inicialmente limpa; índice permanece vazio.

| Ordem | Commit | Entrega |
| --- | --- | --- |
| 1 | `6eeac93d1afc89423a6f9d04ca0307abee0aa6d6` | Fechamento documental S41 LIVE |
| 2 | `d16e15e1433db443cdaf4dbc85ce2da9207fecb1` | Classifier no LangGraph S44 |
| 3 | `81b7051880ade40a2e27d0393e2c40b31537e5b4` | Protocolo e gate de avaliação |
| 4 | `757a7d46ca607e990b9d70e0f91c4e58709b955d` | Checkpoint do guia S45-B |
| 5 | `ebf7277ff44756f0dd974bd9983d7985f5a5ee45` | Ponte de calibração S45-C |
| 6 | `921ef59f6aaa7f3ec0b2d97bcb9955401f529795` | Falhas e persistência S45-D |
| 7 | `ac1cac97081ca05c0fb9bc2ab7278507e0332202` | Consumo contextual S45-E |
| 8 | `297c30d2c63bed447d5ceabc737bbac18ef36f8e` | Fechamento offline S45 |

O diff completo contém 27 arquivos: AGENTS, ARCHITECTURE, CHANGELOG, README;
config/scientific-evaluation-metadata-v1.schema.json; docs/03-requirements,
10-evaluation, 14-roadmap, classification-annotation-protocol-v1, development,
langgraph-classifier-integration-v1, prospective-live-supervision-v1,
s45-calibration-readiness, s45-rag-consumption-plan, s45-relevance-guide-checkpoint,
scientific-evaluation-protocol-v1 e traceability (todos Markdown);
extensions/s44_m/{__init__,graph,persistence}.py;
extensions/s45/{__init__,calibration}.py;
src/aries/classification/scientific.py; tests/test_s44_m.py,
test_s45_calibration.py, test_s45_context.py e test_scientific_evaluation.py.

Foram examinados caminhos e 54 blobs distintos dos oito commits, inclusive
versões intermediárias. Nenhum arquivo privado, banco, peso, chave ou padrão de
credencial conhecido foi encontrado. Somente data/README.md está rastreado sob
data/. A inspeção não equivale a prova universal de ausência de segredos.
Quality conserva jobs quality/frontend, sem deploy ou mutação GCP; não foi acionado.

## Matriz técnica

| Item | Evidência | Resultado e limite |
| --- | --- | --- |
| S44 falhas | Grafo real com adapter/parser v2 e transporte simulado; preparação inválida, falhas downstream e retornos ausentes | Predecessores válidos preservados, falha explícita, dependentes SKIPPED; falha não vira label |
| Identidade e lineage | Reparse de Raw/Prepared/ClassificationResult e contratos downstream | Validação offline; não constitui qualidade científica |
| Persistência | Exclusividade 0700/0600, reabertura, concorrência controlada e diretório incompleto | Uma execução local por diretório; não exactly-once distribuído |
| Plano/resultado | Cenário e identidade divergentes rejeitados; regressão com proveniência adulterada e envelope recalculado | Lacuna reproduzida e corrigida por comparação explícita de proveniência |
| Tipagem | Mypy com MYPYPATH incluindo extensões e experimental | Corrigida variável reutilizada com tipos incompatíveis no validador; sem mudança de comportamento |
| Calibração | Source S25 reabre S24/S23/S22/S21; manifesto privado S45 idêntico | 60/60; 36 PubMed/24 ECDC; margens 21/18/15/6; nenhuma anotação humana |
| Gate legado | close_round aceita manifesto v1; agreement exige v2/v3 e versão histórica para PASSED | Fechamento operacional A/B possível após autorização; promoção científica bloqueada |
| RAG | S42 build/Retriever e S43 context/request/parse preservados | Sem segundo StateGraph, índice ou classificador; S44 retrieval_consumed=false |
| Históricos | S41 inspect com arquivos originais conferidos pelo mapa do plano; 24 envelopes S43 reabertos | Sem mutação ou nova observação administrativa |

A proposta mínima para a compatibilidade científica está em
[calibration-readiness](s45-calibration-readiness.md): decisão prospectiva e gate
específico, sem fingir manifesto v2/v3 ou alterar os limiares históricos. Não é
necessário para fechar submissões A/B, mas é obrigatório antes de promover a
calibração. Não foi implementado nem aprovado nesta auditoria.

## Preservação e riscos residuais

O mapa histórico S41 não possui arquivos modificados: o conjunto atual apenas
adiciona scientific.py e seu schema suplementar ao conjunto abrangido pelo plano.
O verificador original foi executado com todos os arquivos do mapa reconstruídos
do baseline Git e seus SHA-256 conferidos, sem modificar o plano ou desativar gates.
S43 conserva READY_NO_GENERATION, shutdown TERMINATED, loading 503 OBSERVED,
health/Bearer/model discovery VERIFIED e generation_calls=0. TERMINATED é a
observação histórica; não houve consulta GCP nesta tarefa.

Hashes não são assinaturas: um operador com escrita sobre todos os artefatos pode
substituir o conjunto. Reabertura não reexecuta agentes e não pode provar novamente
a origem causal de uma resposta; depende do plano confiável e da custódia privada.
A API de persistência aceita somente tipos concretos sintéticos; injeção de um
Classifier arbitrário na API de grafo não é sandbox de código hostil.
Diretórios incompletos exigem revisão, nunca retry automático.

A recuperação continua lexical, não semântica. Contexto recuperado não é evidência
literal do documento, e envio de contexto não comprova influência causal.
S41 LIVE não é LangGraph LIVE nem avaliação científica. Guia NOT FROZEN,
AWAITING_HUMAN_CHECKPOINT; revisores, direitos, independência e liberação humana
continuam pendentes. Não houve annotation, adjudication, agreement real, freeze,
gold ou promoção de P4/P5.

## Verificação e decisão

**GO_FOR_PUBLICATION_APPROVAL para o conjunto corrigido.**

2048 testes + 82 subtestes passaram em 251,07 s; 29 testes S44/S45 direcionados
aprovados. Ruff, mypy padrão e adicional S44/S45, compileall, 1407 links e diff
check aprovados. Frontend: 93 testes, typecheck/lint/format/build aprovados.
A primeira revisão automática de permissão expirou sem executar pytest; a
repetição permitiu o bind loopback necessário. Nenhuma falha ambiental pendente.
Resultados e comandos também registrados em development.md.
A aprovação deve incluir as correções locais S45-F, não somente os oito commits
anteriores. Nenhum push ou CI remoto está autorizado por este checkpoint.
