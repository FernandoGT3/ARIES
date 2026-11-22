# TCC II — E1: catálogo consolidado do acervo (ChatGPT + E23 + S51-A)

**Status:** IMPLEMENTADO E VERIFICADO OFFLINE em 19/11/2026; importação real feita em diretório
privado. **Publicado** em `origin/main` em 22/11/2026 (commit `2d0aa4c`, regra de cobertura em
`d15c465`). Sem coleta externa, LLM, GCP ou alteração de registros selados.
Código em [`extensions/briefing_catalog/`](../extensions/briefing_catalog/), testes em
[`tests/test_briefing_catalog.py`](../tests/test_briefing_catalog.py). Base para o Briefing
ARIES ([E2](tcc2-e2-briefing-v1.md)). O pacote e o catálogo ficam em `data/` (fora do Git): o conteúdo dos reportes, dos
achados e o inventário são privados.

## 1. Auditoria do pacote exportado

Pacote `aries_chatgpt_export_2026-11-19.zip` (SHA-256 `ad60334e…7db924`), preservado em
`data/aries-chatgpt-export-20261119/original/` (somente leitura) e extraído com recusa de
caminhos externos, links simbólicos, extensões inesperadas e arquivos acima de 5 MiB.

| Verificação | Resultado |
| --- | --- |
| Integridade do ZIP | 20 entradas, 3,4 MB descompactados, `testzip` sem erro |
| `CHECKSUMS.sha256` | 19/19 conferem; nenhum arquivo a mais ou a menos |
| Manifesto | 18 arquivos com tamanho e hash coerentes (manifesto e checksums fora da própria lista, como declarado) |
| Esquemas | 11 reportes, 258 achados e 157 fontes com todos os campos esperados |
| IDs | únicos nos três conjuntos; `identity_key` das fontes única |
| Chaves estrangeiras | reporte↔achado↔fonte completas e recíprocas |
| Contagens declaradas | todas reproduzidas (reportes por completude, tipos de achado, DOI 42, PMID 21, URL 157, verificação, 55 fusões, 161 achados fora de reportes) |
| Identificadores | DOIs e PMIDs bem formados; nenhum DOI ou URL canônica repetido entre fontes |
| Alegações de gold ou anotação humana | nenhuma |

**Inconsistências e ressalvas registradas:**

- As 157 fontes vêm rotuladas `DOCUMENTO_PRIMARIO`, inclusive 148 não reverificadas; o catálogo
  as trata como referência externa com o status de verificação declarado.
- Os 26 snapshots documentais do pacote **não** são os 26 candidatos do corpus E23 congelado
  (identificadores diferentes); não são usados como E23.
- O manifesto e o catálogo de entradas citam arquivos de origem com o nome do responsável e IDs
  internos do ChatGPT: dados privados, nunca publicados.
- `generated_at` só existe para 23/10 (com execução automática registrada) e para as
  reconstruções de 14/11 (apenas data); nada é inferido para os demais.

## 2. Contrato do catálogo

**Entidades** (identidade `tipo:id`; payload determinístico com a lista de proveniência):

| Tipo | Origem | Classe de proveniência |
| --- | --- | --- |
| `CHATGPT_BRIEFING` | reportes exportados | `AUTOMATED_EXECUTION_CONFIRMED`, `RETROSPECTIVE_RECONSTRUCTION`, `REPORT_WITHOUT_EXECUTION_EVIDENCE` ou `NO_TEXT_RECOVERED`, derivada só de evidência presente no registro |
| `CHATGPT_FINDING` | achados exportados | `EXTERNAL_SYNTHESIS`, `EXTERNAL_RESEARCH_RECORD` ou `PRIMARY_DOCUMENT_EXCERPT_RECORDED` |
| `EXTERNAL_SOURCE` | fontes citadas | `EXTERNAL_REFERENCE`, com verificação `VERIFIED`, `PENDING` ou `FAILED` |
| `E23_DOCUMENT` | E23 reaberto pelo leitor canônico, impressão `67009260…` conferida | `PRIMARY_DOCUMENT_FROZEN_E23`, "seleção histórica, não coleta dos agentes ARIES" |
| `S51A_CANDIDATE` | inventário de 79 | `CANDIDATE_REFERENCE_NOT_ADMITTED` |

Cada entidade registra, quando aplicável: tipo de conteúdo, origem, referência ao reporte ou
documento, período coberto, data de publicação, data de geração com sua base, data de
recuperação, completude, verificação, direitos, SHA-256 de origem e o registro original. Material
do ChatGPT recebe sempre `EXTERNAL_MATERIAL_NOT_EVIDENCE_NOT_GOLD`. Direitos: material do
responsável é privado e interno; fontes externas guardam só metadados e URL.

**Vínculos** com base explícita:

