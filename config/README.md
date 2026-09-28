# Configuração local

A CLI recebe caminho do JSON e, opcionalmente, `--database CAMINHO_SQLITE`.
Sem essa opção apenas valida; com ela persiste em SQLite LOCAL/DEV. O diretório
pai precisa existir. Não há caminho padrão nem carregamento de `.env`/variáveis
de aplicação. Exemplos e códigos de falha em [development.md](../docs/development.md).

Limite de leitura: 1 MiB; versões local-validation-v1 / local-storage-v1 no registro.
O adapter aceita timeout SQLite (padrão 5 s), sem retries; testes usam 0 para lock.
Isso não define SLO ou política de fonte. PostgreSQL TARGET não está configurado.

Configuração de consultas, fontes, modelos e providers virá com seus consumidores.
Versionar parâmetros não sensíveis e atualizar `.env.example` apenas junto do
código que consuma cada nome. Não habilitar tecnologias-alvo por padrão.
