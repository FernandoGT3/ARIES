# S51-B C1-v3 — pré-registro experimental E1 (v1)

**Status: CONGELADO em 2026-11-14T00:21Z (UTC)**, por aprovação do responsável (LUIZ MOLONI).
O SHA-256 deste arquivo fica registrado na ADR-052 e nos apontamentos do repositório,
nunca aqui. Qualquer mudança metodológica material exige uma versão nova, com
justificativa e registro de alteração, antes da execução afetada. O congelamento não
autoriza implementação experimental, inferência, operação GCP nem despesa. Os limiares
aqui são **critérios internos de decisão do experimento**, não estimativas de acurácia
científica.

O desenho e a discussão E0 estão na
[proposta](s51-c1v3-design-proposal-v1.md). A decisão arquitetural está na
[ADR-052](15-decisions.md#adr-052--produtor-c1-v3-em-pacote-próprio-com-fases-a06a08-e-variantes-de-validação).

## 1. Objetivo científico e aderência ao TCC I

**Objetivo.** Avaliar se mudanças nos prompts e nos validadores dos agentes A06
(extração) e A08 (sumarização) aumentam a informação **pertinente** a AMR e Saúde
Única que eles extraem e sintetizam, preservando:

- toda evidência localizada exatamente no PreparedDocument;
- a rastreabilidade até a fonte e o trecho.

**Aderência ao TCC I (S1):**

- **AO-04:** aplicar LLMs à extração de entidades e à sumarização.
- **AO-05:** avaliar a qualidade dos resumos e a utilidade, com feedback especializado
  quando possível.
- **Arquitetura:** A05 → A06 → A08 da Figura 1, com rastreabilidade de cada resultado
  até o documento original.

**Lacuna registrada.** O AO-04 cita "doença, local, data, agente etiológico". O
contrato A06 desta condição não tem a categoria `disease`; agente etiológico
corresponde a `microorganism`. A inclusão de `disease` é objetivo de uma versão
contratual posterior (seção 6).

## 2. Hipóteses

| Hipótese | Enunciado | Mecanismos Q+F |
| --- | --- | --- |
| **H0** | Nenhuma variante viola os invariantes da seção 15 | — |
| **H1** | O prompt A06 novo aumenta a cobertura pertinente sem violar as tolerâncias de correção. Ele traz termos centrais de AMR, título como fonte, definições das categorias atuais e dos tipos de evento, exemplos sintéticos do envelope, extração fundamentada, cópia caractere a caractere e ligação só a menções da própria cláusula | M1, M2, M3, M6, M8, M9 |
| **H2a-V1** | A aceitação parcial auditável, com descarte em cascata, preserva elementos individualmente válidos, sem aceitar nenhum span inválido | M4 |
| **H2a-V2** | A comparação tipográfica restrita (U+2010/U+2011 → U+002D) recupera citações alteradas só nesses caracteres, sem aceitar evidência ambígua | M9 |
| **H3** | O prompt A08 novo aumenta os documentos com resumo utilizável sem afirmação não sustentada. Ele pede uma frase literal completa por trecho, traz exemplos do envelope e preserva qualificadores e contexto | M7, M8 |

As evidências de cada mecanismo estão na
[síntese Q+F](s51-b-c1-c1v2-f4-diagnosis-results-v1.md#10-backlog-qf-por-mecanismo-de-falha).

## 3. Escopo e limitações do E23

**Conjunto.** E23 (`67009260…`), congelado, com 23 documentos.

**Declarações obrigatórias em todo resultado:**

1. O E23 é um **conjunto de desenvolvimento**: as intervenções foram desenhadas a
   partir das suas falhas.
2. Os ganhos são **resultados exploratórios internos**.
3. A r2 mede **estabilidade**, não generalização.
4. **Não há estimativa de acurácia populacional** sem referência gold. O Q-v2 é
   referência automatizada exploratória.
5. **A generalização a documentos novos não é afirmada.** Uma avaliação independente
   é complementar e opcional, fora deste pré-registro.

**Fora do escopo:**

- A05, que fica fixo;
- A07, A09, alertas e RAG;
- pré-processamento e segmentação;
- H2b e a categoria `disease`.

## 4. Populações fixas e critérios de inclusão

| População | Critério de inclusão | Documentos |
| --- | --- | --- |
| **P13** | Encaminhados ao A06 pelo A05 selado da C1-v2 | Ranks 1, 3, 4, 6, 8, 10, 11, 12, 15, 20, 21, 22, 23 |
| **P10** | P13 ∩ encaminhados ao A06 pelo C0 selado | Ranks 3, 4, 6, 10, 11, 12, 15, 20, 21, 23 |
| **P7** | P13 com A06 aceito na C1-v2 | Ranks 1, 3, 6, 8, 11, 12, 15 |

- As populações são fixas antes de qualquer execução e não dependem de resultados da
  C1-v3.
- **Exclusões:**
  - o rank 2, que é `OPERATIONAL_ERROR` na C1-v2; a observação F3 continua diagnóstica;
  - os documentos não encaminhados pelo A05.

## 5. Referências históricas

| Referência | Uso | Regra |
| --- | --- | --- |
| C0 (`RULE_BASELINE`), selado | Comparação em P10 | Só leitura; nenhuma reexecução |
| C1-v2 (produtor `3e823d85…`), selada | Comparação em P13 e P7 | Só leitura; suas saídas são julgadas de novo no Q-v2 só para comparabilidade; nenhuma reexecução, salvo R·r2 autorizada |
| Revisão Q v1 (32 julgamentos) e F3/F4 | Evidência do desenho; regressão V-F | Selados e imutáveis; não são usados como medida da C1-v3 |

## 6. Matriz experimental e variantes

| Braço | Prompts | Validadores | Execução |
| --- | --- | --- | --- |
| C0 | Baseline | — | Selada |
| C1-v2 | C1-v2 | C1-v2 | Selada |
| V-F | — | V2, V1, V1+V2 | Offline, sobre as 12 respostas F3 |
| P·r1 | H1 (A06) + H3 (A08) | Variantes P (originais), P+V2, P+V1, P+V1+V2 | LIVE, duas fases |
| A08-iso | H3 só no A08, sobre o A06 selado da C1-v2 (P7) | Original; V2 offline | LIVE, 7 chamadas |
| r2 | Configuração escolhida e congelada | A da configuração | LIVE, duas fases |
| R·r2 | C1-v2 | C1-v2 | Opcional; só se a r2 for instável e com autorização própria |

**Variantes de validação**, aplicadas às mesmas respostas:

- **P:** validadores originais da C1-v2.
- **V1:** aceitação parcial do A06.
- **V2:** comparação tipográfica, no A06 e no A08.
- **V1+V2:** as duas.

**Adiado** (versão contratual e pré-registro próprios):

| Mudança | Gatilho para propor |
| --- | --- |
| H2b: ocorrência indicada pelo modelo | ≥ 3 documentos de P13 perdendo menções por unicidade depois de P+V |
| H2b: relações entre frases | ≥ 3 eventos julgados sustentados descartados por não serem locais |
| `disease` | Objetivo registrado, sem gatilho |
| A08 com frases consecutivas | Se a regra de uma frase reduzir a utilidade julgada |
| Normalização além de U+2010/U+2011 | Só com evidência de outras variantes |

## 7. Procedimento em duas fases

Vale para P·r1 e para a r2. Cada sessão tem até 3 chamadas de itens independentes,
sob S41/S42/S43/S49 e encerramento supervisionado.

1. **Inventário.** O estágio A do Q-v2 é selado antes de tudo (seção 9).
2. **Fase A06.**
   - 13 requisições, com o upstream A05 selado da C1-v2.
   - Claim exclusivo por item antes do transporte.
   - Retenção privada da resposta.
3. **Passo offline.**
   - Para cada documento e variante, calcula o desfecho A06:
     - aceita: completa, `PARTIAL` ou vazia;
     - rejeitada: `REJECTED` ou `REJECTED_ALL_DISCARDED`.
   - Para cada desfecho aceito, gera o upstream A08 e o `request_sha256` da requisição
     A08 correspondente.
4. **Fase A08.**
   - Uma chamada por **par distinto** (documento, `request_sha256`).
   - Ordem de execução: variante (P, P+V2, P+V1, P+V1+V2) e, dentro dela, rank.
5. **Validação A08 offline.** O validador A08 de cada variante (original ou V2) é
   aplicado à resposta retida da chamada ligada ao upstream daquela variante.

**A08-iso.** 7 requisições A08 sobre o A06 selado da C1-v2, até 3 por sessão.

**Comportamento do A08.**

- O A08 executa sempre que o A06 é aceito, inclusive vazio, como na C1-v2.
- O tipo de upstream (vazio, parcial ou completo) e a classe A06 do documento são
  registrados.

## 8. Retenção e deduplicação

**Retenção:**

- Resposta bruta, usage e duração de cada chamada, local e privada (permissão 0600, fora
  do Git), escritas uma vez, com SHA-256 registrado no desfecho, como no F.
- Nada fica no lado remoto (`GCP_RETENTION`).

**Identidade do produtor.** Todas as variantes produzem o resultado A06 com a **mesma
identidade de produtor** (`method` e `version` da C1-v3).

No contrato real (`aries.extraction.contracts.ExtractionResult`), `method` e `version`
identificam o método de geração e de parse; o contrato não tem campo de validador, e
`state` deriva só do conteúdo (`SUPPORTED_EXTRACTION` ou `NO_SUPPORTED_EXTRACTION`).
A identidade comum, portanto, representa o contrato existente. O efeito de cada variante
aparece onde deve aparecer: nos elementos aceitos.

- A variante fica só no registro de auditoria.
- Isso é necessário porque a requisição A08 embute o resultado A06 completo, inclusive
  `method`, `version` e os identificadores das menções (`s43_m.agents.request`).
- Rotular cada variante com uma versão própria tornaria diferentes os hashes de
  extrações idênticas e anularia a deduplicação.

**Verificação conceitual (13/11/2026).** Feita com o código real da C1-v2 sobre um
exemplo sintético, sem código C1-v3. A requisição A08 embute o resultado A06 completo
(`prepared`, `classification_sha256`, `method`, `version`, `mentions`, `events`,
`state`, `schema_version`, `result_sha256`); só `created_at` é removido.

| Mudança no upstream A06 | Mesmo `request_sha256`? |
| --- | --- |
| Cópia idêntica | Sim |
| `created_at` acrescentado | Sim (é removido) |
| `version` diferente | **Não** |
| `mention_id` diferente (deriva de `method` e `version`) | **Não** |
| Menções em outra ordem | **Não** |
| Marca `PARTIAL` dentro do resultado | **Não** |
| Uma menção a menos (diferença legítima) | **Não**, como deve ser |

**Condições de projeto que decorrem da verificação.** A E2 implementa todas e as testa
com fixtures sintéticas antes de qualquer LIVE:

1. A mesma identidade de produtor em todas as variantes.
2. V1 preserva a ordem original dos elementos da resposta.
3. Nenhum metadado de variante (inclusive `PARTIAL`, descartes ou vereditos V2) entra
   no resultado; tudo fica no registro de auditoria ligado por hash.
4. Os dados de auditoria V2 não usam o campo `normalized` da menção.

Diferenças legítimas de conteúdo (elementos descartados ou recuperados) continuam
gerando requisições distintas. Nada é suprimido para reduzir chamadas.

**Deduplicação:**

- Duas variantes compartilham uma chamada A08 **só** se o `request_sha256` for idêntico.
- Upstreams diferentes nunca compartilham chamada.
- O resultado A08 de uma variante é o da chamada com o hash do seu upstream.

**Teto.**

- Uma resposta aceita pelo validador original é aceita de forma idêntica por todas as
  variantes: V1 não descarta nada, V2 não atua. Isso gera 1 par.
- Uma resposta rejeitada gera no máximo 3 pares (V2, V1, V1+V2).
- P·r1 tem no máximo 13 + 39 = **52 chamadas**, **condicionado** à verificação
  offline da E2 (condições 1–4 acima).
- Sem a deduplicação, o máximo absoluto seria 13 + 4 × 13 = 65.
- O passo offline conta os pares antes da fase A08. Se o total passar de 39, ou se
  houver mais de 3 pares num documento, a premissa falhou: **a campanha para antes da
  fase A08**, para revisão do defeito e do orçamento, por decisão humana. Nunca há
  execução automática acima do teto.

**Orçamento aprovado menor que o teto**, com premissa válida:

- Os pares são executados na ordem da seção 7.
- Par não executado: `A08_NOT_EVALUATED_BUDGET`.
- Variante com qualquer par não executado é **inelegível**.

## 9. Q-v2

O Q-v2 é o mecanismo validado na revisão Q, com protocolo novo e versionado:

- lotes de até 5 itens;
- sessões novas e independentes do Claude Code, nunca fork;
- pacotes neutros;
- validação literal das citações;
- selo antes da revelação;
- sem API.

É referência **exploratória**, nunca gold, sem P/R/F1.

**Estágio A — inventário.** Selado antes da fase A06 da P·r1; vê só o documento.

- **Itens:** cada um com
  - identificador estável `I-rNN-kk`;
  - categoria do contrato atual, ou `FORA_DO_CONTRATO` com rótulo livre (por exemplo,
    doença) quando o conceito central não cabe nas categorias atuais;
  - rótulo do conceito;
  - formas de superfície literais;
  - citações;
  - marcação `CENTRAL` ou `SECUNDARIO`.
- **Unidades essenciais** para um resumo, cada uma com citação.
- **Verificação pelo script:**
  - toda citação é conferida literalmente;
  - todas as ocorrências de cada forma de superfície, nos dois campos, são expandidas
    deterministicamente;
  - um item é **citável** se ao menos uma ocorrência é única no seu campo.
- **Conjuntos por documento:**
  - **I_c**: itens centrais identificados no documento (todos os `CENTRAL`);
  - **C\*** (representáveis pelo contrato): itens de I_c com categoria do contrato e
    citáveis;
  - **I_rec**: itens de C\* cobertos pela extração (regra de correspondência abaixo);
  - **I_nr**: I_c − C\* (não recuperáveis por limitação contratual), separados em
    `CATEGORIA_FORA_DO_CONTRATO` e `SEM_OCORRENCIA_UNICA`.
- I_rec ⊆ C\* ⊆ I_c por construção: uma menção só é aceita com ocorrência única e
  categoria do contrato.

**Estágio B1 — veredito por elemento**, cego à condição.

- **Unidade de julgamento:** um documento, com a **união deduplicada** dos elementos
  A06 aceitos de todas as condições, sem rótulo de origem e em ordem aleatória. Isso
  esconde a condição e mistura C0 e LLM.
- **Identidade do elemento:**
  - menção: (campo, início, fim, categoria);
  - evento: (campo, início, fim, tipo, identidades ligadas).
- **Vereditos:** `CORRETA`, `CATEGORIA_ERRADA`, `FORA_DE_ESCOPO`, `SEM_FUNDAMENTO`.
  Para eventos: sustentado ou `SEM_FUNDAMENTO`.
- **A08:** um resumo por item, de saídas únicas, com a rubrica 0–2 por dimensão e as
  afirmações não sustentadas.
- **B1-r1** cobre C0, C1-v2, as saídas distintas das variantes de P·r1 e o A08-iso,
  **antes da escolha**.
- **B1-r2** cobre só a configuração congelada.

**Estágio B2 — pareamento semântico.** Versionado, cego à condição, exploratório.

- Só para candidatos não exatos (abaixo).
- O avaliador vê a menção e as entradas candidatas do inventário, sem rótulo de
  condição.
- Responde: o identificador do item, ou `NENHUM`.

**Regra de correspondência menção ↔ item.** Cobertura só conta com referência
verificável a um item específico.

1. **Candidato.** Mesma categoria **e** o span da menção sobrepõe uma ocorrência
   expandida do item, no **mesmo campo**.
2. **Par exato, determinístico:**
   - o span da menção é idêntico a uma ocorrência do item;
   - a menção é candidata só desse item;
   - a menção foi julgada `CORRETA` em B1.
3. **Par confirmado:**
   - nos demais candidatos, B2 escolhe o item, ou `NENHUM`;
   - a menção precisa ser `CORRETA`.
4. **Unicidade:**
   - uma menção cobre **no máximo um** item;
   - uma menção candidata a vários itens sempre vai a B2;
   - sem confirmação, não cobre nada.
5. **Contagem:** cada item é coberto uma vez, por qualquer menção pareada. A cobertura
   conta itens, não menções.
6. **Registro:** cada par grava (item, menção, ocorrência, base `EXATO` ou
   `CONFIRMADO_B2`).

**Unidades essenciais do A08.** Uma unidade está coberta se um trecho do resumo contém
o span da sua citação, o que é determinístico.

**Falhas do Q-v2.** Um lote inválido é refeito numa sessão nova antes do selo. Depois
do selo, os julgamentos são imutáveis.

## 10. Classes de saída e métricas

**Classes do A06.** Exaustivas e mutuamente exclusivas, aplicadas por documento de P13
e por condição. A primeira regra que se aplica define a classe:

| Ordem | Regra | Classe |
| --- | --- | --- |
| 0 | Nenhuma resposta obtida (erro operacional, transporte incerto ou par não executado) | `FALHA_OPERACIONAL` |
| 1 | Nenhuma saída aceita (rejeitada, todos descartados ou envelope ambíguo) | `REJEITADA` |
| 2 | Aceita, sem menções, C\* vazio | `VAZIA_JUSTIFICADA` |
| 3 | Aceita, sem menções, C\* não vazio | `VAZIA_INJUSTIFICADA` |
| 4 | Com menções, C\* vazio | `MENCOES_SEM_REFERENCIA_CENTRAL` |
| 5 | Com menções, nenhum item de C\* coberto | `NAO_INFORMATIVA` |
| 6 | Alguns, mas não todos, os itens de C\* cobertos | `PARCIALMENTE_INFORMATIVA` |
| 7 | Todos os itens de C\* cobertos | `INFORMATIVA` |

**Métricas.** Toda proporção vem com k/n.

**A06**, em P13 (com P10 nas comparações com C0):

- distribuição das 8 classes;
- **cobertura contratual** por documento (|I_rec|/|C\*|, com 0 para as classes 0 e
  1) e somada; é a que entra nas classes e nos critérios;
- **cobertura semântica exploratória**, complementar e só descritiva: |I_rec|/|I_c| por
  documento e somada, com |I_c|, |C\*|, |I_rec| e |I_nr| (por motivo) sempre
  relatados lado a lado. Ela mostra quanta informação central fica fora do denominador
  contratual. **Não entra nas classes, nos critérios nem na regra de seleção**, e não
  pode alterá-los retrospectivamente;
- menções aceitas por veredito;
- eventos aceitos, com ligação local válida e julgados sustentados;
- descartes V1 por regra;
- matches V2, à parte dos literais;
- rejeições por mecanismo M.

**A08**, em P13 de ponta a ponta e por upstream:

- aceitos;
- **resumo utilizável**: aceito, fidelidade 2, nenhuma afirmação não sustentada e
  utilidade ≥ 1;
- rubrica por dimensão (fidelidade e qualificadores, cobertura, clareza, concisão,
  utilidade de triagem), em distribuição, sem somar;
- unidades essenciais cobertas;
- afirmações não sustentadas;
- no A08-iso, comparação pareada em P7.

**Comuns:**

- estabilidade r1 × r2;
- tokens por agente;
- latência;
- sessões;
- minutos de VM.

## 11. Critérios

**Absolutos (gates H0).** Qualquer violação descarta a variante:

- evidência aceita sem posição exata ou diferente da substring da fonte;
- normalização além de V2;
- match V2 ambíguo aceito;
- reparo de JSON;
- descarte sem registro;
- alteração do produtor C1-v2.

**Exploratórios** (baseados no Q-v2; critérios de decisão, não validade científica):

| Código | Critério | Regra |
| --- | --- | --- |
| C1 | Correção | n = menções aceitas da variante em P13. `SEM_FUNDAMENTO` = 0, inclusive em eventos; `FORA_DE_ESCOPO` ≤ ⌊0,10·n⌋; `CATEGORIA_ERRADA` ≤ ⌊0,20·n⌋; em nenhum documento os erros somados superam as menções `CORRETA` |
| C2 | Cobertura sem mascarar rejeição | Documentos `PARCIALMENTE_INFORMATIVA` + `INFORMATIVA` maior que o da C1-v2 no mesmo Q-v2. As classes 0 e 1 contam como sem informação |
| C3 | A08 | Zero afirmação não sustentada; documentos com resumo utilizável em P13 ≥ os da C1-v2 **segundo o mesmo Q-v2**; nenhuma piora pareada no A08-iso |

Exemplos sintéticos de C1:

| n | `SEM_FUNDAMENTO` | `FORA_DE_ESCOPO` | `CATEGORIA_ERRADA` |
| --- | --- | --- | --- |
| 3 | 0 | 0 | 0 |
| 8 | 0 | 0 | ≤ 1 |
| 25 | 0 | ≤ 2 | ≤ 5 |

**Indicadores complementares**, relatados e nunca usados como critério:

- `VAZIA_INJUSTIFICADA` ≤ 2 de 13;
- cobertura semântica exploratória (seção 10).

## 12. Regra de seleção

- **Ordem única:** P → P+V2 → P+V1 → P+V1+V2.
- **Escolha:** a primeira variante elegível que satisfaça os gates H0 e os critérios C1,
  C2 e C3 na r1.
- **Sem exceção** por cobertura adicional de variante mais complexa.
- **Demais variantes:** relatadas como evidência comparativa secundária.
- **Congelamento:** a configuração escolhida é congelada e selada (hash de prompts,
  validadores e produtor) **antes da r2**.
- **Se nenhuma for elegível e satisfatória:** a C1-v3 é relatada como não
  bem-sucedida no E23, com diagnóstico por mecanismo e sem ajuste adicional neste
  pré-registro.

## 13. Confirmação r2

- **Execução:** a configuração congelada, com o mesmo procedimento em duas fases. Na
  r2, só há a variante escolhida, logo no máximo 13 pares A08.
- **Estável:**
  - C1, C2 e C3 continuam satisfeitos na r2;
  - a classe A06 muda em **no máximo 3** dos 13 documentos.
- **Instável:** caso contrário. A R·r2 pode ser **proposta**, sem execução automática.
- **Uso:** a r2 nunca orienta ajustes nem reabre a escolha.

## 14. Falhas, interrupções e resultados incompletos

**Itens:**

- Claim exclusivo antes do transporte. Item reivindicado **nunca** é reenviado.
- Os estados `CLAIMED`, `UNCERTAIN` e `RESPONSE_RETAINED` sem desfecho valem como
  `FALHA_OPERACIONAL` (resposta retida sem desfecho pode ser reprocessada offline).

**Sessões:**

- Uma sessão abortada antes do primeiro claim pode ser repetida uma vez por campanha,
  na vaga reserva.
- Qualquer outro estado inesperado para a campanha, para revisão.
- A VM é sempre desligada pela supervisão S41/S42/S43, inclusive em falha.

**Resultado incompleto:**

- **r1 INCOMPLETA** se ao menos 3 dos 13 documentos tiverem `FALHA_OPERACIONAL` no A06,
  ou se a fase A08 tiver ao menos 3 falhas operacionais.
- Nesse caso a seleção é suspensa e exige decisão humana.
- Uma continuação só pode cobrir itens nunca reivindicados, sob este mesmo
  pré-registro e com autorização própria.

**Interrupção da campanha:**

- O registry preserva os estados.
- Nenhuma reexecução automática.
- O relatório traz os itens por estado.

**Q-v2:**

- Lote inválido é refeito antes do selo.
- Ausência de julgamento torna os critérios C1–C3 **não avaliáveis** para a variante.
  Ela fica inelegível, e não "aprovada por omissão".

## 15. Integridade, proveniência e isolamento

**Invariantes (H0):**

- toda evidência aceita tem posição exata e é a substring da fonte;
- a única normalização é V2, explícita, restrita e auditável, nunca contada como cópia
  literal;
- nenhum reparo silencioso;
- nenhum descarte sem registro;
- nenhum elemento é promovido a informação cientificamente correta por validade
  estrutural.

**Isolamento:**

- produtor em pacote próprio (`extensions/s51_b_c1v3/`, ADR-052);
- análise e Q-v2 em script próprio (`scripts/s51_c1v3_analysis.py`), que importa os
  auxiliares existentes sem alterar `scripts/s51_c1v2_offline_analysis.py`, cujo hash
  está na proveniência do F4 e da revelação Q;
- o protocolo e as instruções Q v1 continuam selados;
- as assinaturas do produtor C1-v2 (`3e823d85…`), da sessão C1 e do F ficam inalteradas
  e são verificadas por teste;
- registry, decisões e saídas próprios, em `data/` privado;
- E23, C0, C1-v2, revisão Q v1, F3 e F4 só lidos, pela reabertura canônica.

**Proveniência:** cada resultado liga

- o hash do produtor C1-v3;
- prompt e validador da variante;
- `request_sha256`;
- resposta retida;
- veredito antes e depois de V2;
- registros de descarte;
- julgamentos Q-v2 selados.

**Congelamento:**

- deste pré-registro, por hash, antes da E2; o hash é gravado na decisão C1-v3 e
  conferido pelo produtor;
- do protocolo Q-v2, antes do estágio A;
- da configuração escolhida, antes da r2.

## 16. Plano de análise e apresentação

1. **Tabelas por condição**, em P13 (e P10 com C0): classes A06, cobertura, vereditos,
   eventos, A08 utilizável, rubrica e custo, sempre com k/n.
2. **Pareamento por documento** (melhor, pior, igual) de C1-v3 contra C1-v2 e C0. Não
   há testes de hipótese: n é pequeno e a referência é exploratória.
3. **Atribuição:**
   - P contra C1-v2: efeito do prompt;
   - variantes V contra P, sobre as mesmas respostas: efeito do validador;
   - A08-iso contra A08 C1-v2: efeito do prompt A08.
4. **Mecanismos:** tabela M1–M9 com o mecanismo removido, mantido ou novo, por
   documento.
5. **Estabilidade:** concordância r1 × r2 por documento.
6. **Todos os braços** são relatados, inclusive variantes não escolhidas e resultados
   negativos.
7. **Avaliação humana**, relatada à parte, nunca como gold:
   - observação acadêmica do autor, com cerca de 20 itens cegos;
   - especialistas do ARIES, se houver.

## 17. Limitações científicas

- É um conjunto de desenvolvimento, sem avaliação de generalização.
- A magnitude dos ganhos tende a ser otimista: as intervenções foram desenhadas sobre o
  E23.
- n é pequeno: 13 documentos A06, 7 no A08-iso e 3 NEWS no E23.
- Os critérios dependem de um avaliador automatizado exploratório, sem gold.
- O inventário também é automatizado.
- A geração não é reproduzível token a token; a r2 mede só a variação observada.
- Com o A05 fixo, não há conclusões de ponta a ponta sobre a classificação.
- Não há validade epidemiológica ou clínica.
- A avaliação de especialistas (AO-05) é desejada, mas não garantida.

## 18. Recursos, orçamento e autorizações

A aprovação deste pré-registro **não autoriza despesa nem execução LIVE**.

**Base de cálculo:**

- sessões de 3 chamadas levaram de 10,5 a 12,5 min no F3;
- valores em USD usam a tarifa **histórica** de USD 0,268/h, apenas como ordem de
  grandeza. Não é preço atual confirmado, e nenhum valor em USD funciona como corte
  automático de faturamento.

| Nível | Chamadas | Sessões | VM | Tokens | USD (tarifa histórica) |
| --- | --- | --- | --- | --- | --- |
| **Esperado** | ~62 | ~24 | ~24 × 11 min ≈ 4,4 h | ~186 mil (~3 mil/chamada) | ~1,2 |
| **Pior caso histórico observado** | 85 | 36 | 36 × 12,5 min ≈ 7,5 h | 435.200 (teto por chamada) | ~2,0 |
| **Pior caso contratual admitido** | 85 (P·r1 = 52 condicionado à E2) | 36 | 36 sessões até o `terminationTime` (+50 min) ≈ 30 h | 435.200 | ~8,0 |
| **Orçamento autorizado** | Pendente | Pendente | Pendente | Pendente | Pendente |

Notas:

- As 85 chamadas são P·r1 52 + A08-iso 7 + r2 26. R·r2 opcional: +20.
- As 36 sessões são 31 mais 1 vaga reserva por campanha, em 5 campanhas.
- O teto por chamada é de 4.096 tokens de entrada mais 1.024 de reserva de saída; a
  contagem exata é feita pelo preflight local na E2. Os prompts da C1-v2 ficaram entre
  1.425 e 1.756.

**Mecanismos que aplicam os limites (verificáveis):**

| Limite | Mecanismo existente |
| --- | --- |
| ≤ 3 chamadas por sessão | `s41_p.contracts.Limits.max_calls` (1..3); `LiveExecutor(max_calls)`; S42 `INPUT_COUNT` |
| Tempo por chamada | `Limits.attempt_seconds` ≤ 185 s; timeout do `LiveExecutor` |
| Tempo por sessão | Plano S43: STOP lógico (+45), `terminationTime`/STOP do GCE (+50, aplicado pelo próprio GCE) e watchdog local independente; prazo S41 |
| Tokens por chamada e sessão | Preflight exato S49 antes de cada chamada; `Limits.max_total_tokens` (teto por sessão da autorização GCP) |
| Tokens e chamadas totais | Teto da decisão C1-v3 conferido no claim de cada item, como no F (`F_TOKEN_BUDGET_EXCEEDED`) |
| Tentativas | Claim exclusivo por item; zero retry de item reivindicado |
| Número de sessões | Manifesto de campanha com vagas finitas (grupos + 1 reserva); decisão de execução por vaga, de uso único (`used-*` do S41) |
| Custo | **Sem mecanismo de faturamento.** O custo de VM é limitado indiretamente pelo tempo (`terminationTime` por sessão × número de sessões). `cost_bound_usd` e `budget_usd` são limites declarados e conferidos pelo S41 na configuração, não medição nem corte de cobrança |

**Supervisão do operador:**

- preparação por campanha (leitura limpa ≤ 30 min antes, montagem, dry-run): ~30 min ×
  5 = 2,5 h;
- execução com espaçamento de 12 min: ~4,8 h esperadas, ~7,5 h no pior caso histórico;
- passo offline entre as fases: ~0,5 h × 2;
- total esperado de ~8 h; pior caso histórico de ~11 h.

**Avaliação:**

- Q-v2: estágio A, 3 lotes; B1-r1, 3 lotes A06 + até 12 A08; B2, até 3; r2, 3 + 3 +
  até 3. Cerca de 23 lotes esperados, teto de cerca de 31.
- Autor: ~2 h para 20 itens.
- Especialistas: ~2 h, se houver.

**Autorizações necessárias, cada uma própria:**

1. Aprovação e congelamento deste pré-registro e da ADR-052, concedidos no congelamento.
2. Desenvolvimento offline do produtor C1-v3 (E2) e do Q-v2.
3. Estágio A do Q-v2.
4. Decisão C1-v3, no molde da decisão diagnóstica F:
   - escopo P13 e P7;
   - tetos;
   - retenção;
   - validade.
5. Orçamento.
6. Para cada fase LIVE: leitura administrativa, montagem e execução, com decisões de
   sessão v2.
7. R·r2, se proposta.
8. Avaliação por especialistas, se houver encaminhamento institucional.
