"""E1 — catálogo consolidado do acervo ARIES (TCC II).

Importa, de forma explícita e idempotente, o pacote exportado do histórico de monitoramento
do ChatGPT e o vincula, por identificadores verificáveis, ao corpus congelado E23 e ao
inventário S51-A. Não coleta nada externamente, não usa LLM e não altera registros selados.
Sínteses do ChatGPT são material externo: nunca evidência primária nem gold dos agentes.
"""

CATALOG_SCHEMA = "aries-catalog-v1"
IMPORT_SCHEMA = "aries-catalog-import-v1"
VERSION = "briefing-catalog-v1"

E23_FINGERPRINT = "67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89"
