# Ambiente e implantação

## Situação atual

**Atualização S39-UI:** aplicação React/TypeScript em `frontend/`, Vite somente
em 127.0.0.1:5173 e proxy restrito para S38 em loopback. Build estático local,
sem servidor integrado de produção. CLI, VM experimental e registros históricos
abaixo mantêm seus escopos/datas; não descrevem ausência atual da consulta S38.
[Operação/limites](../frontend/README.md) e [ADR-042](15-decisions.md#adr-042--fundação-frontend-independente-e-consulta-s38).
Não usar Vite/preview como deploy público. Hospedagem same-origin, política de
acesso/autenticação, CSP e distribuição dependem de incremento autorizado.

**Registro histórico S8/S9:** havia CLI local em Python 3.12 com persistência SQLite LOCAL/DEV opcional, venv e testes offline (S8/ADR-015/016); comandos em [development.md](development.md). S9 configurou CI GitHub Actions (CI remoto VERIFIED para c9a0334; evidência em development.md). Naquele estágio não havia servidor, container, CD, infraestrutura ou ambiente cloud. S1 recomenda arquitetura mínima e admite evolução posterior. O TCC não seleciona GCP, AWS, Azure, Docker, Kubernetes ou qualquer serviço gerenciado. Conhecimentos profissionais do autor não devem ser convertidos em decisões deste projeto.

## Alternativas de desenho — propostas desta consolidação

| Alternativa | Uso possível | Dependências / decisão |
|---|---|---|
| Execução local modular | Primeiro fluxo reproduzível com poucas fontes | Linguagem, armazenamento e recursos de inferência definidos. |
| Containers locais | Reprodutibilidade quando houver múltiplas dependências | Benefício concreto, imagens/versões e configuração documentados. |
| Máquina/serviço hospedado | Coletas recorrentes e acesso por equipe | Orçamento, identidade, rede, segredos, uso dos dados e operação. |
| Workers distribuídos | Concorrência/escala demonstradas por avaliação | Broker/estado, idempotência, observabilidade e recuperação. |

A fundação de desenvolvimento local foi escolhida em ADR-014; a implantação do pipeline permanece aberta (ADR-011). Não produzir arquivos de deploy que aparentem um ambiente funcional antes da implementação e da decisão aplicável.

## Contrato futuro de ambiente

P1-01 define linguagem e persistência local; S9 acrescenta ferramentas de engenharia e ingestão explícita. Runtime sem terceiros; dependências de desenvolvimento fixadas. CLI PubMed consome NCBI_EMAIL/NCBI_TOOL/NCBI_API_KEY; não carrega .env. Banco tem caminho explícito por --database e schema 1. Configuração/limites estão em development.md. PostgreSQL é TARGET, sem instalação ou deployment. Recursos de CPU/RAM/GPU dependem do modelo escolhido; não há capacidade numérica especificada.

Ambientes de desenvolvimento, avaliação e produção podem ter separação de dados/chaves se forem criados. Não existe ambiente de produção nesta versão. Uso de APIs cobradas precisa de orçamento e limites pertinentes à tarefa.

## Persistência, backup e operação

Transações locais de save e reabertura de banco têm testes. Backup/restauração operacional, retenção, migrações para PostgreSQL, escala e disponibilidade permanecem OPEN. Índice vetorial derivado pode ser reconstruído somente se documentos elegíveis e versões de transformação forem preservados; isso é meta de desenho, não procedimento implementado.

## Gates propostos

Antes de executar integração real: fonte habilitada e contrato testado. Antes de acesso por terceiros: autenticação/autorização e governança aplicáveis definidas. Antes de produção: avaliação empírica, critérios de qualidade/operação, responsáveis e recuperação comprovados. Esses marcos não implicam que publicação ou envio esteja autorizado por esta documentação.

Questões: OQ-003/OQ-004/OQ-012 a OQ-017. Decisão: ADR-011.
