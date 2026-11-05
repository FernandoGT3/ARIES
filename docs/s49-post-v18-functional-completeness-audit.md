# Auditoria de completude funcional após S49 v18

**HISTORICAL POST-V18 AUDIT / CURRENT STATUS UPDATED AFTER P0-B2 V8.** Esta
auditoria original usa código, entrypoints, testes e execuções registradas;
presença em arquitetura ou roadmap não basta. `IMPLEMENTED` significa componente
executável no alcance indicado,
`PARTIAL` significa uma fatia real com integração/abrangência pendente, `PLANNED`
significa especificação sem fluxo funcional correspondente e `BLOCKED` indica que
um gate externo impede a demonstração exigida.

> Atualização de 05/11/2026: P0-B1-D concluiu a integração offline governada de
> seis documentos reais e P0-B2 v8 concluiu uma sessão LIVE autoral posterior,
> seguida de Recovery A. A matriz corrente das sete frentes do TCC II, os limites
> científicos e a sequência mínima estão no
> [fechamento P0-B2 v8](p0-b2-v8-technical-closure.md). A tabela histórica abaixo
> permanece como fotografia da auditoria imediatamente após S49 v18.

## Matriz TCC I versus evidência atual

| # | Requisito e componente | Código, interface e testes | Evidência observada | Estado e limite | Menor incremento acadêmico |
| ---: | --- | --- | --- | --- | --- |
| 1 | FR-001; coleta de notícias, ciência e fontes oficiais | `aries.collection.pubmed/rss`, `aries.pubmed_cli`, `aries.rss_cli`; `test_pubmed*`, `test_rss*`, `test_multisource` | PubMed e RSS/ECDC têm smokes reais separados e replay; não há catálogo amplo nem scheduler | **PARTIAL** | manifesto de fontes/direitos e execução limitada das três classes de fonte |
| 2 | FR-002; preparação e deduplicação | `aries.preprocessing`, `PreparationService`, repositories; `test_preprocessing`, `test_preparation_service`, `test_prepared_repository` | limpeza conservadora, idioma declarado, identidade e replay; sem tradução e sem dedupe semântico/cross-source completo | **PARTIAL** | conectar entradas admitidas e congelar regra de grupos/versões para os 30 |
| 3 | NFR-001/010; orquestração LangGraph | `s42_m.graph`, overrides S44/S48/S49, `python -m s49.operational_driver`; `test_s42_m`, `test_s44_m`, `test_s48`, `test_s49` | mesmo StateGraph demonstrado offline e A05/A06/A08 LIVE na v18 | **IMPLEMENTED** no escopo experimental | runner governado para lote admitido sem criar segundo grafo |
| 4 | FR-003; A05 classificação | contratos/baseline em `aries.classification`; portas S44/S49; testes de classificação, rotas e parser | baseline real offline, S41 isolado e A05 LIVE válido no grafo v18 | **IMPLEMENTED** em engenharia; ciência pendente | executar Protocolo A com referência controlada/compatível e documentos operacionais |
| 5 | FR-004; A06 extração | `aries.extraction`, `s49.protocol`; `test_extraction`, gates A06 de `test_s49` | regras offline e A06 LIVE válido v18, quatro menções e um evento | **IMPLEMENTED** em engenharia; cobertura limitada ao schema S32 | benchmark controlado de spans/omissões e eventual referência humana condicional |
| 6 | FR-005; normalização | `s47.normalization`, nó opt-in S47/S48; `test_s47` | vocabulário lexical local e lineage verificados offline | **PARTIAL** | ampliar apenas os termos necessários ao corpus admitido e registrar UNKNOWN/AMBIGUOUS |
| 7 | FR-006; A08 sumarização | `aries.summarization`, `s49.protocol`; `test_summarization`, `test_s49` | baseline extrativa offline e seleção extrativa orientada por LLM válida na v18 | **IMPLEMENTED** em engenharia; utilidade não avaliada | casos controlados de negação/contexto e rubrica humana somente se viável |
| 8 | FR-011; recuperação lexical | `s42_m.retrieval.Retriever`; `test_s42_m`, `test_s43_m` | FAISS lexical local, prova independente e replay offline | **IMPLEMENTED** como baseline | incluí-la como condição comparadora, sem confundir com semântica |
| 9 | FR-011; embeddings e FAISS semântico | `s48.embedding`, `s48.retrieval.SemanticRetriever`; `test_s48` | MiniLM/ONNX 384D e FAISS reais demonstrados localmente, com hashes e limites | **IMPLEMENTED** offline | construir índice somente com fontes autorizadas e sem vazamento do conjunto avaliado |
| 10 | FR-011; injeção/consumo RAG | `s48.graph`, envelope e parser S49; testes de acesso/citação e v18 | v18 comprova contexto recuperado, enviado, citado e validado; benefício causal ausente | **IMPLEMENTED** tecnicamente | experimento pareado opcional com contrato próprio; manter as quatro observações separadas |
| 11 | FR-007; A09 priorização consultiva | `aries.prioritization`, `s47.priority`; `test_prioritization`, `test_s47` | baseline conservadora e `NEEDS_HUMAN_REVIEW` offline, sem alerta autorizado | **PARTIAL** | projeção explicável sobre resultados admitidos; sem chamar score de risco calibrado |
| 12 | FR-010/NFR-002/004; persistência e rastreabilidade | repositories e persistências S44/S47/S48/S49; CLIs de reopen/query; testes de tamper, concorrência e reabertura | recibos privados, hashes, checkpoints e consulta sem reexecução comprovados | **IMPLEMENTED** local/experimental; não é serviço distribuído | consolidar uma projeção versionada do lote real para API/portal |
| 13 | FR-009; portal de resultados | `frontend/`, `demo/s36/server.py`; `test_demo_ui` e testes Vitest de dashboard/documento/evidência/triagem | interface responsiva e contratos sobre projeções S35/S37; ainda não consome o lote integrado pós-v18 | **PARTIAL** | adapter read-only para a projeção persistida do lote autorizado |
| 14 | FR-008; feedback humano autenticado/auditável | contratos/CLIs privados de anotação e reviewer packages; portal bloqueia escrita e alertas | governança de anotação existe offline; não há identidade/autenticação e endpoint de feedback do portal | **PARTIAL** | registro append-only autenticado de decisão posterior, sem bloquear pipeline ou treinar automaticamente |
| 15 | FR-001–011; fluxo integrado com documentos reais autorizados | componentes acima existem em trilhas separadas; S47/S48 demos autorais e v18 autoral | coleta real e análise real foram demonstradas separadamente; não há lote real autorizado atravessando toda a esteira | **BLOCKED** por admissão/direitos e integração | admitir pequeno lote real, executar uma vez, persistir e consultar sob Protocolo A |

