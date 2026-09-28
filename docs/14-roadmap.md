# Roadmap

## Estado e leitura

O TCC I documenta avanços conceituais; implementação e avaliação ficam para continuidade. As fases técnicas abaixo são **Proposed**, com IDs criados nesta consolidação. Dependências são de entregáveis, não de datas presumidas. Não existem tarefas de código concluídas neste pacote.

## Cronograma histórico de S1

Transcrição conferida visualmente da tabela da p.12. As marcações expressam planejamento do documento, não evidência de execução.

| Etapa | Meses marcados em 2026 |
|---|---|
| Levantamento bibliográfico | Abril e maio |
| Seleção de fontes | Abril e maio |
| Arquitetura, agentes e estudo de tecnologias | Maio e junho |
| Relatório de andamento | Junho |
| Desenvolvimento inicial e integração | Julho, agosto e setembro |
| Testes | Agosto, setembro e outubro |
| Análise e refinamento | Setembro e outubro |

O histórico recuperado contém uma versão com revisão em março–abril. Preserva-se a tabela do PDF como referência documental do cronograma recebido, sem inferir qual revisão foi aprovada. Cronograma atual e aprovação docente: OQ-019.

## Fases técnicas propostas

| Fase / item | Objetivo | Entregáveis | Dependências | Critérios de conclusão | Status |
|---|---|---|---|---|---|
| Phase 0 — P0-01: definição acadêmica/arquitetural | Consolidar conhecimento disponível | Este pacote, requisitos, ADRs, fontes, auditoria | S1/S2 e contexto recuperável | Conceito rastreável, propostas/lacunas explícitas; parecer docente registrado quando houver | Base documental criada; validação acadêmica TBD |
| Phase 1 — P1-01: contrato do piloto e ambiente | Tornar um primeiro incremento implementável | Recorte/fonte inicial, linguagem/versão, dependências, comandos, contrato mínimo de documento/execução e fixture permitida | P0-01; OQ-001/OQ-003/OQ-006/OQ-020 no alcance necessário | Uma configuração reproduzível e verificável, sem alegar conectores completos; escolhas em ADR | Open; próximo item técnico recomendado |
| Phase 2 — P2-01: ingestão mínima | Adquirir um tipo de fonte selecionado | Primeiro coletor, persistência mínima de bruto/metadados, histórico de tentativas | P1-01; acesso e uso confirmados | Fixture e integração autorizada demonstram origem, repetição sem duplicação e erro explícito | Planned |
| Phase 3 — P3-01: preparação | Produzir versão textual utilizável | Limpeza, deduplicação, tratamento de idioma e transformação rastreável | P2-01; idiomas do piloto | Casos de texto ausente, atualização, duplicação, datas e negação preservados | Planned |
| Phase 4 — P4-01: classificação | Avaliar relevância AMR/One Health | Guia de rótulos, baseline, classificador candidato, evidência e abstenção | P3-01; OQ-002/OQ-007/OQ-008; pequeno corpus rotulado | Contrato validado e métricas com denominadores; metas definidas antes de teste final | Planned |
| Phase 5 — P5-01: extração/normalização | Representar entidades e eventos | Menções ancoradas, eventos candidatos, ligação canônica quando possível | P4-01; OQ-010/OQ-020 | Testes de negação, local/data, ambiguidade e suporte; avaliação em amostra anotada | Planned |
| Phase 6 — P6-01: persistência completa | Expandir armazenamento mínimo | Contratos de análises, validações, evidências, versões e retenção | P2-01/P5-01; OQ-003/OQ-013/OQ-020 | Reprocessamento auditável; origem→resultado recuperável; estratégia de migração definida se aplicável | Planned |
| Phase 7 — P7-01: sumarização e experimento RAG | Testar síntese contextualizada | Baseline de resumo, rubrica; corpus/chunks/índice e comparação com RAG quando pertinente | P5-01/P6-01; OQ-005/OQ-007 | Avaliação de suporte, cobertura, recuperação e custo; decisão de manter/ajustar RAG baseada em evidência | Planned |
| Phase 8 — P8-01: prioridade candidata | Ordenar itens úteis | Política explícita, critérios/fatores e justificativas | P7-01; OQ-009 | Casos de teste e revisão do significado de prioridade, sem equiparar prioridade a confirmação | Planned |
| Phase 9 — P9-01: revisão humana operacional | Integrar decisão e feedback | Interface/fluxo mínimo de revisão, histórico e tratamento de correções | P6-01/P8-01; OQ-009/OQ-012 | Decisão vinculada à versão; reanálise não reutiliza aprovação silenciosa | Planned |
| Phase 10 — P10-01: dashboard/notificação | Apresentar resultados elegíveis | Visão de evidência/status e canal escolhido quando autorizado | P9-01; OQ-015/OQ-016 | Fontes/qualificadores visíveis; falha/duplicação de envio tratadas e testadas | Planned |
| Phase 11 — P11-01: avaliação integrada | Medir utilidade do protótipo | Experimento final, métricas, análise de erros e limitações | Protocolo RR-007; componentes em escopo; corpus separado | Relatório reproduzível com resultados reais e feedback quando obtido | Planned |
| Phase 12 — P12-01: robustez para operação | Evoluir além do piloto conforme necessidade | Segurança/operação, backup/recuperação, monitoramento e escala necessários | P11-01; responsáveis e metas OQ-012/OQ-014/OQ-015 | Critérios de operação demonstrados; produção explicitamente decidida | Future / fora da entrega documental |

Persistência mínima começa em Phase 2; Phase 6 a amplia. Revisão humana e avaliação de amostras começam antes das fases de interface e avaliação integrada. Não deixar segurança, proveniência, controle de erro e testes para o fim. RAG não bloqueia o baseline de classificação nem a primeira sumarização.

## Como escolher a próxima tarefa

Para uma solicitação sobre classificação, abrir P4-01, FR-003 e a especificação A05. Verificar P1/P2/P3 e corpus/rotulagem. Se não estiverem prontos, informar a dependência concreta e executar o incremento prévio autorizado que a resolva; não inventar módulos existentes ou dados rotulados.

O próximo passo natural é **P1-01**, focado no contrato do piloto: selecionar uma fonte inicial dentre as priorizadas, fixar recorte e formato mínimo, decidir linguagem/ambiente e estratégia mínima de persistência, então estabelecer fixture e comandos reproduzíveis. A consolidação atual não executa essa implementação nem escolhe silenciosamente a fonte.

## Atualização de status

Ao concluir um item, registrar arquivos, decisão, comando/experimento realizado e resultado. Não marcar fase inteira concluída por um único teste parcial. Prazos atualizados e responsáveis devem ser definidos com o autor/orientação; datas de julho–outubro do PDF não se deslocam automaticamente para o calendário atual.
