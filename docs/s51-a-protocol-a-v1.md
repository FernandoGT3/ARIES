# S51-A — Protocolo A operacional v1

Estado: **INSTRUMENTS_IMPLEMENTED_LOCALLY / PROTOCOL_NOT_FROZEN /
REAL_CORPUS_NOT_CONSTITUTED / SCIENTIFIC_EVALUATION_NOT_PERFORMED**.
Escopo RR-003/RR-005, fase de avaliação do TCC II. Não autoriza S51-B.
Complementa a [proposta pós-v18](scientific-evaluation-post-v18-proposal.md)
e preserva o [Protocolo B](scientific-evaluation-protocol-v1.md).
O relatório externo de 06/11/2026 é material consultivo, não decisão ou aprovação.

## Decisões e unidade

A é exploratório e independente de B: pode testar engenharia controlada,
conformidade e cobertura operacional sem especialistas ou dupla anotação.
Métricas supervisionadas exigem referência independente compatível. B mantém
guia, calibração, revisores, adjudicação e decisões institucionais anteriores.
Nenhum gate B é declarado aprovado ou imposto como pré-requisito universal de A.

Unidade primária: PreparedDocument e versão, com RawDocument, snapshot hash,
campos permitidos e preparação canônica vinculados. Unidade de seleção: grupo de
documentos relacionados, antes de qualquer prediction. Modelo candidato permanece
gpt-oss-20b; o único StateGraph e seus parsers não são alterados.

Proposta para revisão: 30 documentos novos, dez NEWS, dez SCIENTIFIC_ARTICLE e
dez OFFICIAL_COMMUNICATION; inglês sem tradução; publicação de 01/09/2026 a
31/10/2026. Língua, janela, fontes, consultas e seed **ainda não foram aprovadas**.
A implementação exige valores explícitos, não escolhe seed ou fonte real.
Datas imprecisas usam o intervalo conservador já definido em S15; intervalo não
inteiramente contido é excluído. Ausência não é preenchida com coleta.

## Seleção, direitos e isolamento

`extensions/s51_a/corpus.py` reutiliza CandidateExample, PreparedReference,
RightsRecord, RawDocument/PreparedDocument, ranking_key S15, identidade e
`related()` de functional_batch e selagem privada S39. A extensão é necessária
porque a seleção de calibração fixa outras fontes, janela e estratos; esses
contratos históricos permanecem intactos.

Entrada `s51-prospective-corpus-v1`: mode TEST_ONLY ou REAL_DOCUMENT, policy,
candidates e referências a inventários selados. Cada candidato contém contratos
raw/prepared/candidate existentes, categoria, origem, finalidade
S51_PROTOCOL_A_INTERNAL_REVIEW, validade/revogação declaradas, campos autorizados,
escopo title/abstract/editorial_excerpt e registro de identidade/aliases/grupo.
Direitos internos de armazenamento e exibição são necessários; isso não concede
PREPARE, embeddings, processamento generativo, transmissão ou redistribuição.
Direitos por finalidade futura devem ser decididos separadamente.

O registro suplementar reúne aliases explícitos DOI, PMID, URL e canonical,
com evidência de curadoria do grupo. Normaliza caixa de DOI, PMID decimal e host
de URL; não descarta query strings nem infere que duas URLs ou temas são iguais.
Document ID, versões relacionadas, hashes de texto e duplicate_group conservam
a semântica histórica. Componentes conectados impedem vazamento transitivo.
Nenhum grupo único é fabricado automaticamente. Identificadores não descobertos
ou eventos não reconhecidos permanecem limitação de curadoria, não prova de ausência.

Inventários obrigatórios: P0_PILOTS, R1, CALIBRATION_60 (60),
HISTORICAL_FIXTURES_S47_S49 (8) e PROSPECTIVE_EXCLUSIONS (sete registros exatos
anteriores, a projetar sem reescrever os originais). Referências são reabertas e
conferidas por hash, com evidência de cobertura e identidades normalizadas.
`coverage_reference` e `coverage_sha256` reabrem o inventário original selado:
`members` (ou `excluded_identities` para as sete exclusões) deve corresponder
exatamente às identidades da projeção. Aliases e curadoria não podem substituí-las.
Inventário vazio/incompleto não passa. Os sete registros não substituem os
demais inventários; nem contagem e hash demonstram completude factual. Esta exige
revisão humana da proveniência e cobertura antes do freeze real. Nesta tarefa
nenhum desses inventários reais foi constituído novamente ou aprovado.

A API rejeita contratos malformados; exclusões de direitos, fonte, janela,
colisão e quota ficam individualizadas em decisions. Ordena por ranking S15
seed/referência, selecionando no máximo um membro por grupo e dez por estrato.
Reutiliza também o lookahead exato S21 com três células de quota, evitando que
uma escolha gulosa crie um bloqueio artificial quando há composição viável.
Não recebe labels/predictions para seleção. Diversidade temática, negativos
difíceis, negação e incerteza devem ser procurados no quadro de fontes antes da
seleção; não são quotas artificiais de classe nem motivo para reposição pós-output.

