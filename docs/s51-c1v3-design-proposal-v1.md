# S51-B — proposta de desenho da condição C1-v3 (v1)

**Status: E0 ENCERRADO pelo responsável em 13/11/2026; histórico da discussão
metodológica.** O pré-registro está no [E1 congelado](s51-c1v3-preregistration-e1-v1.md),
e a arquitetura na [ADR-052](15-decisions.md#adr-052--produtor-c1-v3-em-pacote-próprio-com-fases-a06a08-e-variantes-de-validação). Em caso de divergência, prevalece o E1. As
decisões em aberto da seção 12 foram fechadas no E1. Nada aqui foi implementado ou
executado; o orçamento e a janela LIVE são aprovados à parte.

Fontes:

- TCC I (S1): objetivos AO-04 e AO-05, método e Figura 1;
- [objetivos e escopo](01-project-overview.md);
- [agentes](05-agent-system.md);
- [Protocolo A/B](scientific-evaluation-post-v18-proposal.md);
- [encerramento da C1-v2](s51-b-c1-c1v2-closure-v1.md);
- [comparação C0 × C1-v2](s51-b-c0-c1v2-comparison-v1.md);
- [revisão Q](s51-b-c1-c1v2-q-judge-results-v1.md);
- [diagnóstico F4 e backlog Q+F](s51-b-c1-c1v2-f4-diagnosis-results-v1.md).

## 1. Objetivo, aderência e interpretação

**Objetivo.** A C1-v3 busca que A06 e A08 extraiam e sintetizem mais informação
**pertinente** a AMR e Saúde Única, com toda evidência localizada exatamente no
PreparedDocument. Isso corresponde aos objetivos AO-04 e AO-05 do TCC I. Aumento de
aceitação sem pertinência e fidelidade não é sucesso.

**Lacuna registrada.** O contrato A06 não tem a categoria `disease`, citada no AO-04
("doença, local, data, agente etiológico"). Sua inclusão é objetivo de uma evolução
versionada do contrato (seção 10), não desta condição.

**Declarações que acompanham todo resultado:**

1. O E23 é um **conjunto de desenvolvimento**: as mudanças foram desenhadas a partir
   das suas falhas.
2. Os ganhos nele são **resultados exploratórios internos**.
3. A **r2 mede estabilidade**, não generalização.
4. **Não há estimativa de acurácia populacional** sem referência gold. O Q-v2,
   inclusive seu inventário, é referência automatizada exploratória.
5. **A generalização a documentos novos não será afirmada** sem avaliação
   independente. Esta fica como possibilidade complementar, não obrigatória.

**Preservados sem alteração:**

- o E23, os resultados C0 e C1-v2 e a revisão Q (32 julgamentos selados);
- o diagnóstico F;
- o produtor C1-v2 (`3e823d85…`);
- a observação F3 do rank 2, que continua diagnóstica e nunca vira resultado da C1-v2.

## 2. Populações fixas

| População | Documentos [F] | Uso |
| --- | --- | --- |
| A06 e A08 de ponta a ponta | **13** encaminhados pelo A05 selado da C1-v2: ranks 1, 3, 4, 6, 8, 10, 11, 12, 15, 20, 21, 22, 23 | Denominador fixo em todas as condições |
| Comparação com C0 | **10** da interseção: ranks 3, 4, 6, 10, 11, 12, 15, 20, 21, 23 | C0 × C1-v2 × C1-v3 |
| A08-iso | **7** com A06 aceito na C1-v2: ranks 1, 3, 6, 8, 11, 12, 15 | Prompt A08 isolado, pareado com o A08 C1-v2 |
| Regressão | 12 respostas F3 retidas | V-F |

- O A05 é fixo: upstream selado da C1-v2, sem chamadas A05.
- O rank 2 fica fora das comparações pareadas.

## 3. Hipóteses e mecanismos Q+F

| Hipótese | Intervenção | Mecanismos | Evidência Q+F |
| --- | --- | --- | --- |
| H0 | Invariantes da seção 4 | — | — |
| H1 (prompt A06) | Termos centrais de AMR; título como fonte de evidência; definições das categorias atuais e dos tipos de evento; exemplos sintéticos completos do envelope JSON; extração fundamentada e redução de abstenção injustificada; cópia caractere a caractere; ligação só a menções da própria cláusula (regra local mantida) | M1, M2, M3 (categorias atuais), M6 (prompt), M8, M9 (prompt) | Q: 6/7 vazios injustificados [J]; 32/35 omissões potencialmente citáveis [F]; 5 termos únicos só no título [F]. F: `r04`, `r10`, `r22`, `r23` [F] |
| H2a-V1 (validador A06) | Aceitação parcial auditável com cascata (seção 5) | M4 | F: 21/30 menções e 1/7 eventos individualmente válidos descartados [F] |
| H2a-V2 (validador A06 e A08) | Regra de comparação tipográfica restrita (seção 5) | M9 | F: U+2011 em 4 citações de `r11`, `r12`, `r23` [F] |
| H3 (prompt A08) | Uma frase literal completa por trecho, igual ao validador C1-v2; exemplos corretos do envelope; preservação de qualificadores, contexto, incerteza e negação | M7, M8 | F: 8 trechos de várias frases e envelope aninhado em `r06`/`r08` [F]; Q: só 2 resumos aceitos [J] |

## 4. Invariantes (H0)

- Toda evidência aceita tem posição exata no texto original e é exatamente a
  substring da fonte nessa posição.
- A única normalização é V2: explícita, restrita, auditável, e nunca classificada como
  cópia literal.
- Nenhum reparo silencioso. JSON estruturalmente ambíguo (por exemplo, chaves
  duplicadas) é rejeitado em todas as variantes.
- Nenhum elemento descartado sem motivo e evidência registrados.
- Nenhuma alteração no produtor C1-v2.
- A validade estrutural não promove nenhum elemento a informação cientificamente
  correta.

## 5. Regras dos validadores candidatos

**V1 — aceitação parcial do A06.**

- Cada menção é validada individualmente.
- Menção inválida é descartada, com o elemento, a regra violada, o motivo e a
  evidência registrados.
- **Cascata:** um evento que dependa de qualquer menção descartada, ou que seja ele
  próprio inválido, é descartado **integralmente**. O vínculo nunca é removido sozinho,
  porque isso mudaria a semântica da relação.
- Resultado `PARTIAL` quando sobra ao menos um elemento.
- Se o modelo propôs elementos e todos foram descartados, o resultado é
  `REJECTED_ALL_DISCARDED`. Uma resposta originalmente vazia (`mentions: []`) continua
  vazia aceita.
- Envelope inválido ou ambíguo continua rejeitado, sem reparo.

**V2 — comparação tipográfica restrita (A06 e A08).**

- **Quando age:** só depois de a comparação literal exata falhar com
  `EVIDENCE_NOT_FOUND`. Um resultado `EVIDENCE_AMBIGUOUS` na comparação exata continua
  ambíguo.
- **O que faz:** aplica o mapeamento U+2010 e U+2011 → U+002D **à citação e ao campo da
  fonte**, só para comparar. O mapeamento é de um caractere para um, então os offsets
  do texto normalizado coincidem com os do original.
- **Quando aceita:** só se a citação normalizada ocorrer exatamente uma vez no campo
  normalizado. Mais de uma ocorrência continua ambígua e é rejeitada.
- **Evidência registrada:**
  - a posição exata no original;
  - o texto da fonte nessa posição, que é o texto da evidência aceita;
  - a citação como o modelo a produziu;
  - a transformação aplicada (mapeamento e posições afetadas na citação e na fonte);
  - o resultado da validação antes e depois.
- **Marcação:** `MATCH_AFTER_TYPOGRAPHIC_NORMALIZATION`, nunca "cópia literal". É
  contado à parte dos matches literais.

## 6. Matriz experimental

| Braço | Prompts | Validadores | Execução | Isola |
| --- | --- | --- | --- | --- |
| C0 | Baseline determinística | — | Selada | Referência sem LLM (10 documentos) |
| C1-v2 | C1-v2 | C1-v2 | Selada | Referência LLM (13 documentos) |
| V-F | — | V2, V1, V1+V2 | Offline sobre as 12 respostas F3 | Regras sobre falhas conhecidas |
| P·r1 | H1 + H3 | Variantes P (originais), P+V2, P+V1, P+V1+V2 | LIVE em duas fases (seção 7) | Prompt (variante P) e validadores (demais variantes), sobre as mesmas respostas A06 |
| A08-iso | H3 só no A08, sobre o A06 selado da C1-v2 | Original; V2 offline | LIVE, 7 chamadas, até 3 por sessão | Prompt A08 sem mudança a montante |
| r2 | Configuração escolhida e congelada | A da configuração | LIVE em duas fases | Estabilidade, sem ajustes |
| R·r2 | C1-v2 | C1-v2 | Só com autorização, se a r2 for instável | Variação da referência |
| PV (H2b) | — | — | Não incluído | Seção 10 |

## 7. Execução em duas fases e A08 por variante

As chamadas são itens independentes, até 3 por sessão, como no diagnóstico F. Os
limites S41/S49 e o encerramento supervisionado S42/S43 não mudam.

**Fase A06.**

- 13 requisições A06, com o A05 selado como upstream.
- Respostas brutas retidas em privado, como no F.

**Passo offline entre as fases.**

- Para cada documento e cada variante (P, P+V2, P+V1, P+V1+V2), calcula o desfecho
  A06:
  - aceita (completa, `PARTIAL` ou vazia);
  - rejeitada (`REJECTED` ou `REJECTED_ALL_DISCARDED`).
- Para cada desfecho aceito, gera o **upstream A08** e o hash da requisição A08
  correspondente (`request_sha256` da carga A08 com aquele upstream).

**Fase A08.**

- Uma chamada por **par distinto** (documento, `request_sha256`).
- Variantes cujo upstream gera a mesma requisição compartilham a chamada. Variantes
  com upstreams diferentes nunca compartilham.
- Cada resultado A08 é ligado ao hash do seu upstream. O resultado A08 da variante X
  no documento d é exatamente a chamada com o hash do upstream de X em d.
- O validador A08 da variante (original ou V2) é aplicado offline à resposta retida.

**Teto.**

- Uma resposta aceita pelo validador original é aceita igual por todas as variantes,
  então tem 1 upstream.
- Só respostas rejeitadas pelo original podem ter até 3 upstreams distintos.
- Teto da P·r1: 13 A06 + 39 A08 = **52 chamadas**. É o máximo teórico, e por isso
  não há como extrapolar.

**Política determinística se o orçamento aprovado for menor que o teto.**

- Os pares A08 são executados na ordem das variantes (P, P+V2, P+V1, P+V1+V2) e, dentro
  de cada variante, por rank.
- Um par não executado fica `A08_NOT_EVALUATED_BUDGET`.
- Uma variante com qualquer par não executado é **inelegível**, porque não pode cumprir
  o critério A08.

**Upstream do A08 registrado à parte:**

- vazio (0 menções);
- parcial (descartes V1);
- completo;
- além da classe A06 do documento.

O A08 executa sempre que o A06 é aceito, inclusive vazio, como na C1-v2.

## 8. Métricas, classes e critérios

### Classes do A06

São mutuamente exclusivas e exaustivas, determinísticas, aplicadas aos mesmos 13
documentos em todas as condições. Definições:

- **C\*:** conjunto de itens centrais do inventário Q-v2 (seção 9) com citação literal
  válida, isto é, ocorrência única em algum campo admitido pelo contrato. Itens centrais
  sem nenhuma citação única são contados à parte, como limitação do contrato.
- **M:** conjunto de menções aceitas.
- **Itens cobertos:** itens de C\* que recebem uma correspondência pela regra da
  seção 9.

A primeira regra que se aplica define a classe:

| Ordem | Regra | Classe |
| --- | --- | --- |
| 1 | Nenhuma saída aceita (rejeitada, todos descartados ou envelope ambíguo) | `REJEITADA` |
| 2 | Aceita, M vazio, C\* vazio | `VAZIA_JUSTIFICADA` |
| 3 | Aceita, M vazio, C\* não vazio | `VAZIA_INJUSTIFICADA` |
| 4 | M não vazio, C\* vazio | `MENCOES_SEM_REFERENCIA_CENTRAL` |
| 5 | M não vazio, nenhum item de C\* coberto | `NAO_INFORMATIVA` |
| 6 | Alguns, mas não todos, os itens de C\* cobertos | `PARCIALMENTE_INFORMATIVA` |
| 7 | Todos os itens de C\* cobertos | `INFORMATIVA` |

### Métricas do A06

Por condição, sobre 13 documentos. Toda proporção vem com k/n.

- Distribuição dos 13 documentos nas 7 classes.
- Cobertura efetiva por documento (itens de C\* cobertos sobre |C\*|, com rejeitadas
  valendo 0), em k/m e somada.
- Menções aceitas por veredito Q-v2:
  - `CORRETA`;
  - `CATEGORIA_ERRADA`;
  - `FORA_DE_ESCOPO`;
  - `SEM_FUNDAMENTO` (o trecho não sustenta a menção).
- Eventos aceitos: ligação local válida; julgados sustentados ou `SEM_FUNDAMENTO`.
- Descartes V1 por regra; matches V2 contados à parte dos literais; rejeições por
  mecanismo M.

### Métricas do A08

- Aceitos (k/13 de ponta a ponta).
- **Documentos com resumo utilizável:** aceito, fidelidade 2, nenhuma afirmação não
  sustentada e utilidade ≥ 1.
- Rubrica 0–2 por dimensão, em distribuição, sem somar dimensões:
  - fidelidade e qualificadores;
  - cobertura de unidades essenciais;
  - clareza;
  - concisão;
  - utilidade de triagem.
- Afirmações não sustentadas.
- No A08-iso, comparação pareada nos 7 documentos.
- Os 2 resumos `GOOD` da C1-v2 são contexto, nunca base única de conclusão.

**Comum aos dois agentes:**

- estabilidade r1 × r2;
- custo: tokens por agente, latência, sessões, minutos de VM.

### Critérios de correção

Aplicados à configuração e baseados no avaliador exploratório. São critério de
escolha, **não garantia de validade científica**. Com n = menções aceitas da
configuração nos 13 documentos:

| Erro | Gravidade | Tolerância |
| --- | --- | --- |
| `SEM_FUNDAMENTO` (menção ou evento) | Crítica | **0** |
| `FORA_DE_ESCOPO` | Alta | ≤ ⌊0,10·n⌋ |
| `CATEGORIA_ERRADA` | Moderada (o termo é pertinente, o rótulo não) | ≤ ⌊0,20·n⌋ |
| Por documento | — | Em nenhum documento os erros somados superam as menções corretas |

Exemplos sintéticos:

| n | `SEM_FUNDAMENTO` | `FORA_DE_ESCOPO` | `CATEGORIA_ERRADA` |
| --- | --- | --- | --- |
| 3 | 0 | 0 | 0 |
| 8 | 0 | 0 | ≤ 1 |
| 25 | 0 | ≤ 2 | ≤ 5 |

Com poucas menções, a tolerância cai a zero: não há margem proporcional com n pequeno.

### Critérios de escolha

1. Gates H0.
2. Critérios de correção.
3. **Cobertura sem mascarar rejeição:** documentos `PARCIALMENTE_INFORMATIVA` +
   `INFORMATIVA` acima dos da C1-v2, calculados com o mesmo inventário.
4. **A08:** nenhuma afirmação não sustentada; documentos com resumo utilizável não
   inferiores à C1-v2 (2/13) de ponta a ponta; nenhuma piora pareada no A08-iso.

Também relatado, mas não usado como critério de escolha: `VAZIA_INJUSTIFICADA` ≤ 2 de
13, que nunca vale sozinho.

**Regra de escolha:**

- ordem única: **P → P+V2 → P+V1 → P+V1+V2**;
- é escolhida a primeira variante que satisfaça 1 a 4, sem exceção por cobertura
  adicional de variante mais complexa;
- as demais variantes são relatadas como evidência comparativa secundária;
- a configuração escolhida é congelada e selada antes da r2;
- se nenhuma satisfizer, a C1-v3 é relatada como não bem-sucedida no E23, com
  diagnóstico por mecanismo e sem ajuste adicional.

**Confirmação r2:**

- **Estável:** os critérios 1 a 4 se mantêm e a classe A06 muda em no máximo 3 dos 13
  documentos.
- **Instável:** caso contrário. A R·r2 pode ser proposta, sem execução automática.
- A r2 nunca orienta ajustes.

## 9. Q-v2

O Q-v2 reaproveita o mecanismo validado na revisão Q:

- lotes de até 5 itens;
- sessões novas e independentes do Claude Code, nunca fork;
- pacotes neutros;
- validação literal das citações;
- selo antes da revelação;
- sem API.

O protocolo é novo e versionado. É referência exploratória, nunca gold, sem P/R/F1.

**Estágio A — inventário.**

- Selado antes da fase A06 da P·r1.
- O avaliador vê só o documento e lista os itens centrais e secundários de AMR e Saúde
  Única. Cada item traz:
  - a categoria do contrato atual;
  - formas de superfície literais;
  - as citações;
  - a marcação central.
- Também lista as unidades essenciais para um resumo, como na proposta pós-v18.
- É comum a todas as condições e independente das saídas.

**Estágio B — saídas, cego à condição, ordem aleatória.**

- **A06:** veredito por menção e evento.
- **A08:** rubrica e afirmações não sustentadas.
- Saídas idênticas são julgadas uma vez.
- Vazios não são julgados: a classe vem do inventário.
- **B-r1:** C0, C1-v2, as saídas distintas das variantes de P·r1 e o A08-iso, **antes
  da escolha**.
- **B-r2:** só a configuração congelada.
- Os 32 julgamentos Q v1 continuam selados e não são reutilizados.

**Regra de correspondência menção ↔ item.** Determinística, e exige as três
condições:

1. mesma categoria;
2. o texto da menção contém uma forma de superfície do item, ou está contido nela;
3. a menção julgada `CORRETA` no estágio B.

A sobreposição literal sozinha nunca basta quando categoria ou sentido diferem. Uma
menção pode cobrir mais de um item se cumprir as três condições para cada um. A
cobertura conta itens, não menções.

**Avaliação humana:**

- **Observação acadêmica do autor:** cerca de 20 itens, cega à condição, mesma
  rubrica, declarada como avaliação exploratória.
- **Especialistas do ARIES (AO-05):** etapa desejada, dependente de disponibilidade e
  formalização (S25); não tratada como garantida.

## 10. Mudanças contratuais adiadas

| Mudança | Mecanismo | Gatilho para propor |
| --- | --- | --- |
| H2b: ocorrência indicada pelo modelo | M5 | ≥ 3 dos 13 documentos ainda perdendo menções por unicidade após P+V |
| H2b: relações entre frases (`CROSS_SENTENCE`) | M6 | ≥ 3 eventos julgados sustentados descartados por não serem locais |
| Categoria `disease` | M3; lacuna do AO-04 | Objetivo registrado de evolução versionada do contrato |
| A08 com frases completas consecutivas | M7 | Se a regra de uma frase reduzir a utilidade julgada |
| Normalização além de U+2010/U+2011 | M9 | Só com evidência de outras variantes |

Cada mudança exige uma versão contratual, evidência e pré-registro próprios.

## 11. Recursos revisados

Base medida:

- até cerca de 2,8 mil tokens por chamada (entrada de até 1,8 mil + reserva de saída
  de 1.024);
- F3: cerca de 2,1 mil efetivos por chamada;
- sessões de até 3 chamadas levaram de 10,5 a 12,5 min no F3;
- tarifa histórica de VM USD 0,268/h, não reconfirmada, sem disco e rede.

| Execução | Chamadas (teto) | Sessões (teto) | Esperado |
| --- | --- | --- | --- |
| P·r1, fase A06 | 13 | 5 | 13 chamadas, 5 sessões |
| P·r1, fase A08 | ≤ 39 | ≤ 13 | ~19 chamadas, ~7 sessões (supondo cerca de 6 rejeitadas pelo original, como na C1-v2) |
| A08-iso | 7 | 3 | 7 chamadas, 3 sessões |
| r2, fase A06 | 13 | 5 | 13, 5 |
| r2, fase A08 | ≤ 13 | ≤ 5 | ~10, ~4 |
| **Total** | **≤ 85** | **≤ 31** | **~62 chamadas, ~24 sessões** |
| R·r2 (opcional, autorização própria) | ≤ 20 | ≤ 7 | — |

| Recurso | Teto | Esperado |
| --- | --- | --- |
| Tokens | ≤ 238 mil | ~135–145 mil |
| VM | ≤ 6,2 h | ~4,8 h |
| USD de VM | ≤ 1,7 | ~1,3 |
| Operador presente | ~7 h | ~5 h, mais o passo offline entre as fases |
| Q-v2 estágio A | 3 lotes | 3 lotes |
| Q-v2 B-r1 | ~108 itens, 22 lotes | ~70 itens, 14 lotes |
| Q-v2 B-r2 | ≤ 26 itens, 6 lotes | ≤ 26 itens, 6 lotes |
| Observação do autor | ~2 h | ~2 h |

O orçamento definitivo é aprovado à parte. A estimativa esperada não é garantida; vale
o teto.

**Infraestrutura reaproveitada:**

- S41/S42/S43/S49;
- campanha e claims do F (itens independentes, até 3 por sessão, sem retry);
- retenção privada;
- entrypoint versionado;
- selo Q;
- os auxiliares de `scripts/s51_c1v2_offline_analysis.py`, importados por um script próprio da C1-v3, sem alterar o script original (ver E1).

## 12. Sequência e decisões em aberto

| Etapa | Conteúdo | Inferência ou GCP |
| --- | --- | --- |
| E1 | Pré-registro congelado e ADR | Não |
| E2 | Produtor C1-v3 em pacote próprio, fora das assinaturas C1-v2 e F: prompts H1/H3; V1/V2 como funções puras; fases A06/A08; hash de upstream; retenção. Testes offline com fixtures sintéticas, regressão F3 e assinaturas intactas | Não |
| E3 | V-F | Não |
| E4 | Protocolo Q-v2 congelado e estágio A selado | Não; em paralelo a E2–E3 |
| E5 | P·r1 (fase A06 → passo offline → fase A08) e A08-iso | Sim |
| E6 | Variantes offline, Q-v2 B-r1, escolha e congelamento | Não |
| E7 | r2 e Q-v2 B-r2 | Sim |
| E8 | Observação do autor; especialistas, se viável | Não |
| E9 | Relatório | Não |

**Decisões indispensáveis ainda abertas:**

1. **Execução em duas fases** (A06 e depois A08, itens independentes, até 3 por
   sessão) para P·r1 e r2, em lugar de uma sessão por documento. É necessária para
   tratar a multiplicidade de upstreams dentro do limite de 3 chamadas por sessão.
2. **Tolerâncias de correção** da seção 8: 0 / ⌊0,10·n⌋ / ⌊0,20·n⌋ e a regra por
   documento.
3. **Limite de estabilidade da r2:** classe A06 mudando em até 3 dos 13 documentos.

Valores padrão, alteráveis no E1 sem afetar o desenho:

- pacote `extensions/s51_b_c1v3/`;
- ADR-052.
