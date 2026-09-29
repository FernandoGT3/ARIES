# Pipeline de dados

Base: S1, pp.7–11. Responsabilidades e fluxo geral são conceituais; os contratos, estados e regras operacionais abaixo são **Proposed**. S9 implementa PubMed e S10 valida RSS 2.0 no mesmo fluxo: coleta/parsing → RawDocument → validação → repository/SQLite. A CLI local de S8 permanece disponível; etapas analíticas abaixo continuam propostas. Ver [contratos v1](09-data-model.md#contratos-v1-da-fundação-local).

## Etapas e artefatos

| Etapa | Responsável | Entrada → saída | Condição/decisão |
|---|---|---|---|
| Catálogo/descoberta de fontes | Configuração + responsável pelo piloto | Candidato → ficha de fonte habilitada | Proposta operacional; termos, recorte e acesso conferidos. |
| Ingestion | A01–A03 | Consulta/configuração → documento e ocorrência de coleta | Identidade da fonte e resultado da tentativa preservados. |
| Raw storage | Persistência | Conteúdo permitido → referência imutável/versão | Retenção do conteúdo depende das condições de uso. |
| Deduplication | A04 + persistência | Identificadores/hash → vínculo repetição/versão | Duplicado não precisa perder a ocorrência de coleta. |
| Cleaning | A04 | Conteúdo bruto → texto limpo | Preservar números, negações, nomes e fonte. |
| Normalization textual | A04 | Texto → representação consistente | Diferente da normalização semântica de entidades. |
| Language detection / translation | A04 | Texto → idioma e versão traduzida se necessária | Original e transformação vinculados; tecnologias TBD. |
| Relevance classification | A05 | Texto preparado → pertinência/evidência | Rótulos finais TBD; erro não é negativo. |
| Entity extraction | A06 | Texto pertinente → menções/atributos | Trechos de suporte obrigatórios. |
| Event extraction | A06 | Afirmações → eventos candidatos | Não inferir confirmação nem agrupar por semelhança apenas. |
| Entity normalization / enrichment | A07 + recuperação opcional | Menções/contexto → conceitos/vínculos candidatos | Vocabulário e enriquecimentos devem indicar origem. |
| Summarization | A08 | Documento/análises → resumo | Citações, qualificadores e dados ausentes preservados. |
| Prioritization | A09 | Evidências/resumo → prioridade candidata | Critérios de S1, p.5; fórmula/threshold TBD. |
| Validation | A10 | Resultado/evidências → decisão/feedback | Segue prioridade candidata, como na Figura 1. |
| Persistence da decisão | Persistência | Decisão versionada → estado recuperável | Persistência também ocorre nas etapas anteriores. |
| Alerting / visualization | A11 | Resultado elegível → apresentação/registro de entrega | Canal e elegibilidade são decisões abertas. |

O exemplo de fluxo do pedido colocava validação antes de priorização. Aqui, a revisão final segue a Figura 1 de S1: **prioridade candidata → validação → notificação**. Checagens automáticas de formato/evidência continuam distribuídas pelas etapas. Essa diferença foi registrada na auditoria.

## Identidade, deduplicação e idempotência

**CONFIRMED e implementado no alcance local:** identidade interna document_id
independente da fonte; dupla externa (source_id, external_id) preferencial quando
conhecida; content_sha256 complementar e determinístico, nunca identidade primária.
Regras canônicas em [modelo de dados](09-data-model.md#persistência-local-da-foundation)
e ADR-016. Replay não duplica documento/snapshot, e nova coleta conserva seu instante.
Mudança de conteúdo/metadados exige novo token de versão; versões antigas permanecem.

Mesma fonte/ID externo resolve para identidade interna existente. Sem ID externo,
replay depende do ID interno fornecido. Mesmo hash em identidades diferentes não
funde documentos. Sem matching cross-source, semântico ou por embeddings em P1-01.
Republicações não constituem automaticamente evidência independente.

Nova análise/modelo deverá referenciar documento/versão existente, sem duplicar a
identidade documental. Isso é direção para fases analíticas, ainda não implementadas.
Idempotência de notificações depende de decisão/versão/destino e permanece futura.

## Lineage e metadados

Preservar cadeia fonte → aquisição → versão bruta → versão preparada → análise → trechos → evento candidato/resumo → prioridade → validação → apresentação. A recuperação RAG acrescenta IDs e versões dos trechos consultados. Cada transformação registra componente e configuração utilizados.

Tempos conceituais distintos: `published_at`, `collected_at`, `processed_at`, `event_time`, `validated_at`, `notified_at`. Um valor pode ser intervalo, data sem hora ou desconhecido; não converter indiscriminadamente tudo em um timestamp preciso. Para instantes conhecidos, UTC é proposta de representação interna; conservar timezone original quando fornecido.

## Status de processamento

Proposta operacional, independente do estado epidemiológico do evento:

| Estado proposto | Significado |
|---|---|
| pending | Etapa pronta/aguardando execução. |
| running | Tentativa em curso. |
| succeeded | Contrato da etapa atendido. Não significa afirmação científica confirmada. |
| failed_retryable | Falha transitória elegível a nova tentativa limitada. |
| failed_terminal | Falha que requer correção/intervenção. |
| needs_review | Saída incerta, conflito ou requisito de revisão humana. |
| skipped | Etapa não aplicável, com motivo explícito. |

Para a CLI existem succeeded/failed_terminal/failed_retryable e persistência local de documentos. Demais estados, transições e persistência de execuções do pipeline continuam TBD. Estado do documento, da execução, da validação e do evento não devem compartilhar um único campo ambíguo.

## Erros, retries e retomada

Persistir tentativa e motivo. Timeouts/indisponibilidade podem permitir retry conforme política da fonte; credencial inválida ou contrato incompatível exige correção. Usar backoff e limites a definir; não insistir indefinidamente. Documento sem conteúdo utilizável deve ficar recuperável para inspeção. Não chamar falha de extração de “nenhum evento”.

Proposta: retomar da primeira etapa afetada e invalidar apenas saídas dependentes. Reprocessamento não apaga versões históricas nem reaproveita automaticamente aprovação humana. Filas distribuídas não são condição para implementar esse contrato lógico.

## Critérios do primeiro fluxo verificável

Uma fixture/fonte do piloto entra com procedência, gera versão preparada, produz classificação/extração auditável e conserva estados de erro. Repetição não duplica a entidade. O teste deve demonstrar rastreabilidade e tratamento de campos ausentes antes de qualquer notificação real. Critérios quantitativos e acesso às fontes: OQ-001, OQ-007 e OQ-008.

## Execução técnica implementada em P2-01

Query/limites → ESearch (lista limitada de IDs) → EFetch em lotes → parser da fonte
→ RawDocument v2 → aplicação de ingestão → DocumentRepository → SQLite/recibos.
Erro/retentativa HTTP e finalização por fonte são explícitos. Busca vazia bem-sucedida
é distinta de resposta parcial/erro. Saves prévios sobrevivem a falhas posteriores;
replay aproveita identidade/versão conforme ADR-016. Nenhuma etapa linguística ou
inferência é executada. [Mapeamento](09-data-model.md#evolução-p2-01--contratos-v2)
e [reprodução](development.md) centralizam limites e comandos.


## Validação P2-02

RSSSource/FeedRequest → GET de feed → parser RSS 2.0 → RawDocument v2 → **mesmo
ingest()** → **mesmo DocumentRepository** → **mesmo SQLite/schema 1**. Nenhuma lógica
por source_id no consumidor. Requests específicos geram somente metadata pública
para ExecutionRecord; detalhes HTTP/XML permanecem nos adapters de coleta.

[Integração multi-fonte](../tests/test_multisource.py) verifica identidade composta,
mesmo hash/ID externo sem fusão, replay com novas observações e atualização sem
apagar versões. Falha posterior conserva saves anteriores e marca a execução.
Summary permanece original_text com escopo feed_summary; não é preparação, full
text ou análise. Raw/Object Storage = OPEN; SQLite salva apenas o mapeamento canônico.