- `CONTAINS`, `CITES` e relações de evento: afirmados pela exportação (`EXPORT_ASSERTED`);
- `SAME_DOCUMENT`: identidade exata com prioridade DOI > PMID > URL normalizada (esquema e host
  em minúsculas, porta padrão, fragmento e barra final removidos; consulta preservada; `http` ≠
  `https`). Título semelhante nunca une. Mais de um alvo, ou DOI/PMID divergente com URL igual
  (versões, notícia × publicação), vira conflito registrado, não vínculo;
- `SELECTED_AS_E23`: identificador interno comprovado (`candidate_id` do E23).

**Persistência:** SQLite de acréscimo (`catalog.sqlite3`; gatilhos recusam `UPDATE`/`DELETE`),
entidade por `(entity_id, payload_sha256)`. Reimportar o mesmo pacote não grava nada; conteúdo
alterado vira nova versão sem sobrescrever. Relatório de cada importação selado e conferido na
reabertura.

**CLI:** `python -m briefing_catalog audit | import | reopen | show | e23`.

## 3. Resultado da importação real (19/11/2026)

Estado privado `data/aries-catalog-20261119/`, importação `e54155ea…`:

| Item | Valor |
| --- | --- |
| Entidades | 528: 11 reportes, 258 achados, 157 fontes, 23 documentos E23, 79 candidatos |
| Vínculos | 481 (228 citações, 97 de conteúdo, 31 relações de evento, 102 de mesma identidade, 23 de seleção E23) |
| E23 ligado ao acervo ChatGPT | 23/23 documentos, 1 fonte cada: 10 por DOI+PMID+URL, 13 por URL |
| Conflitos de identidade | 0 |
| Inventário S51-A com fonte ChatGPT | 79/79 |
| Fontes sem vínculo com E23 nem com o inventário | 76 (70 pendentes, 6 verificadas) |
| Cobertura dos reportes (regra única, seção 3.1) | 35 fontes citadas em reportes; 2 processadas pelo ARIES; **33 não processadas** (1 delas ligada só a candidato S51-A) |
| Reimportação | `ALREADY_IMPORTED`, nada gravado |
| E23 congelado | byte a byte inalterado |

### 3.1 Regra única de cobertura (E2-F1)

[`metrics.py`](../extensions/briefing_catalog/metrics.py), usada pelo catálogo
(`python -m briefing_catalog coverage`), pelo Briefing e pelos testes:

- **citada em reporte:** citada pelo reporte ou por achado contido nele;
- **processada pelo ARIES:** vínculo `SAME_DOCUMENT` com documento do E23. Vínculo apenas com
  candidato do inventário S51-A não conta, porque candidatos não admitidos não foram analisados.

Reconciliação: a primeira leitura do E1 (32) contava só fontes sem vínculo com o E23 **nem**
com o inventário; a do E2 (33) contava as sem vínculo com o E23. A diferença é uma fonte
(plano regional de ação em AMR citado em 02/10, acesso falho) ligada a candidato S51-A e não
ao E23. Pela regra única, ela não foi processada: o denominador correto é 35 e o total, 33.
Nenhum registro de origem foi alterado.

Proveniência dos reportes: 23/10 execução automática comprovada; 30/10, 06/11 e 13/11
reconstruções de 14/11; 02/10, 09/10 e 16/10 texto completo sem evidência de execução; 25/09
parcial; 09/09 só menção; 11/09 e 18/09 só sínteses (sem texto).

**Leitura:** a ligação com o E23 vem quase toda dos registros de curadoria do inventário S51-A
(achados `DOCUMENT_EXCERPT`/`DOCUMENT_DISCOVERY`); só 2 documentos E23 aparecem nos reportes
semanais (09/10 e 23/10). A maior parte do que os reportes semanais citam não foi processada
pelos agentes ARIES.

## 4. Verificação

`tests/test_briefing_catalog.py`, 16 casos: normalização conservadora; auditoria com contagens
reproduzidas e recusa de hash adulterado, arquivo extra ou ausente, contagem divergente,
referência pendente, ID duplicado e alegação de gold; classes de proveniência; vínculos por DOI,
PMID e URL, recusa de `http`/`https`, de título semelhante, de DOI divergente e de alvo múltiplo;
seleção E23 por `candidate_id`; idempotência, versões sem sobrescrita, livro de acréscimo,
relatório adulterado recusado; CLI sem texto integral. Ruff e mypy sem problemas.

## 5. Limitações

- Vínculo é identidade bibliográfica, não verificação de conteúdo, disponibilidade ou direitos.
- Notícia sobre publicação e a publicação só se distinguem quando os identificadores divergem;
  `document_type` vem vazio na exportação.
- O catálogo não reexecuta agentes nem lê os resultados C0/C1/A09: isso é feito no E2 pelos
  leitores do portal.
- O E23 serve a desenvolvimento, demonstração e regressão, não a validação independente.