Nenhum item é promovido por documentação conceitual. A classificação acima também
não rebaixa componentes válidos: separa implementação de engenharia, integração
com dados reais e validade científica.

## Menor roadmap demonstrável para o TCC II

1. **Admissão e manifesto.** Selecionar os 30 prospectivos, ou subconjunto menor
   justificado, por fonte e critérios observáveis; verificar direitos, versões,
   grupos de duplicação e campos permitidos. Congelar hashes antes da análise.
2. **Ponte de ingestão.** Reutilizar PubMed/RSS e `PreparationService` para produzir
   os mesmos contratos consumidos pelo runner. Documentar comunicações oficiais
   que já chegam por RSS e lacunas que exigem entrada manual governada.
3. **Execução funcional.** Usar o StateGraph existente para preparação,
   A05/A06/normalização/A08, retrieval semântico e A09 consultivo. Preservar
   recuperação, contexto incluído, acesso, citação e evidência primária como campos
   distintos. Baseline e modo experimental usam snapshots idênticos.
4. **Persistência e consulta.** Reabrir resultados sem reprocessar, gerar projeção
   sanitizada e servi-la pela API read-only existente. Portal mostra documento,
   evidências, status, limitações e candidatos; `alert_authorized=false` permanece.
5. **Protocolo A.** Executar casos sintéticos controlados, testes contratuais,
   baseline e cobertura operacional dos documentos reais. Calcular métricas de
   acerto apenas onde houver referência elegível; relatar os demais como execução,
   conformidade, latência, falha e análise qualitativa limitada.
6. **Feedback posterior.** Adicionar a menor identidade e registro append-only de
   revisão sobre resultados já persistidos. O pipeline não aguarda feedback, e
   feedback não altera pesos/prompts automaticamente.
7. **Protocolo B condicional.** Discutir com o orientador; só executar após pessoas,
   guia, direitos e condições institucionais. Ausência de B não invalida A.

Recuperação lexical permanece baseline e FAISS semântico permanece entrega funcional.
Benefício de RAG requer comparação própria. A09 é ranking/encaminhamento consultivo,
explicável e revisável, nunca risco epidemiológico calibrado sem referência.

## Critérios objetivos de conclusão acadêmica

O escopo funcional pode ser considerado demonstrado quando houver evidência de:

- pelo menos um lote de documentos reais com direitos e manifesto congelado,
  atravessando coleta/entrada governada, preparação e o grafo existente;
- resultados reproduzíveis de A05/A06/A08, estados de falha/abstenção e versões de
  modelo, prompt, parser, índice e configuração;
- hashes ligando fonte, snapshot, evidências literais, execução, checkpoint e
  resultado, com reabertura sem nova análise;
- retrieval lexical/semântico registrado separadamente de contexto enviado,
  consumido/citado e evidência documental;
- A09 consultivo com justificativa e `alert_authorized=false`;
- projeção persistida consultável no portal com evidências e histórico;
- feedback posterior autenticado e auditável demonstrado sem bloquear a execução;
- Protocolo A executado e relatado com denominadores válidos para cada classe de
  referência, sem F1 sobre documentos reais não rotulados;
- limitações científicas, direitos, falhas e vieses documentados;
- Protocolo B especificado como condicional, sem falso freeze, agreement ou gold.

S49 v18 satisfaz convergência técnica para uma entrada autoral, mas não satisfaz
sozinho esses critérios. Em sentido inverso, a conclusão acadêmica honesta do
Protocolo A não fica indefinidamente condicionada à disponibilidade de especialistas.
