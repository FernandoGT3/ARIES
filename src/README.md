# Código-fonte

S34-P acrescenta `aries/prioritization/`: port/contrato, política de triagem,
reabertura S31–S33, fila JSON privada e CLI. [Método](../docs/functional-prioritization-v1.md).

S33-P acrescenta `aries/summarization/`: Summarizer/SummaryResult, baseline extrativa,
reabertura S31/S32 e CLI offline. [Método/limites](../docs/functional-summarization-v1.md).

S32-P acrescenta `aries/extraction/`: contratos, port Extractor, regras limitadas,
workflow somente leitura e CLI offline própria. [Método/limites](../docs/functional-extraction-v1.md).

Implementado em `src/aries/`: `contracts.py` (RawDocument/ExecutionRecord v1), `repository.py` (DocumentRepository), `persistence/sqlite.py` (adapter SQLite LOCAL/DEV) e `__main__.py` (validação/persistência opcional de JSON). S9 acrescenta collection/ (port, HTTP, parser e collector PubMed), ingestion.py (aplicação) e pubmed_cli.py (composition root). Contratos v2 compatíveis; Python 3.12 CONFIRMED e runtime biblioteca padrão, conforme ADR-014–019. S10 acrescenta RSS 2.0, rss_cli.py, primitivas HTTP comuns e requests tipados por collector; aplicação/repository são compartilhados. Comandos em [development.md](../docs/development.md).

S11/ADR-020 acrescenta preprocessing/ (PreparedDocument/Preprocessor/serviço/port), persistence/prepared_sqlite.py e prepare_cli.py. Raw e derivado têm arquivos SQLite distintos; sem dependência nova. A tabela indica módulos futuros, exceto collection/, preprocessing/ e persistence/ implementados parcialmente. Os caminhos foram ajustados ao namespace `aries`, sem criar pastas vazias. Contratos específicos de agentes serão adicionados nos milestones próprios; Foundation está encerrada em OQ-020.

| Caminho proposto | Responsabilidade | Referências |
|---|---|---|
| `src/aries/collection/` | PubMed/A02 e RSS/A01/A03 parcial Implemented; outras integrações futuras | FR-001; catálogo de fontes |
| `src/aries/preprocessing/` | A04 determinístico Implemented; detecção/tradução futuras | FR-002; pipeline |
| `src/aries/classification/` | A05 experimental: contratos, baseline, corpus, evaluation e serviço; validação científica pendente | FR-003; estratégia LLM; P4-01 |
| `src/aries/extraction/` | A06 | FR-004; modelo conceitual |
| `src/aries/normalization/` | A07 | FR-005; ontologia TBD |
| `src/aries/summarization/` | A08 | FR-006; avaliação de resumos |
| `src/aries/prioritization/` | A09 experimental parcial, S34-P | FR-007; política operacional Open |
| `src/aries/validation/` | A10 | FR-008; revisão humana |
| `src/aries/presentation/` | A11 | FR-009; canais TBD |
| `src/aries/retrieval/` | Corpus, chunks e recuperação | FR-011; RAG |
| `src/aries/persistence/` | Adapter SQLite implementado; PostgreSQL TARGET futuro, via port `repository.py` | FR-010; ADR-005/016 |
| `src/aries/orchestration/` | Agenda, estado, dependências e retomadas | FR-012; transporte TBD |
| `src/aries/domain/` | Contratos e regras compartilhados sem SDK de fornecedor | NFR-001/NFR-010 |

Consultar [AGENTS.md](../AGENTS.md) e [05-agent-system.md](../docs/05-agent-system.md) antes de implementar. Uma tarefa de classificação começa por verificar contratos, preparação e avaliação, não por presumir que esses caminhos existem.

S12/ADR-021 implementa classification/ e classification_cli.py (classify/evaluate),
sem dependência nova ou persistência analítica. Guia PROVISIONAL e comandos em docs.

S14/ADR-022 acrescenta annotation/ (manifesto, decisões individuais/adjudicação,
export cego e validação/bundle offline) e annotation_cli.py. Separado de classifier,
sem inferência, UI de A10, banco novo ou avaliação científica. Protocolo canônico em
[classification-annotation-protocol-v1.md](../docs/classification-annotation-protocol-v1.md).

S15/ADR-023 estende annotation/ com rights.py (permissões por artefato), selection.py
(pool curado → manifesto candidato determinístico) e review.py (closure/agreement e
guarda de versão semântica). ConsensusAdjudication preserva decisões originais;
annotation_cli.py select não coleta nem rotula. Corpus real/ciência ainda ausentes.
[Protocolo](../docs/classification-annotation-protocol-v1.md) é canônico.

