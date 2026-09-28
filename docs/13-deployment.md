# Ambiente e implantação

## Situação atual

Não há aplicação executável, servidor, container, infraestrutura, CI/CD ou ambiente cloud. S1 recomenda arquitetura mínima e admite evolução posterior. O TCC não seleciona GCP, AWS, Azure, Docker, Kubernetes ou qualquer serviço gerenciado. Conhecimentos profissionais do autor não devem ser convertidos em decisões deste projeto.

## Alternativas de desenho — propostas desta consolidação

| Alternativa | Uso possível | Dependências / decisão |
|---|---|---|
| Execução local modular | Primeiro fluxo reproduzível com poucas fontes | Linguagem, armazenamento e recursos de inferência definidos. |
| Containers locais | Reprodutibilidade quando houver múltiplas dependências | Benefício concreto, imagens/versões e configuração documentados. |
| Máquina/serviço hospedado | Coletas recorrentes e acesso por equipe | Orçamento, identidade, rede, segredos, uso dos dados e operação. |
| Workers distribuídos | Concorrência/escala demonstradas por avaliação | Broker/estado, idempotência, observabilidade e recuperação. |

Nenhuma alternativa foi escolhida. Não produzir arquivos de deploy que aparentem um ambiente funcional antes da implementação e da decisão aplicável.

## Contrato futuro de ambiente

O item P1-01 deve definir versão da linguagem, dependências/lockfile, variáveis efetivamente consumidas, configuração de fonte, armazenamento mínimo e comandos reais de teste/execução. `.env.example` atual é apenas proposta comentada. Recursos de CPU/RAM/GPU dependem do modelo escolhido; não há capacidade numérica especificada.

Ambientes de desenvolvimento, avaliação e produção podem ter separação de dados/chaves se forem criados. Não existe ambiente de produção nesta versão. Uso de APIs cobradas precisa de orçamento e limites pertinentes à tarefa.

## Persistência, backup e operação

Formato de backup, recuperação, retenção, migrações, transações, escalabilidade e disponibilidade são TBD. Índice vetorial derivado pode ser reconstruído somente se documentos elegíveis e versões de transformação forem preservados; isso é meta de desenho, não procedimento implementado.

## Gates propostos

Antes de executar integração real: fonte habilitada e contrato testado. Antes de acesso por terceiros: autenticação/autorização e governança aplicáveis definidas. Antes de produção: avaliação empírica, critérios de qualidade/operação, responsáveis e recuperação comprovados. Esses marcos não implicam que publicação ou envio esteja autorizado por esta documentação.

Questões: OQ-003/OQ-004/OQ-012 a OQ-017. Decisão: ADR-011.
