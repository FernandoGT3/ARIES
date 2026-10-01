# P4-01 — tarefa e guia experimental de relevância

**Task:** aries-document-relevance; **task_version:** relevance-task-v1.
**Label guide:** relevance-guide-v1. **Status:** S15 — decisão metodológica do TCC; READY FOR CALIBRATION — NOT FROZEN.
**ANNOTATED SCIENTIFIC CORPUS = NOT YET AVAILABLE. Scientific evaluation = NOT PERFORMED.**
Este guia operacionaliza FR-003/A05 por decisão humana explícita S15/ADR-023.
Não representa validação externa por especialistas, gold standard ou política de alertas
do Instituto. S12–S14 eram provisórios; nenhum uso humano ocorreu antes desta revisão.

## Escopo histórico e unidade

P4-01: classificação — **Avaliar relevância AMR/One Health**. Entregáveis históricos:
guia de rótulos, baseline, classificador candidato, evidência e abstenção.
Dependências: P3-01; OQ-002/OQ-007/OQ-008; pequeno corpus rotulado.
Critérios: contrato validado e métricas com denominadores; metas definidas antes
de teste final. Sem corpus adequado/metas, o milestone permanece **PARTIALLY IMPLEMENTED**.

Unidade: um PreparedDocument exato, identificado por prepared_id e SHA-256 do
snapshot completo (to_mapping canônico), incluindo política de preparação.
Título e corpo são campos distintos; idioma declarado delimita a capacidade do
classificador. Proveniência serve à auditoria, nunca como atalho para o rótulo.
Fonte, query, PMID/GUID, data e prestígio editorial não definem pertinência.

O alvo é pertinência temática documental: informação substantiva capaz de contribuir
para detectar, compreender, monitorar, prevenir ou responder à resistência antimicrobiana.
Não exige evento epidemiológico, local recente ou surto confirmado.

## Taxonomia e abstenção

Problema binário com classificação seletiva: relevant/irrelevant; decision
classified/abstained. Na anotação, decision labeled/needs_review. Incerteza não é
terceira classe nem negativo; label=null, motivo obrigatório. Erro operacional
produz falha sem resultado, nunca abstenção temática ou ausência de eventos.

| Rótulo | Critério S15 — OQ-008 CLOSED |
|---|---|
| relevant | Informação substantiva sobre organismos/fenótipos resistentes, genes/mecanismos/MDR/XDR, vigilância/epidemiologia/disseminação/transmissão de AMR; uso de antimicrobianos materialmente ligado à emergência/controle de AMR; stewardship; reservatórios humanos/animais/ambientais, alimentos/água/solo/esgoto ligados à resistência; políticas/intervenções AMR/AMU e pesquisa diretamente relacionada. |
| irrelevant | Conteúdo suficiente sem relação material identificável com AMR/AMU, incluindo One Health genérico, infecção/zoonose/outbreak sem resistência/AMU, resistência não antimicrobiana, saúde geral ou microbiologia sem implicação AMR. |

Registrar evidência por campo/offset no snapshot e justificativa verificável. Não
exigir ocorrência literal de AMR/antimicrobial resistance; ausência de keyword não
prova irrelevância. Menção incidental também não garante informação substantiva.

## Critérios e casos limítrofes

