# Integração consultiva local — S38-P

**IMPLEMENTED / VERIFIED LOCALLY.**

Contrato de apresentação `functional-demo-integration-v1`, independente dos
bundles [S35](functional-integration-v1.md) e
[S37-P](functional-prospective-selection-v1.md). Extensão de FR-009, NFR-002/004/006/007
e AO-04/05; não implementa A10 nem promove A11 a serviço operacional.

## Arquitetura e compatibilidade

Browser → HTTP S38 → `Presentation(kind, directory)` → query S35 ou query S37-P.
Seleção explícita `HISTORICAL_S35` / `PROSPECTIVE_S37`; não existe autodetecção nem
conversão de bundles. Os caminhos são configurados pelo operador local na CLI,
nunca recebidos do navegador. Nenhum componente analítico é chamado.

[presentation.py](../demo/s38/presentation.py) usa inspect/show de origem.
[server.py](../demo/s38/server.py) reutiliza tratamento HTTP, CSP, respostas e
sanitização S36; o template HTML e CSS originais são lidos sem modificação.
O JavaScript S36 é servido até seu bloco de inicialização, cujo marcador único
é conferido; S38 instala seu controlador sobre os componentes textuais e detalhes
das cinco etapas existentes. Mudança futura desse marcador exige rever os testes
de assets. Não há cópia integral do frontend nem edição em `demo/s36/`.
Esta adaptação consultiva não exige nova ADR: mantém ADR-041 e contratos anteriores.

## Representação de apresentação

Todas as respostas de sucesso incluem `presentation_version`, `bundle_kind` e
`query_identity` (null no overview). `document` acrescenta `analysis`, o resultado
validado de origem, preservando identidade, versão, fonte, direitos, métodos,
etapas, erros, referências e timestamps. Somente URLs não seguras são substituídas
por null para apresentação; resultados persistidos permanecem intactos.

- S35: `query_identity=document_id`; o próprio contrato rejeita duplicações.
- S37-P: `query_identity=selection_key`; mesmo document_id em versões diferentes
  permanece separado. Não usar prepared_id ou posição da tabela como identidade.
- `overview` preserva summary/queue e acrescenta versão, identidade de consulta,
  prepared_id, descrição do resumo, decisão de classificação e necessidade de
  revisão aos itens. Queue associa referências por prepared_id não nulo.
- `evidence` mantém span/texto e referência de origem, acrescentando versão,
  etapa, qualificadores completos e resultado de prioridade associado.
- Falha antes da preparação: prepared_id=null, FAILED/SKIPPED e resultados nulos.
  Abstenção válida permanece distinta de falha; score null não vira zero.

As contagens vêm dos agregados validados; chaves ausentes são indisponíveis e não
ganham zeros artificiais. Os filtros são locais sobre a consulta carregada:
fonte, classificação/abstenção, estado de etapa, prioridade, revisão e identidade
ou versão. Seleção de origem limpa as vistas anteriores e invalida respostas
assíncronas obsoletas. Filtros não alteram a amostra ou executam análises.

As cinco etapas usam o explorador S36; detalhes e fila mostram origem/versão.
EvidenceSpan é recuperado por show com etapa/índice; Unicode semiaberto é calculado
e validado nos contratos, nunca no navegador. Qualificadores são texto seguro.
Ausência de evidência não é negativo científico. Score zero não demonstra ausência
de AMR; fila é futura/consultiva e alert_authorized=false permanece explícito.

## Operação e segurança

```sh
PYTHONPATH=src:extensions:. .venv/bin/python -m demo.s38.server \
  --historical-bundle "$ARIES_S35_OUTPUT" \
  --prospective-bundle "$ARIES_S37_OUTPUT" \
  --host 127.0.0.1 --port 8766
```

Abra somente o endereço local impresso. Ctrl+C encerra o servidor. As referências
originais, permissões e fingerprints precisam permanecer válidos. A interface não
contorna incompatibilidade ou regenera recibos. Os bundles continuam consultáveis
independentemente pela CLI S35/S37-P.

GET/HEAD: `/api/overview?kind=…`, `/api/document?kind=…&id=…` e
`/api/evidence?kind=…&id=…&stage=…&index=…`. Demais métodos são rejeitados.
Parâmetros exatos, sem duplicações, caminhos ou tipos implícitos. HTTP somente em
127.0.0.1; Host literal/porta e Origin estritos, sem CORS permissivo. Respostas
no-store, CSP restritiva, sem logs de URLs/IDs. Texto via textContent; links externos
somente http(s) seguros e navegação explícita. Sem fontes/CDNs/recursos externos.

Cada consulta de conteúdo reabre e valida direitos/integridade/software no contrato
respectivo, sem cache no servidor. Symlinks no caminho ou interior do bundle e
componentes `..` são rejeitados. Os verificadores originais conferem as referências
do recibo. Erros não incluem caminhos ou conteúdo parcial. A vista já carregada não
é apagada retroativamente por uma revogação externa; a próxima consulta é bloqueada.
Localhost não autentica usuários do SO nem oferece isolamento institucional.
Bundles grandes não são alvo desta demo: overview revalida cada detalhe e não é
um serviço otimizado para produção. A configuração não autoriza publicação de dados.

## Verificação

[Testes S38](../tests/test_s38_p.py): ambos os contratos, identidade/versões,
spies proibindo análise, falha pré-preparação, abstenção, score ausente/zero,
spans Unicode, qualificadores, fila, revogação, adulteração/recibos, software,
symlinks/traversal, Host/Origin, métodos e assets compartilhados.
Testes S36 existentes preservados; demonstração Chrome com strings maliciosas,
filtros, navegação desktop/móvel e comparação aos agregados consultivos.

Usados seis snapshots autorais S37 já materializados e um bundle sintético S35
existente em diretório de teste local. Não se reexecutou análise na demonstração;
somente testes unitários constroem resultados em diretórios temporários.
Dados, capturas, caminhos de execução e recibos ficam privados.
[Resultados e comandos](development.md#integração-consultiva-local--s38-p).

S19 UNRESOLVED; S24 PENDING/Ready=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente; OQ-009 aberta;
P4 parcial; P5 científico NOT STARTED. Sem GCP, LLM, oito documentos no frontend,
60 reservados, anotação, avaliação, RAG ou notificações.