## Freeze e reabertura

`inspect(request)` é somente leitura e retorna READY_FOR_FREEZE_REVIEW ou
BLOCKED_QUOTAS; não constitui nem aprova corpus. `freeze(request, approval, path)`
exige decisão específica ligada aos hashes de request e report, inclusive hash
físico deste protocolo e política completa. TEST_ONLY somente para fixtures;
REAL_DOCUMENT exige HUMAN_DECISION, responsável, referência, validade e não
revogação. A API não fabrica essa decisão. Saída exclusiva sob data/, sem symlinks,
contém corpus.json selado, fingerprint do produtor e dependências locais usadas.
`reopen(path)` revalida contratos, decisões, seleção e
inventários, sem aquisição/preparação/classificação. Não sobrescreve pacotes.
Alterações exigem versão/pacote novo. A validade é conferida no instante do freeze;
uso futuro exige nova conferência de direitos e revogação, não basta reabrir história.

O pacote também sela o mapa de arquivos do produtor e a identidade física do
protocolo. Se o checkout corrente tiver exatamente essas identidades, a reabertura
repete `inspect()` e compara o relatório integral. Após evolução de software ou
Markdown, a reabertura não reinterpreta o histórico: confere envelope, hashes de
request/report/aprovação, produtor/protocolo e os inventários externos congelados.
Reprocessamento semântico exige o produtor histórico hash-pinned; a identidade
preservada permite localizá-lo sem tornar o arquivo corrente uma dependência móvel.

O responsável pode aprovar prospectivamente esta especificação e seleção por
hash específico. Isso não presume anuência do orientador, não congela o guia B
e não autoriza executar S51-B. Sem aprovação específica, PROTOCOL_NOT_FROZEN.

## Perguntas, instrumentos e denominadores

[Planilhas lógicas vazias](s51-a-instruments-v1.json) definem colunas para registro
futuro, sem inventar observações, revisores, rótulos ou substituir schemas canônicos.

| Componente | Pergunta e unidade | Instrumento e análise previamente definida |
| --- | --- | --- |
| A05 | Ligação substantiva a AMR/AMU, por documento? | relevance-guide-v1 e relevance-evaluation-v2; relevante/irrelevante, abstenção própria. Baseline e LLM apenas mesmo snapshot/tarefa/limites/referência. Matriz 2×3, P/R/F1 e coverage somente com referência compatível; divisor zero null; erro operacional suprime comparação parcial. |
| A06 | Extração literal e relações sustentadas? | S32: microorganism, antimicrobial, resistance, one_health, location, date; eventos outbreak, resistance_detection, surveillance. Matching principal snapshot+campo+categoria+span exato, um-para-um; duplicatas excedentes FP, omissões FN. Relações/argumentos e negação/incerteza separadas. TP/(TP+FP), TP/(TP+FN), micro/por tipo somente com referência. |
| A07 | Normalização lexical preserva proveniência? | Registrar menção e saída lexical, cobertura/abstenções; ausência de ontologia/referência impede alegar normalização epidemiológica validada. |
| A08 | Seleção extrativa fiel e útil? | Reutilizar a rubrica 0–2 pós-v18: fidelidade/qualificadores, cobertura, clareza, concisão, utilidade. Unidades essenciais ligadas a spans antes do resumo; unidades cobertas/essenciais, N/A sem unidades. Não agregar em score clínico. |
| A09 | Encaminhamento consultivo é explicável? | Elegibilidade S34, justificativas e referências persistidas; escala 0/1/2 somente com assessment elegível. Experimental null, alert_authorized=false; revisão indicada não é revisão realizada. |
| Operação | Onde e por que o fluxo termina? | Admitidas, preflight bloqueado, tentativas, respostas, válidas, abstenções, INVALID_RESPONSE, OPERATIONAL_ERROR e SKIPPED separados; latência, usage observado, checkpoints/hashes e rota. |

A06/A08 SKIPPED por A05 negativo é perda de cobertura de roteamento quando a
referência esperava extração/resumo, não timeout. Reportar end-to-end e condicionado
à elegibilidade, sem executar outro grafo para esconder perdas. Evento textual
permanece TEXTUAL_CANDIDATE_NOT_CONFIRMED. Contrato válido não comprova sustentação
semântica ou correção epidemiológica. Erros: sigla, negação, hipótese, insuficiência,
domínio, omissão, extração excedente, relação indevida, contexto e falha operacional.

