# Código-fonte futuro

Não há implementação nesta pasta. A tabela é um mapa **Proposed** para futuras tarefas, sem criar módulos vazios que pareçam funcionais. Linguagem e estrutura final: OQ-006/OQ-020.

| Caminho proposto | Responsabilidade | Referências |
|---|---|---|
| `src/collection/` | A01–A03; adaptadores de fontes | FR-001; catálogo de fontes |
| `src/preprocessing/` | A04 | FR-002; pipeline |
| `src/classification/` | A05 | FR-003; estratégia LLM; P4-01 |
| `src/extraction/` | A06 | FR-004; modelo conceitual |
| `src/normalization/` | A07 | FR-005; ontologia TBD |
| `src/summarization/` | A08 | FR-006; avaliação de resumos |
| `src/prioritization/` | A09 | FR-007; política TBD |
| `src/validation/` | A10 | FR-008; revisão humana |
| `src/presentation/` | A11 | FR-009; canais TBD |
| `src/retrieval/` | Corpus, chunks e recuperação | FR-011; RAG |
| `src/persistence/` | Interfaces de armazenamento | FR-010; backend TBD |
| `src/orchestration/` | Agenda, estado, dependências e retomadas | FR-012; transporte TBD |
| `src/domain/` | Contratos e regras compartilhados sem SDK de fornecedor | NFR-001/NFR-010 |

Consultar [AGENTS.md](../AGENTS.md) e [05-agent-system.md](../docs/05-agent-system.md) antes de implementar. Uma tarefa de classificação começa por verificar contratos, preparação e avaliação, não por presumir que esses caminhos existem.
