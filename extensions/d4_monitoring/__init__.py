"""D4 — ciclo de monitoramento local orquestrado em LangGraph (TCC II, FR-001/FR-012).

Demonstração funcional, não experimento científico: coleta (replay por padrão),
ingestão idempotente, admissão por direitos, análise determinística pelo grafo S42-M
(subgrafo inalterado), persistência de escrita única e repetição limitada de ciclos.
Sem LLM, GCP, notificações, processo permanente ou agendador externo.
"""

SCHEMA = "d4-monitoring-cycle-v1"
CONFIG_SCHEMA = "d4-monitoring-config-v1"
RUN_SCHEMA = "d4-monitoring-run-v1"
VERSION = "d4-monitoring-v1"