S16/ADR-024 acrescenta historical_acquisition.py (coordenação de aquisição),
historical_pool.py (contratos/governança/relatório), historical_cli.py (acquire/inspect/
select) e annotation/replacement.py (reposição técnica pré-anotação). Reutiliza
clientes/parsers/preparação/repositories e sampler S15. Nenhum classifier participa
da construção do pool. Comandos/limites em
[development.md](../docs/development.md#aquisição-histórica--s16).

S17: [aries/reaudit](aries/reaudit/__init__.py) separa reconsulta temporal, licença
por artefato, ECDC HTML oficial limitado e funil/replay offline. CLI `python -m
aries.reaudit`, sem seleção/anotação. [Método](../docs/eligibility-reaudit-v1.md) e
[comandos](../docs/development.md#reauditoria-de-elegibilidade--s17).

S19: [aries/ecdc_capacity](aries/ecdc_capacity/__init__.py) separa parser de listagens,
execução governada e diagnóstico/replay. CLI opt-in acquire e report offline; nenhum
select. [Método](../docs/ecdc-historical-capacity-v1.md). Reutiliza direitos S18 e
sampler; overlay de origens não altera contratos brutos/preparados.

S20: [aries/calibration_capacity](aries/calibration_capacity/__init__.py) valida desenho
v2 e recompõe a vista S19; solver.py prova exatamente margens sobre células/componentes.
CLI offline em __main__.py escreve somente diagnóstico agregado, sem select/export.
[Contrato e limites](../docs/calibration-design-v2.md); nenhuma dependência nova.

S21: [aries/calibration_selection](aries/calibration_selection/__init__.py) contém
contrato/problema, selector.py (preferência com look-ahead e verificador), workflow.py
(recomposição, direitos, bundle privado) e __main__.py (diagnose/select/verify).
Reutiliza ranking_key extraída de annotation/selection.py sem alterar sua semântica.
Capacidade S20 permanece separada; não cria pacotes. [Método](../docs/calibration-selection-v2.md).

S22: [aries/annotation_packages](aries/annotation_packages/__init__.py) projeta/verifica
consulta interna A/B a partir da seleção S21. workflow.py reabre evidências, executa
verificador histórico com fontes conferidas e cria bundle privado exclusivo;
__main__.py oferece prepare opt-in/verify. Sem seleção, UI, anotação ou dependências
novas; contratos legados intactos. [Método](../docs/annotation-packages-v1.md).

## S23 — checkpoint e respostas

`aries.annotation.checkpoint`: binding/dossiê PENDING e decisão humana futura.
`aries.annotation.responses`: valida lote S22 por reviewer e reconstrói HumanAnnotation
com PreparedReference do mapping privado. `response_io`/`response_cli`: origens
históricas verificadas, criação exclusiva, replay e import futuro opt-in com histórico
explícito. [Contrato canônico](../docs/preannotation-checkpoint-and-response-integration-v1.md). Nenhuma resposta real em S23;
APIs CandidateManifest e evaluator não alterados.

## S24 — apresentação por reviewer

[reviewer_presentation](aries/reviewer_presentation/__init__.py): pacotes v2/plano privado,
ordens determinísticas A/B e verificador independente, sem gerar HumanAnnotation.
workflow.py reabre origens históricas e preserva I/O privado; __main__.py oferece
prepare opt-in, verify e verify-predecessor. [Contratos](../docs/reviewer-presentation-and-human-governance-v1.md).
Checkpoint S24 somente PENDING; import/decisão v2 requerem continuidade explícita.

## S25 — provisional_labeling/

Contratos/prompt, validação independente, I/O privado e CLI em
[provisional_labeling](aries/provisional_labeling/). Trilha machine-only separada
de HumanAnnotation; nenhum executor/provider selecionado ou label real gerado.
[Contrato canônico](../docs/provisional-machine-labeling-v1.md).

## S26 — machine_executor/

Port MachineExecutor em executor.py; schemas/gates/configuração em contracts.py;
benchmark finito em benchmark.py/config; proveniência em provenance.py; plano/selector
em selection.py e verificação independente em verification.py; workflow.py/CLI para
I/O privado. [Contrato](../docs/machine-executor-and-model-selection-v1.md). Nenhum adapter
real, dependência nova ou caminho para HumanAnnotation. provisional_labeling mantém
validação/import S25 sem alteração; driver atual rejeita dados e candidatos reais.

## Incremento S27

`aries/candidate_provisioning/`: método de aceitação v2, adapter CPU técnico,
configuração prospectiva, plano privado e verificador independente. Predecessor
machine_executor/ intacto. [Contrato e limites](../docs/machine-executor-candidate-provisioning-v1.md).

## S28 — benchmark local

`aries/model_benchmark/`: control (binding/âncora/serialização), transport (processo
CPU isolado), driver (somente fixtures congeladas) e verification (reabre raw outputs
sem seletor). Preserva módulos S26/S27 e não importa corpus humano para inferência.
[Contrato e limites](../docs/machine-model-benchmark-and-selection-v1.md).

## S29 — decisão do modelo e gates de prontidão

`aries/initial_model/`: decisão/perfil, Harmony, parser final, transporte isolado, adapter MachineExecutor, context gate e verificador S29. Infer aceita somente probe artificial opt-in. Geração A/B e integração de envelope S25 continuam bloqueadas; contratos antigos preservados.
[Contrato e limites S29](../docs/gpt-oss-20b-execution-and-readiness-v1.md).

## S30 — prontidão protegida

`aries/local_readiness/` contém aquisição integral, perfis prospectivos, transporte
cgroup/bubblewrap, tokenização, gates e reabertura independente. CLI operacional em
scripts S30 opt-in; nenhum novo adapter de passes reais, SDK ou mudança de contratos
S25/S29. [Contrato](../docs/gpt-oss-local-provisioning-v1.md).
