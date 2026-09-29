# Segurança, privacidade e integridade

## Estado

S1 exige rastreabilidade e cuidado com erros no domínio de saúde pública. S2 exige regras de segurança, segredos e integridade científica. Os controles abaixo são **Proposed / Planned**; nenhuma auditoria de segurança, análise jurídica, implantação ou conformidade legal foi concluída.

## Fronteiras e ameaças

| Fronteira | Risco | Controle proposto |
|---|---|---|
| Fontes externas → coleta | Conteúdo malicioso, URL interna, redirecionamento e arquivos excessivos | Validar destinos/redirects, formatos, limites e timeouts antes da coleta. |
| Texto/RAG → LLM | Prompt injection e instrução maliciosa no documento | Separar instruções de dados, limitar ferramentas e não executar comandos do conteúdo. |
| Modelo externo | Exposição de conteúdo ou dados pessoais | Definir permissões de envio, minimização e condições do provedor. |
| Persistência/logs | Vazamento de credenciais, conteúdo sensível ou identidade | Menor privilégio, segregação de segredos, logs mínimos e controle de acesso. |
| Saída → notificação | Divulgação de dado inadequado ou afirmação sem validação | Política de elegibilidade, revisão, referências e registro da versão enviada. |

## Fontes públicas e uso de dados

Disponibilidade pública não elimina condições de acesso, privacidade ou direitos de reprodução. Registrar termos/licenças por fonte e, quando necessário, por documento. Separar metadados, texto integral e evidências curtas conforme permissões. Não contornar autenticação, controles de acesso ou bloqueios. Políticas de retenção, redistribuição, remoção e backup são TBD.

Documentos podem conter dados pessoais. O piloto deve definir o mínimo necessário e usar fixtures desidentificadas. Requisitos jurídicos/éticos específicos, inclusive eventual enquadramento de pesquisa, precisam de avaliação competente se o desenho os exigir; não há parecer anexado. Não inferir obrigação ou dispensa de aprovação ética apenas por se tratar de fonte aberta.

## Segredos e acesso

Credenciais ficam fora do código, datasets e logs, em variáveis de ambiente ou serviço de segredos escolhido. Versionar somente exemplos não sensíveis. Perfis de pesquisador, revisor e administrador são possibilidades, não sistema de autenticação implementado. Responsáveis, política de acesso e autenticação: OQ-012/OQ-015.

## Integridade científica

Manter documento e versão, evidência de cada afirmação, modelo/prompt/configuração e decisão humana. Não substituir a fonte pelo resumo gerado. Conservar incerteza e conflitos; permitir revisão e correção. Regras de [AGENTS.md](../AGENTS.md) aplicam-se a código, experimentos, dashboards e relatórios.

## Próximas definições

Resolver OQ-012/OQ-021/OQ-017 para uso/compartilhamento e atribuição de responsabilidades. Não há política de retenção numérica, chave de criptografia, provedor de identidade ou canal de incidente escolhido; todos são TBD.
