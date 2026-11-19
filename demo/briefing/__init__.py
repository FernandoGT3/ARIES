"""E2 — Briefing ARIES integrado (TCC II).

Agrega, de forma determinística e sem LLM, o catálogo E1 (acervo ChatGPT, E23 e inventário
S51-A) e os resultados selados já apresentados pelo portal (C0, C1-v2, C1-v3 e A09
consultiva), lidos pelos leitores existentes sem alterá-los. O registro é selado em partes,
reaberto pela conferência dos hashes e servido somente leitura ao portal. Sínteses do ChatGPT
continuam material externo: nunca evidência primária, gold ou resultado dos agentes.
"""

SCHEMA = "aries-briefing-v1"
VERSION = "aries-briefing-v1"
PARTS = ("overview", "periods", "archive", "sources")
