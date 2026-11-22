"""E3-B — piloto supervisionado com documentos reais do PubMed (TCC II).

Coordenação mínima sobre componentes existentes: coletor PubMed A02, ingestão ARIE/1,
grafo analítico S42-M (A04 → A05 → A06 → A08 → S34, determinístico), persistência de
escrita única do S39-P e livro de análises da D4. Este pacote só acrescenta perfil,
limites, verificação de identidade, deduplicação, direitos por documento, recibos e
reabertura. REPLAY é o modo padrão; LIVE exige autorização própria, vinculada ao hash
do perfil e de uso único. Sem LLM, GCP, alertas ou notificações. Demonstração funcional,
não validação científica.
"""

PROFILE_SCHEMA = "e3-pilot-profile-v1"
EXCLUSIONS_SCHEMA = "e3-pilot-exclusions-v1"
ACQUISITION_SCHEMA = "e3-pilot-acquisition-v1"
AUTHORIZATION_SCHEMA = "e3-pilot-live-authorization-v1"
RUN_SCHEMA = "e3-pilot-run-v1"
VERSION = "e3-pilot-v1"