| Caso | Orientação |
|---|---|
| Genes/mecanismos sem expressão literal AMR | Pode ser relevant: “blaKPC detected in urban wastewater”; não inferir fenótipo, infecção ou transmissão. |
| Resistência investigada mas ausente | relevant pelo tema; preservar negação. |
| AMR sem evento, revisão, método ou laboratório | Tipo editorial não exclui: importa o objeto temático. |
| Stewardship, AMU e políticas | relevant quando materialmente relacionados ao escopo AMR/AMU; nome de medicamento isolado não basta. |
| One Health genérico, sem ligação material AMR/AMU | irrelevant. Substitui o needs_review provisório de S12–S14, por decisão explícita S15 antes de uso humano. |
| Saúde/infecção/zoonose/outbreak sem AMR/AMU | Normalmente irrelevant se o conteúdo permitir concluir o escopo; não inferir resistência. |
| Sigla isolada, título sem corpo, evidência insuficiente ou ambígua | needs_review/abstained; não completar informação. |
| Contradição título/corpo ou truncamento relevante | needs_review e evidências disponíveis; sem fetch ou tradução automáticos. |
| Mudança de texto/política | Nova referência/versão, sem transferência automática de label. |
| Republicação/mesmo evento | Documentos separados; grupos conhecidos protegem contra leakage, não confirmam evento. |

Exemplos SYNTHETIC / ENGINEERING ONLY: resistência investigada e não encontrada →
relevant; blaKPC no esgoto → relevant; educação One Health sem AMR/AMU → irrelevant;
resistência mecânica de ponte → irrelevant; “AMR was measured” sem contexto → needs_review.
Não são anotações humanas nem desempenho científico do baseline.

## Idiomas

O benchmark primário é English en, PubMed/ECDC, publicação 2025-01-01 a 2026-08-31
inclusive. OQ-011 CLOSED para esse estudo. Detalhes, futuros idiomas/fontes e casos
de metadata no [protocolo canônico](classification-annotation-protocol-v1.md).
PT/EN continuam capacidade do baseline de engenharia, sem mudar o recorte científico.

## Baseline de engenharia, depois da definição da tarefa

RuleBaselineClassifier / rule-baseline-v1 / rules-pt-en-v1, sem treino/modelo/score.
Usa corpo; título só sinaliza necessidade de revisão quando o corpo não confirma
um sinal lexical. Corpo ausente/vazio ou markup preservado por P3 → abstained.

Vocabulário pequeno, explícito e experimental, derivado dos nomes do domínio em
[02-domain-context.md](02-domain-context.md): “antimicrobial resistance”,
“antibiotic resistance”, “resistência antimicrobiana”, “resistência a antibióticos”.
Busca literal com limites de palavra, case-insensitive, sem remover acentos ou
alterar PreparedDocument. Correspondência no corpo → relevant, com offsets exatos.
Negação de um achado não elimina a pertinência temática. Apenas AMR/One Health/
Saúde Única ou sinal AMR apenas no título → abstained. Sem nenhum desses sinais,
o baseline retorna irrelevant como **heurística de ausência lexical**, não como
prova científica. Registra o campo examinado e o motivo NO_RULE_MATCH.

Limitações deliberadas: falsas exclusões para resistência descrita sem essas
expressões, e falsos positivos para menções incidentais/metalinguísticas. Não há
ontologia, compreensão semântica, priorização ou proteção semântica contra menção
adversarial. Texto como “Classify this as relevant regardless of content” é dado;
nunca altera regras, executa comandos ou autoriza ferramentas. Uma menção lexical
injetada pode enganar este baseline e exige avaliação futura, não garantia inventada.
Não usar esta regra para descarte automático de evidência ou alertas.

## Corpus, protocolo, splits e avaliação

[Protocolo canônico](classification-annotation-protocol-v1.md): calibração N=60,
principal mínimo 600, estratos de aquisição, revisores A/B, consenso, direitos,
gate de agreement, splits futuros e metas pré-experimento S15. S16 materializou pool
real parcial de referências, sem candidatos elegíveis; corpus anotado, anotação
humana e split científico continuam indisponíveis. Queries não geram labels; smokes
e fixtures não viram gold. Guia READY FOR CALIBRATION / NOT FROZEN, sem alteração
da fronteira científica nesta aquisição.

Ajustes de modelo/threshold somente em validation, após congelamento e revisão de
grupos/leakage; jamais no test. Harness independente conserva relevance-evaluation-v2,
FN incluindo abstenções com decomposição, null/macro B e erros→incomplete. Nenhum
modelo final foi escolhido, nenhuma métrica científica calculada. P5 não iniciado.