Referências: CONTROLLED_FIXTURE → engenharia; UNLABELED_REAL → operação;
ACADEMIC_OBSERVATION → descrição identificada, não gold; BENCHMARK → só após
compatibilidade e direitos documentados. `reference_gate()` preserva estados e
retorna métricas null; eventual PASS apenas permite chamar o evaluator canônico,
que continua validando Corpus/referências. Não cria adaptador para rótulos MOOD.
Anotações reutilizam CandidateManifest, HumanAnnotation, EvidenceSpan e adjudicação
existentes quando aplicáveis. S50-B não vira gold ou revisão científica.

## RAG pareado e reprodutibilidade

Desenho: NO_CONTEXT, LEXICAL existente e SEMANTIC MiniLM/ONNX/FAISS existente,
mesmos documentos, modelo, configuração, limites e referência. `paired_rag()`
verifica vínculos declarados por hash; não substitui validadores dos índices nem
comprova ausência factual de vazamento. Índices separados e congelados, sem corpus
de avaliação, duplicatas ou anotações. Sem contexto depende de suporte contratual
do runner antes de execução; esta tarefa não altera grafo ou cria retriever.
Subamostra opcional de 12 (4/estrato), ainda proposta, deve ser escolhida por seed
antes de predictions. Ordem de condições balanceada e registrada previamente.
Separar contexto recuperado, incluído/enviado, citado e validado. Benefício causal
não decorre de uma execução. Custo extra depende de autorização própria.

Preservar fingerprints de software, modelo/runtime, prompt/parser, preparação,
índice/encoder/tokenizer, políticas, seed, snapshot e artefatos por rodada.
Não ajustar prompts a outputs do teste. Reportar N e denominadores por estrato,
grupo, condição e estado; sem referência adequada não calcular métricas de acerto.
Protocolo A não exige agreement fictício. B permanece condicional.

## Gates restantes e comandos locais

1. Decidir protocolo, língua/janela/fontes/consultas/seed antes de aquisição autorizada.
2. Obter direitos por artefato/finalidade; adquirir/preparar somente em tarefa própria.
3. Revisar inventários, aliases e grupos, constituir 30 inéditos e conferir quotas.
4. Aprovar freeze específico do protocolo/política/corpus; reabrir pacote íntegro.
5. Fixar condições/referências/configurações/índices disjuntos; autorizar execução
   independente. Prontidão metodológica não concede operação LIVE ou S51-B.

Testes sintéticos: `.venv/bin/python -m pytest tests/test_s51_a.py`.
API Python: `PYTHONPATH=src:extensions:experimental`, importar
`s51_a.corpus.inspect`, `freeze`, `reopen`. Não existe CLI que adquira documentos
ou execute agentes. Fixtures de teste vivem em tmp_path/data e não constituem S51.

## Ficha MOOD-AMR

Estado **NOT_APPROVED_FOR_S51_METRICS**; não bloqueia Protocolo A.
Revisão documental em 06/11/2026, sem download/processamento do dataset.
O [artigo original](https://pmc.ncbi.nlm.nih.gov/articles/PMC9849856/)
([DOI](https://doi.org/10.1016/j.dib.2022.108870)) descreve 400 artigos,
100 de cada sistema ProMED, PADI-web, HealthMap e MedISys, anotados para
inteligência epidemiológica por especialistas. Classes temáticas: New Information,
General Information, Not Relevant e Don't Know; há anotação de reservatórios.
Isso é documentação do benchmark, não comprovação item a item de sua qualidade.

| Campo da ficha | Evidência / pendência |
| --- | --- |
| Unidade e campos | Artigo coletado via EBS; campos textuais exatos e versão não verificados sem inspecionar os arquivos. |
| Definições | Tabela 3: New Information descreve eventos AMR suspeitos/confirmados ou descoberta; General Information cobre panorama, projetos e medidas/impactos; Irrelevant não se relaciona a AMR. Don't Know aparece na distribuição, sem definição nessa tabela. Guia integral e casos-limite pendentes. |
| Mapeamento A05 | Nenhuma classe aprovada como relevant/irrelevant/abstained; Don't Know humano não equivale automaticamente à abstenção do modelo. |
| Independência | Anotação por especialistas descrita; independência por item, resolução de discordâncias e separação de treino ainda não verificadas. |
| Licença e acesso | Artigo CC BY-NC-ND não concede automaticamente direitos do dataset ou notícias. [Registro do dataset](https://doi.org/10.57745/MPNSPH) indisponível na ferramenta nesta revisão; licença por arquivo, termos e transmissão pendentes. |
| Adequação | Candidato complementar A05; não há referência demonstrada para spans A06, resumo A08 ou prioridade A09. |

Antes de métricas: reabrir metadados/guia e licença autorizados, fixar versão/hash,
validar campo/unidade/independência e mapping semanticamente; se incompatível,
manter bloqueado, sem conversão automática de rótulos. Nenhuma métrica produzida.
