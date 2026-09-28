# Testes futuros

Não há suíte executável nesta versão. Framework/comandos: TBD no P1-01. Este arquivo descreve o que será necessário verificar quando houver comportamento implementado.

| Categoria | Casos relevantes |
|---|---|
| Unidade | Parser, campo ausente, data/precisão, negação, normalização e deduplicação. |
| Contrato | Envelope de agente, saída estruturada válida/inválida, evidência e estados de erro. |
| Integração offline | Coleta simulada/fixture → persistência → preparação → análise com origem preservada. |
| Repetição/retomada | Reingestão e retries não duplicam entidades/entregas; versões novas não apagam antigas. |
| Domínio | Infecção sem AMR explícita, gene versus fenótipo, datas de publicação/evento e relatos duplicados. |
| Segurança | Documento com instrução maliciosa não muda tarefa; segredos não aparecem em logs. |
| Integração real | Fonte/modelo externos somente opt-in, com credenciais fora do Git e orçamento/escopo definidos. |
| Avaliação científica | Corpus, partições e rubricas definidos em `docs/10-evaluation.md`; não equivale a teste unitário. |

Criar fixtures pequenas e permitidas em `tests/fixtures/` quando houver fonte/contrato selecionados. Essa pasta ainda não existe. Fixtures sintéticas devem ser identificadas; não são evidência científica nem benchmark de desempenho real. Mudanças apenas documentais pedem revisão de links/consistência, não testes de runtime artificiais.