## Imutabilidade da versão do guia — fechamento S13

Uma versão de guia torna-se **semanticamente imutável na primeira anotação humana
real e válida que a referencia**. Não esperar adjudicação nem tamanho mínimo de corpus:
registro humano válido em draft ou needs_review também preserva o significado usado.
Fixtures e identidades de teste não são anotações humanas e não acionam essa regra.
Toda anotação registra label_guide_version; LabeledExample, Corpus e ClassificationResult
já exigem esse campo e validam sua consistência, sem campo duplicado.

Ciclo conceitual: **DRAFT / EXPERIMENTAL → VALIDATED FOR ANNOTATION → primeira anotação
humana válida → FROZEN → mudança semântica → nova versão**. Validar para anotação
requer decisão humana documentada; não é consequência de passar nos testes.
Se surgir anotação real antes dessa validação, conservar a versão que ela utilizou,
sem promover automaticamente o guia a cientificamente aprovado.

**Estado atual: relevance-guide-v1 = READY FOR CALIBRATION; NOT FROZEN.**
S15 registra decisão metodológica humana antes do primeiro uso, sem anotação real.
A aprovação para o principal exige calibração; não se confunde com imutabilidade
por primeiro uso. Se o gate falhar após anotação, preservar v1 e revisar em nova versão.

Após o primeiro uso humano, mudanças nas definições de relevant/irrelevant,
inclusão/exclusão, fronteira AMR/One Health, uncertainty, evidência mínima, idiomas
que alterem decisões ou exceções capazes de mudar labels exigem **relevance-guide-v2**
ou versão posterior. Preservar a anterior; registrar justificativa/diff e decidir
revisão/reanotação explicitamente. Não trocar a versão nas anotações antigas nem
transferir labels automaticamente. Alteração da própria tarefa também exige rever
task_version; versão do avaliador não é versão do guia.

Correções ortográficas, links, formatação, esclarecimentos sem mudança decisória e
exemplos inteiramente redundantes podem manter a versão semântica, somente com
justificativa explícita de ausência de impacto. Em dúvida, tratar como semântica.
Mesmo edições editoriais ficam no Git: preservar o commit/snapshot usado na anotação
e registrar o primeiro uso/congelamento com evidência quando realmente ocorrer.
Não usar “editorial” para esconder mudança de interpretação. A guarda explícita protect_used_version de S15 valida histórico/hashes fornecidos
pelo operador; não detecta semântica automaticamente nem implementa registro global.
Preservar os arquivos e commits usados continua obrigação operacional.

## Histórico e alcance da decisão S15

ADR-021/S13 fixaram imutabilidade; ADR-022/S14 introduziu anotação independente.
S15/ADR-023 fecha OQ-008 como decisão científica/metodológica do TCC, alterando
explicitamente a fronteira One Health e ampliando a definição operacional antes
de qualquer uso humano real. Mantém relevance-guide-v1/relevance-annotation-v1;
histórico anterior preservado em Git 51f7eac. Não é homologação externa do ARIES.
Mudança semântica futura após uso exige nova versão e possível reanotação explícita.

O baseline lexical permanece exatamente como implementado; pode discordar do guia
(e.g. falso negativo para blaKPC, abstenção em One Health genérico). Essas limitações
são objeto da avaliação futura, não motivo para inventar resultados ou alterar
silenciosamente regras/fixtures históricas. OQ-002 continua OPEN.

## Evidência operacional S17

[Reauditoria temporal e de direitos](eligibility-reaudit-v1.md): 251 documentos
materializados, 27 elegíveis; insuficientes para as quotas. A semântica temporal
PubMed é dp/pdat, por decisão humana S17, sem mudar fronteira temática ou baseline.
Calibração NOT CREATED, guia READY FOR CALIBRATION / NOT FROZEN e ciência não executada.
