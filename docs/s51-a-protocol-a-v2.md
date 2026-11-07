# S51-A — Protocolo A prospectivo v2

Estado: **LOCAL_IMPLEMENTATION / PROTOCOL_NOT_FROZEN /
REAL_CORPUS_NOT_CONSTITUTED / SCIENTIFIC_EVALUATION_NOT_PERFORMED**.
Escopo RR-003/RR-005, avaliação exploratória do TCC II. S51-B NOT_AUTHORIZED;
MOOD-AMR NOT_APPROVED_FOR_S51_METRICS. O Protocolo B permanece condicional.

## Decisão prospectiva de 06/11/2026

O responsável autorizou implementar a meta condicional de 23 documentos:
3 NEWS, 10 SCIENTIFIC_ARTICLE e 10 OFFICIAL_COMMUNICATION. A revisão decorre
da disponibilidade documental e de direitos de NEWS, antes de predições,
conforme a possibilidade prevista na [proposta pós-v18](scientific-evaluation-post-v18-proposal.md).
Não constitui 23 documentos admitidos nem aprova freeze ou experimentos.
O [protocolo v1](s51-a-protocol-a-v1.md), 10/10/10, permanece histórico intacto.

| Campo da política v2 | Valor obrigatório |
| --- | --- |
| Schema de request/report/pacote | `s51-prospective-corpus-v2` |
| `policy.version` | `s51-exploratory-23-v2` |
| `policy.quotas` | NEWS=3, SCIENTIFIC_ARTICLE=10, OFFICIAL_COMMUNICATION=10 |
| `policy.seed` | string `"20261106"` |
| `policy.languages` | `["en"]`, sem tradução |
| `policy.start` / `policy.end` | `2026-09-01` / `2026-10-31` |
| `policy.selection_basis` | `BEFORE_PREDICTIONS` |
| `policy.protocol_sha256` | SHA-256 físico deste documento |
| Aprovação de freeze | `s51-corpus-freeze-approval-v2` |

Fontes e consultas literais continuam obrigatórias e explícitas na solicitação;
não há defaults reais nem importação automática das pesquisas. CORE/BOUNDARY são
famílias de busca, nunca rótulos gold. NEWS inclui jornalismo original News,
Feature, Explainer e In-depth em inglês; exclui publicidade, opinião e releases
não originais. Recorte: AMR/AMU, doenças infecciosas, surtos, vigilância e One Health
pertinente. Não exige AMR positiva; preserva negativos difíceis para A05, unidade
editorial e subtipo. Originalidade, primeira divulgação pública e subtipo exigem
curadoria documental futura; o seletor não os infere de títulos ou palavras-chave.

## Evidência documental incorporada e limites

Fontes locais de referência: `HANDOFF_DECISOES_S51_2026-11-06.md`,
`ARIES_S51A_FECHAMENTO_DECISORIO_2026-11-06.md`,
`ARIES_S51A_FECHAMENTO_POLITICA_SCIDEV_2026-11-06.md` e
`ARIES_S51A_NEWS_RODADA_FINAL_DECISAO_2026-11-06.md`, no pacote de pesquisa
fornecido pelo responsável. São contexto documental anterior, sem nova pesquisa
ou confirmação externa nesta implementação. CSVs e relatos originais ficam
preservados fora do incremento; não são contratos de entrada do seletor.

- Os 79 registros (37 NEWS, 18 artigos, 24 comunicados) são candidatos de pesquisa.
  Os sete leads finais Global Voices/360info ficaram fora do recorte e dos 79;
  suas exclusões e lacunas de discovery ranking permanecem registradas.
- Os 11 artigos e 15 comunicados favoráveis documentalmente ainda dependem de
  admissão, direitos por campo/finalidade, grupos e isolamento.
- Os três grupos NEWS são provisórios. Relações Ebola entre notícias/comunicados,
  edições CDTR e Conselho Diretor OPAS exigem comprovação; assunto comum não
  implica identidade. A confirmação individual da peça de micetoma está pendente.
- A divergência documental SciDev.Net CC BY 3.0/2.0 por unidade permanece aberta.
  Texto próprio, imagens e terceiros não recebem a mesma autorização presumida;
  KFF continua condicional. Nenhuma evidência vira RightsRecord ou grant.
