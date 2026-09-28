# Testes

A fundação usa `unittest` da biblioteca padrão de Python 3.12. Na raiz, após criar
`.venv` conforme [development.md](../docs/development.md):

```sh
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
```

`test_contracts.py` verifica proveniência, texto/hash, ausências, datas, imutabilidade
e consistência de execuções. `test_cli.py` verifica sucesso e erros de entrada,
limite de tamanho, persistência opcional e registros sem conteúdo bruto.
`test_repository.py` cobre schema, roundtrip, identidade, replay, versões, coletas,
reabertura, fontes distintas, corrupção, lock e rollback. São 44 testes offline,
sem rede, credenciais ou dependências externas. Não medem qualidade científica.

A tabela abaixo descreve verificações futuras, conforme os componentes sejam implementados.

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

A pasta `tests/fixtures/` contém uma fixture sintética de contrato e seu README de procedência. Fixtures de fontes reais dependem da escolha e das condições de uso da fonte. Fixtures sintéticas devem ser identificadas; não são evidência científica nem benchmark de desempenho real. Mudanças apenas documentais pedem revisão de links/consistência, não testes de runtime artificiais.

Todos os bancos são temporários e usam sqlite3 padrão. IDs externos dos testes são
sintéticos, não PMIDs reais; nenhum collector/API está simulado como implementação.
Testes verificam idempotência local de documentos, não entrega exactly-once nem
capacidade/confiabilidade de produção. Testes de contratos anteriores foram preservados.
