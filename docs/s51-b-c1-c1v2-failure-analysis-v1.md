# S51-B C1-v2 — análise das falhas dos ranks 2 e 4 e critério de diagnóstico v1

Estado: `ANALYSIS_ONLY / DIAGNOSTIC_CRITERION_PREREGISTERED / NO_REPROCESSING`.
Análise de 12/11/2026, feita só por leitura dos artefatos selados e por reconstrução
offline das requisições, sem inferência. Os resultados dos ranks 2 e 4 permanecem
exatamente como registrados. Este documento fixa o critério de seleção de execuções
diagnósticas **antes** dos resultados dos ranks 5–23.

## Rank 2 (`s51v2-sci-006`) — falha operacional sem envio

| Item | Fato |
| --- | --- |
| Desfecho | A05 `OPERATIONAL_ERROR`; A06/A08 `SKIPPED`; `calls = 0` no recibo S41 |
| Mecanismo | Timeout de `gcloud` na observação remota S42, executada dentro do guard do executor depois de `TRANSPORT_STARTED` ([registro](s51-b-c1-c1v2-rank2-sessions-v1.md)) |
| Camada | Orquestração operacional (driver), não modelo, prompt, parser nem pré-processamento |
| Situação | Corrigido para sessões futuras em `6906c88`; o desfecho do rank 2 continua selado |

Não existe nenhuma resposta do modelo para este documento na C1-v2.

## Rank 4 (`s51v2-off-007`) — A06 `INVALID_RESPONSE` (`INVALID_LITERAL_EVIDENCE`)

### Fatos comprovados

- **Entrada:** a requisição do A06 foi reconstruída offline a partir do documento
  congelado e do resultado selado do A05 (`relevant/TOPIC_AMR`), e o hash coincide
  com o selado (`f61443a4…`). Prompt de 1.645 tokens, sem contexto recuperado.
- **Saída:** 570 tokens de completion em 97,3 s. A resposta bruta não é persistida,
  por desenho da C1, e o conteúdo não pode ser recuperado.
- **Validador:** `s43_m.agents.span()` passa cada citação de menção e de evento pelo
  localizador S37-v2 (`locate`), que exige campo válido, citação não vazia e
  **ocorrência única** da substring no campo. Os três erros possíveis
  (`INVALID_EVIDENCE_SCHEMA`, `EVIDENCE_NOT_FOUND` e `EVIDENCE_AMBIGUOUS`) viram o
  mesmo `INVALID_LITERAL_EVIDENCE`, e uma única citação inválida rejeita a extração
  inteira. O subcódigo é recuperável pelo diagnóstico S49 (`failure()`), mas o
  runner C1 registra só o código agregado.
- **Texto** (1.955 caracteres, protocolo de levantamento de CRECC): as menções mais
  naturais ocorrem mais de uma vez como substring. Por exemplo: `CRE` 12×, incluindo
  dentro de `CRECC` e `CRE25`; `ECC` 5×, incluindo dentro de `CRECC`;
  `carbapenem-resistant` 5×; `carbapenemase genes` 4×; `Enterobacterales` 4×;
  `CRECC` 4×; `EU/EEA` 2×; `K. pneumoniae` 2×; `2019` 2×. Há um único caractere
  não-ASCII (U+2019 em "ECDC’s"), que chega ao modelo escapado como `’` no
  envelope JSON, e um espaço atípico em "K. pneumoniae ;".
- **Comparação:** os dois A06 válidos da C1-v2 (ranks 1 e 3) devolveram extração
  vazia (0 menções, cerca de 112–115 tokens). O rank 4 é o único caso em que o modelo
  tentou extrair conteúdo.

### Hipóteses, em ordem de plausibilidade

1. **Citação ambígua** (`EVIDENCE_AMBIGUOUS`): uma menção curta a uma entidade
   repetida. É compatível com a densidade do texto e com a comparação por substring.
2. **Citação não encontrada** (`EVIDENCE_NOT_FOUND`): normalização (apóstrofo,
   espaçamento), paráfrase ou conteúdo sem fundamento literal.
