"""D4-S — execução agendada do ciclo D4 (TCC II, FR-012).

Camada mínima sobre a D4: perfil validado, horário previsto (slot) em segunda, quarta e
sexta pela manhã no fuso configurado, diário de agendamento de acréscimo, trava exclusiva
sobre o estado e uma execução D4 independente com ``max_cycles = 1`` por disparo.
Fica em pacote próprio para não alterar a identidade de software do núcleo D4.

Versão inicial: só replay da fixture autoral D4; ``LIVE_COLLECT`` é recusado. Sem LLM,
GCP ou notificações. Modelos de unidades systemd são apenas gerados, nunca instalados.
"""

PROFILE_SCHEMA = "d4-schedule-profile-v1"
JOURNAL_SCHEMA = "d4-schedule-journal-v1"
VERSION = "d4-scheduling-v1"

AUTHORED_FIXTURE = "tests/fixtures/d4/amr-news.xml"
AUTHORED_FIXTURE_SHA256 = "b93ef679e63aa9a9fb9e9807865a82bafc9a0a48d145432e58fdd72a6dc6be5e"
