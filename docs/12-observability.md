# Observabilidade

## Estado e objetivo

S1, Figura 1 e p.11, prevê auditoria e histórico. A especificação do pipeline é **Proposed**; nenhum backend de logs, métricas, traces ou alertas operacionais está configurado. S7/S8 implementaram registro JSON por execução da CLI local, com IDs, componente/versões, início/fim, duração, tentativa, estado, contadores opcionais e código de erro. Locks de persistência são failed_retryable, sem retries automáticos. LangSmith é OPTIONAL / OPEN, não implementado. Contrato e limites em [development.md](development.md). O objetivo é explicar o caminho de cada documento e detectar falhas sem confundir ausência de dados com ausência de eventos.

## Registros propostos

| Registro | Campos conceituais |
|---|---|
| Coleta | Fonte, consulta/janela identificada, instante, resultado, quantidade e cursor quando disponível. |
| Execução | Execution ID, documento/versão, etapa, componente/versão, início/fim, estado, tentativa, erro classificado. |
| Inferência | Modelo/prompt/schema/configuração, IDs de evidência, validade da saída, duração, uso/custo quando expostos. |
| Revisão | Versão avaliada, decisão, motivo, instante e referência ao responsável conforme acesso. |
| Notificação | Alerta/versão, canal autorizado, tentativa, estado de entrega, não duplicação e erro. |

Logs operacionais devem conter referências, não reproduzir documentos completos. Resultados e evidências pertencem ao armazenamento de domínio sujeito a acesso/retenção definidos. Não registrar segredos ou raciocínio interno oculto.

## Métricas candidatas

- Coleta: sucesso/falha por fonte, itens novos, versões, atraso conhecido e backlog.
- Preparação: conteúdo inutilizável, idioma, traduções e deduplicação.
- Análise: distribuição de rótulos, abstenções, saídas inválidas, evidências sem suporte e custo.
- Operação: tentativas, latência por etapa, fila lógica pendente e falhas permanentes.
- Revisão/entrega: tempo em revisão, correções, elegibilidade, entregas duplicadas evitadas e falhas de canal.

As métricas de qualidade científica precisam de referência humana; não são inferidas apenas de logs. Mudança de distribuição pode refletir notícias/fonte/modelo, sem demonstrar degradação por si só.

## SLOs e alertas operacionais

Volume, disponibilidade, atraso máximo, orçamento e limiares são **TBD**. Alertas de falha operacional são distintos dos alertas epidemiológicos de domínio. Para o piloto, propor relatório de execução simples antes de infraestrutura extensa, desde que suficiente para diagnosticar cada resultado. Ferramenta e retenção: OQ-014/OQ-015.

## Validação futura

Um teste de fluxo deve permitir localizar fonte, documento/versão, tentativa e saída sem buscar texto livre nos logs. Simular falha transitória, saída inválida e retry; verificar que o histórico permanece íntegro e sem segredo. A validação local de contrato e falhas tem testes em `tests/test_cli.py`; histórico de coletas/snapshots tem testes em tests/test_repository.py; fluxo analítico, retries e histórico durável de execuções continuam futuros.

## Ingestão PubMed — S9

ExecutionRecord v2 por fonte, inclusive zero registros, inclui contadores e estado
final. Recibos ligam execução a snapshots; eventos HTTP registram tentativas, código
sanitizado, tempo e correlação. Retentativas recuperadas não inflam error_count final.
Saída JSON stdout/stderr, sem email/chave ou documento completo. Não existe backend
ou histórico durável de execução. [Semântica e comandos](development.md).
