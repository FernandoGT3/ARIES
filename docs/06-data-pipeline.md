# Pipeline de dados

Base: S1, pp.7–11. Responsabilidades e fluxo geral são conceituais; os contratos, estados e regras operacionais abaixo são **Proposed**. Não há pipeline executável.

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

Proposta de identidade: fonte e identificador externo, quando estável; alternativa por URL canônica e versão/hash do conteúdo, com regras específicas por fonte. Nenhuma fórmula universal de chave foi aprovada.

Deduplicação exata pode usar identidade/hash; deduplicação aproximada exige avaliação para não fundir documentos distintos. A mesma publicação em duas bases pode compartilhar identidade bibliográfica, mantendo as duas ocorrências de origem. Dois relatos do mesmo evento permanecem documentos distintos. Atualização na mesma URL pode criar versão nova.

Uma operação repetida deve retornar/reutilizar a identidade existente, sem criar novo alerta equivalente. Nova configuração/modelo gera nova análise com versão, não um novo documento fictício. Idempotência da entrega depende da identidade do candidato, decisão/versão e destino/canal; política e mecanismo de concorrência permanecem TBD.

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

Taxonomia, transições e persistência física: TBD. Estado do documento, da execução, da validação e do evento não devem compartilhar um único campo ambíguo.

## Erros, retries e retomada

Persistir tentativa e motivo. Timeouts/indisponibilidade podem permitir retry conforme política da fonte; credencial inválida ou contrato incompatível exige correção. Usar backoff e limites a definir; não insistir indefinidamente. Documento sem conteúdo utilizável deve ficar recuperável para inspeção. Não chamar falha de extração de “nenhum evento”.

Proposta: retomar da primeira etapa afetada e invalidar apenas saídas dependentes. Reprocessamento não apaga versões históricas nem reaproveita automaticamente aprovação humana. Filas distribuídas não são condição para implementar esse contrato lógico.

## Critérios do primeiro fluxo verificável

Uma fixture/fonte do piloto entra com procedência, gera versão preparada, produz classificação/extração auditável e conserva estados de erro. Repetição não duplica a entidade. O teste deve demonstrar rastreabilidade e tratamento de campos ausentes antes de qualquer notificação real. Critérios quantitativos e acesso às fontes: OQ-001, OQ-007 e OQ-008.
