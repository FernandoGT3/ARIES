# S32-P — extração funcional experimental

FR-004/A06, NFR-002/004 e objetivo acadêmico AO-04: baseline determinística substituível
por um `Extractor`, sem dependências novas. Esta trilha demonstra engenharia em oito
documentos S31-P.1; não inicia o milestone científico P5-01 nem resolve a ontologia
OQ-010. A tarefa S32-P autoriza extrair de todos os labels: NO_RULE_MATCH não é
referência científica negativa. Contratos S11/S12 e S20–S30 permanecem intactos.

## Método prospectivo

`rule-extractor / limited-en-v1`, regras fixadas e testes sintéticos executados
antes da demonstração. Inglês declarado `en`/`eng`, campos normalized_title e
prepared_text separados. Sem tradução, NER geral, relações entre frases, LLM ou rede.
Vocabulário explícito em [rules.py](../src/aries/extraction/rules.py):

| Categoria | Vocabulário e normalização permitidos |
| --- | --- |
| microorganism | Escherichia coli, Klebsiella pneumoniae, Staphylococcus aureus, Acinetobacter baumannii, Pseudomonas aeruginosa (nome completo ou abreviação inicial com ponto); Salmonella (grupo, não espécie inferida) |
| antimicrobial | antibiotic(s), carbapenem(s), colistin, ciprofloxacin, penicillin(s), cephalosporin(s); plural mapeado ao singular |
| resistance | antimicrobial resistance, antibiotic resistance, carbapenem resistance/carbapenem-resistant, multidrug-resistant, blaKPC, blaNDM, mcr-1; menções, sem equivalência gene/fenótipo |
| one_health | human/humans → human; animal/animals/livestock/poultry → animal; environmental/wastewater/sewage → environment; contexto lexical, não relação AMR inferida |
| location | Brazil, France, Germany, Portugal, Europe; sem geocodificação/hierarquia |
| date | YYYY-MM-DD válido pelo calendário; datas parciais/naturais não reconhecidas |

Case-insensitive; limites excluem letras/dígitos/underscore/hífen adjacentes.
Menções repetidas têm offsets/IDs próprios. Sobreposição: ordem de início, maior
span primeiro, categoria/regra como desempate; apenas o maior trecho sobreposto
é conservado. Assim antibiotic dentro de antibiotic resistance não duplica menção.
IDs incluem hash do snapshot preparado, método/versão, regra/categoria e span.
Aliases são escolhas lexicais versionadas, não vocabulário clínico/ontologia aceita.

Eventos exigem correspondência de uma frase inteira com uma destas gramáticas:

- `[No / No evidence of / Possible / Suspected] [a/an] outbreak of <microrganismo completo> [was reported] [in <local>] [on <data ISO>]`;
- `<antimicrobial/antibiotic/carbapenem resistance> was [not] [possibly] detected [in <microrganismo completo>] [in <local>] [on <data ISO>]`;
- `Surveillance of <antimicrobial/antibiotic/carbapenem resistance> was [not] conducted [in <local>] [on <data ISO>]`.

Colchetes são opcionais. Ponto, exclamação, interrogação e quebra de linha separam
frases; frases interrogativas são excluídas. Abreviações com ponto são reconhecidas
como entidades, mas não suportadas nos eventos. Data impossível invalida esse evento.
Somente menções contidas na frase correspondente são relacionadas. Sem cláusula
gramatical completa não há evento, mesmo com a palavra outbreak ou um patógeno.
Um outbreak não recebe relação AMR automaticamente. Eventos são sempre
TEXTUAL_CANDIDATE_NOT_CONFIRMED, inclusive frases negadas e descrições de vigilância.
`negation`/`uncertainty`: explicit quando um marcador da gramática aparece, senão
not_detected; este último não significa certeza ou ausência semântica de negação.
Não interpreta atribuição, ironia, discurso indireto ou epidemiologia; cobertura
restrita pode produzir zero eventos em documentos reais, resultado válido.

## Contratos e integração

`ExtractionResult` contém PreparedReference exato e classification_sha256, método,
versão, menções e candidatos. Cada `Mention` contém ID, categoria, texto exato,
EvidenceSpan, alias normalizado e regra; origem/método herdados explicitamente do
resultado pai. Cada `CandidateEvent` acrescenta tipo, IDs relacionados, local/data
opcionais, qualificadores e estado. Ausência = NO_SUPPORTED_EXTRACTION; erro de
adapter/validação = PROCESSING_ERROR, result nulo e código operacional. Idioma
fora do recorte também pode não produzir extração, sem declarar ausência científica.
Serialização canônica inclui result_sha256; validate verifica referência, identidade,
texto/offsets, categorias e integridade dos vínculos. Port Extractor recebe preparado
e classificação contextual; não chama classifier.

`python -m aries.extraction` exige workspace S31-P, classification-run explícito,
history-root e diretório de saída novo. Reabre SQLite em mode=ro, usa decodificadores
existentes, confere direitos/identidades/fontes/lineage e exclusão histórica antes
de executar. Nenhum filtro por label. Não pode sobrescrever diretório de saída,
usar symlinks nem gravar dentro do workspace S31-P. Falha de direitos/proveniência
aborta o lote antes da escrita; falha de extração individual fica registrada.

Saídas privadas exclusivas: results.json com ClassificationAttempt original no
contexto e resultado próprio; summary.json com contagens e hash lógico; receipt.json
com timestamps e hashes das entradas, resultados e módulos do extrator. Os hashes
lógicos não incluem pasta/timestamp da nova execução; um replay usa outra pasta.
Hashes locais verificam consistência, não autenticidade externa ou verdade científica.
O schema de persistência é JSON experimental; nenhuma migração ARIE/ARIP.

Prontidão S30 NO, S24 PENDING/Ready=NO, guia NOT FROZEN, P4 parcial, P5 NOT STARTED,
S19 UNRESOLVED, gpt-oss-20b decidido, nenhuma anotação humana/avaliação científica.
Execução, contagens e checks em [development](development.md).
