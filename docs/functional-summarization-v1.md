# Sumarização funcional extrativa — S33-P

FR-006/A08, AO-04/AO-05: fatia experimental independente de A07 e de modelo.
Contratos S11/S12/S32 preservados. Runtime stdlib, sem nova decisão de stack/ADR.

## Método prospectivo

`extractive-baseline / sentence-en-v1`, fixado antes da demonstração real:
inglês declarado en/eng; até três sentenças, 1200 caracteres Unicode incluindo
separadores `\n\n`. Corpo primeiro. Segmentação em pontuação terminal seguida por
espaço/fim, fora de aspas e parênteses/colchetes/chaves. Abreviações
comuns e iniciais não encerram sentença. Cauda sem pontuação não é selecionada.
Aspas simples ASCII são delimitadores, exceto entre caracteres alfanuméricos ou
após palavra sem aspas abertas (possessivo).
Ordenação: quantidade decrescente de menções S32 completamente contidas, depois
offset crescente. Descartar duplicações textuais casefold e candidatos que não
cabem; nunca truncar. Reordenar os selecionados pela posição original. Se nenhum
couber, título completo de até 1200 caracteres como trecho alternativo.
Não há filtro por label, evento ou presença de entidade. Sem pesos calibrados,
paráfrase, junção de estudos ou alteração após inspeção dos oito documentos.

## Contratos e direitos

`Summarizer.summarize(PreparedDocument, ClassificationResult, ExtractionResult,
authorized=...) -> SummaryResult`. Autorização explícita é requisito do chamador;
o serviço real revalida direitos por artefato, hashes, origem e exclusões históricas
com o loader S32 somente leitura. Direitos desconhecidos/insuficientes no workspace
interrompem o lote antes de qualquer saída; não são inferidos pelo nome da fonte.

SummaryResult contém PreparedReference (inclui original/versão), hashes verificáveis
de classificação/extração, método/versão, estado, trechos literais com EvidenceSpan,
resumo concatenado e somente IDs lexicais/candidatos contidos nos trechos. IDs são
resolvidos contra a extração validada; não representam entidades clínicas normalizadas.
Contexto privado contém fonte/URL/datas e referência de direitos, sem modificar
ClassificationAttempt. result_id identifica inputs/método; result_sha256 cobre todo
o resultado. Timestamps/caminho de execução ficam no recibo, fora do resultado lógico.

Estados: SUMMARIZED, NO_SUITABLE_SENTENCE, UNSUPPORTED_LANGUAGE, TEXT_UNAVAILABLE,
TEXT_NOT_AUTHORIZED. Falha operacional/contrato produz PROCESSING_ERROR com resultado
nulo; entrada histórica inválida aborta o lote, sem produzir resumo fictício.
Negativas de autorização no port nunca retornam texto ou IDs de menções/eventos.

Integração reabre três arquivos S32 e verifica hashes/recibo, contexto e todos os
resultados contra Prepared e classificação; não chama extractor/classifier/preprocessor.
Saída exclusiva privada: results.json, summary.json e receipt.json; diretório 700,
arquivos 600. Replay somente da sumarização em nova pasta. Comandos e observações
reais em [development](development.md#sumarização-funcional-extrativa--s33-p).

## Limites

Trecho literal não garante cobertura ou fidelidade científica do resumo: atribuição,
referência anafórica ou refutação podem estar em outra sentença omitida. A estratégia
mantém qualificadores internos e frases entre aspas reconhecidas, mas não interpreta
discurso, não resolve entidades nem confirma eventos. Fragmentos/títulos podem ser
menos informativos; abreviações incomuns e apóstrofos ambíguos limitam segmentação.
Interface futura deve exibir as limitações e permitir abrir o documento original.
Sem referência humana, nenhuma métrica científica é validada. Priorização/A09 futura
não pode equiparar SUMMARIZED a elegibilidade para alerta. A07 pendente; P4 parcial,
P5-01 científico NOT STARTED, S24 PENDING/Ready=NO, guia NOT FROZEN, S19 UNRESOLVED,
S28 sem vencedor, S29 modelo decidido, S30 operacional bloqueado.