- A exclusão documental de SCI-015 pela primeira divulgação em 2025 permanece
  na pesquisa. A API usa o intervalo de publicação declarado e validado em S15;
  comprovar primeira divulgação, versões e preprints é responsabilidade da admissão.

Três NEWS e possível concentração em um veículo limitam diversidade e
generalização. A meta pode continuar inviável após os gates; nesse caso retorna
bloqueio, sem redução automática, reposição por outputs ou relaxamento de direitos.
Ranking reproduzível sobre candidatos conhecidos não recompõe logs ausentes das buscas.

## Seleção, direitos e isolamento

`s51_a.corpus.inspect()` despacha somente pelos schemas explícitos v1/v2.
Compartilha a lógica histórica de admissão, aliases, direitos e inventários;
não modifica S15/S21. V1 mantém categorias e margens históricas `(30, 0)` e
`(10, 10, 10, 0)`. V2 mapeia as células na ordem NEWS/artigo/comunicado e usa
`choose()` e `verify_preference()` com `(23, 0)` e `(3, 10, 10, 0)`.
Ranking S15 anterior às predições; no máximo um candidato por componente relacionado,
inclusive entre estratos e por conexões transitivas através de candidatos inelegíveis.
Aliases DOI/PMID/URL/canonical mantêm normalização conservadora.

Os cinco inventários obrigatórios permanecem P0_PILOTS, R1, CALIBRATION_60,
HISTORICAL_FIXTURES_S47_S49 e PROSPECTIVE_EXCLUSIONS, com hashes, cobertura e
identidades originais. Inventários TEST_ONLY não são aceitos em REAL_DOCUMENT.
Nenhum isolamento factual dos 79 foi comprovado nesta entrega.

Direitos internos, finalidade, validade, revogação e campos autorizados seguem v1.
Seleção não concede PREPARE, INDEX, embeddings, transmissão, processamento LIVE,
redistribuição ou publicação. Conteúdo e direitos reais só entram após admissão
independente autorizada. Falta de candidatos elegíveis retorna BLOCKED_QUOTAS;
contratos malformados são rejeitados. A API não inventa parâmetros ausentes.

## Freeze e reabertura

APIs existentes `inspect`, `freeze`, `reopen`, com schema explícito. Para obter
o hash v2: `protocol_digest(SCHEMA_V2)`. `protocol_hash()` continua sendo v1.
Aprovação v2 é exclusiva; v1 não aprova v2 nem vice-versa. Request liga política
e protocolo; report liga request e produtor. A aprovação liga os hashes integrais
de ambos. Nenhuma HUMAN_DECISION é criada pela implementação.

Pacotes preservam schema, protocolo físico, produtor e dependências seladas.
Reabertura corrente repete inspeção semântica somente com o mesmo produtor e
protocolo. Após evolução, verifica integridade histórica e dependências congeladas;
revalidação semântica integral exige o produtor histórico correspondente. Não
reescreve pacotes v1 nem exige que seu protocolo antigo coincida com o Markdown
corrente. Misturas de schema de pacote/request/report/aprovação são rejeitadas.

## Instrumentos científicos e pendências

Os [instrumentos v1](s51-a-instruments-v1.json) e `s51_a.instruments` mantêm
estados, referências e regras científicas anteriores. Sua proposta histórica
de N=30 não configura uma solicitação v2. Nenhum agente, parser ou StateGraph muda.
Abstenção, INVALID_RESPONSE, OPERATIONAL_ERROR e SKIPPED continuam distintos.
Métricas supervisionadas exigem referência independente compatível; A09 continua
consultivo, sem alertas. Não há métricas ou anotações reais nesta entrega.

A antiga proposta de ablação RAG de quatro documentos por estrato é inexequível
com NEWS=3. Nova composição de ablação permanece pendente de decisão própria;
esta versão não a define e não executa recuperação ou comparação RAG.

Próximos gates, em tarefas independentes: direitos e admissão por artefato;
comprovação de unidade/data/grupos; confronto com inventários selados; fontes e
consultas finais explícitas; inspeção do corpus; aprovação específica de freeze;
referências científicas e autorização experimental próprias. Nenhum freeze real
ou S51-B é autorizado pela seleção da meta.

Validação local exclusivamente com fixtures autorais TEST_ONLY:
`.venv/bin/python -m pytest tests/test_s51_a.py tests/test_s51_a_v2.py`.