3. **Esquema da evidência** (`INVALID_EVIDENCE_SCHEMA`): campo inválido ou citação vazia.

Nenhuma delas é comprovável sem o subcódigo ou a resposta. Não há evidência para
atribuir a falha a alucinação.

### Classificação

| Camada | Avaliação |
| --- | --- |
| Pré-processamento | Sem defeito: o texto é fiel à fonte; o U+2019 é original |
| Parser e validador | Funcionaram conforme o contrato `s49-explicit-source-fields-v3` |
| Contrato e prompt | Fator estrutural provável: unicidade exigida, comparação por substring e rejeição integral tornam a extração difícil em textos densos em entidades, e o modelo tende a abster-se (extrações vazias) |
| Modelo | Gerou conteúdo que não satisfez o contrato; o mecanismo exato é indeterminado |

## Reprocessamento

| | A — diagnóstico complementar | B — condição nova | C — não reprocessar |
| --- | --- | --- | --- |
| O que é | Mesmos documentos, modelo, prompts, parser e configuração, em lote e registros diagnósticos próprios, separados da C1-v2 | Contrato do A06 alterado (por exemplo, offsets ou índice de ocorrência, ou rejeição parcial) | Manter os desfechos como definitivos |
| Custo | 1 boot e ≈15–20 min de VM para os falhos de todo o E23 | Novo produtor e reexecução dos 23 documentos (A06/A08 nos relevantes) | Nenhum |
| Esforço | Pequeno a médio: executor diagnóstico com seleção por documento e decisão sobre a captura da resposta | Grande: contrato, testes, prontidão, autorização | Nenhum |
| Reprodutibilidade | Alta: identidades iguais; temperatura 0 tende a reproduzir a falha, que é o objetivo | Própria da nova condição | — |
| Impacto metodológico | Nenhum na C1-v2, se rotulado diagnóstico e fora dos denominadores primários | Condição distinta; não pode ser somada à C1-v2 | Desfechos operacionais e de contrato relatados como tal |
| Comparabilidade com C0 | Inalterada | Exige comparação própria C0 × C1-v3 | Inalterada |

Rank 2: só A produz uma observação do modelo para o documento, e ela é diagnóstica,
sem substituir o desfecho primário. Rank 4: A recupera o **diagnóstico** (qual citação
e qual subcódigo), não uma extração válida. O A08 continuaria sem upstream válido.

## Critério pré-registrado

Ao final do E23 (rank 23 selado), serão elegíveis para execução diagnóstica todos os
documentos cujo desfecho primário tenha qualquer agente em:

- `OPERATIONAL_ERROR` sem envio (`calls` não incrementado na tentativa), ou
- `INVALID_RESPONSE`.

Ficam fora: abstenções, `SKIPPED` por upstream e extrações vazias válidas. As
execuções diagnósticas usam as mesmas identidades da C1-v2, registram documento,
hashes de entrada, parâmetros, identidade da execução e tentativas, e mantêm as
saídas originais intactas. Seus resultados nunca entram nos denominadores nem nas
métricas primárias da C1-v2 e são relatados em seção própria.

## Recomendação

1. **Continuar os ranks 5–23 agora**, sem mudança de protocolo, em pacotes A2.
2. **Diagnóstico depois do rank 23**, numa única sessão, pelo critério acima. Antes
   disso: decidir se a resposta bruta pode ser guardada em privado só para o
   diagnóstico, ou se basta registrar por citação a categoria, o tamanho, o número
   de ocorrências e o subcódigo do localizador.
3. **Condição B** só se o diagnóstico mostrar que o contrato do A06 é a causa
   estrutural e se a extração for objetivo do estudo.
4. Opcional e pequeno, só com autorização: o driver pode registrar em privado o
   subcódigo do localizador quando o parser rejeitar uma resposta, reutilizando
   `s49.diagnostics.failure()` e propagando a mesma exceção. Isso não altera
   saídas, tentativas nem o produtor, e enriquece o diagnóstico das próximas falhas.
