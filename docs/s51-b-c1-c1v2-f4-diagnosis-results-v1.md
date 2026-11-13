# S51-B C1-v2 — diagnóstico F: execução F3 e análise F4 (v1)

**Status: F3 EXECUTADO em 13/11/2026 (12 envios, 4 sessões, sem retry); F4 EXECUTADO
OFFLINE em 13/11/2026.** O F4 não fez inferência, chamada ao modelo nem operação GCP. O
produtor C1-v2, o lote selado, o E23 e os 32 julgamentos Q estão inalterados. Os
resultados são diagnósticos: ficam fora dos denominadores da C1-v2 e não são métricas
de qualidade científica. Nenhuma melhoria proposta aqui foi implementada.

Documentos relacionados:

- [F0](s51-b-c1-c1v2-f0-request-reconstruction-v1.md): as 12 requisições reconstruídas;
- [executor F1](s51-b-c1-c1v2-f1-diagnostic-executor-v1.md);
- [resultados da revisão Q](s51-b-c1-c1v2-q-judge-results-v1.md);
- [encerramento da C1-v2](s51-b-c1-c1v2-closure-v1.md).

| Marca | Significado |
| --- | --- |
| **[F]** | Fato verificado nos artefatos selados, retidos ou recalculados |
| **[J]** | Julgamento exploratório automatizado (revisão Q), nunca referência gold |
| **[H]** | Hipótese de causa, não verificada |
| **[M]** | Melhoria candidata, não implementada nem testada |

Respostas brutas e trechos dos documentos ficam só no diretório privado. Este documento
traz identificadores, contagens, códigos e categorias.

## 1. Execução F3

| Item | Resultado [F] |
| --- | --- |
| Campanha | `f3-v1`, hash `5e511bc2…`; janela supervisionada iniciada em 13/11/2026 18:00 BRT (21:00Z) |
| Autorizações | decisão diagnóstica `c86811fc…` (LUIZ MOLONI); 5 decisões de execução v2, uma por vaga |
| Sessões | 4 de 4 `DIAGNOSTIC_SESSION_COMPLETED`: S41 `COMPLETE`, shutdown `TERMINATED`, operações assentadas, scheduling da própria sessão `CLEARED` |
| Horários | 21:00–21:11, 21:12–21:23, 21:24–21:35 e 21:36–21:49Z; vaga reserva não usada |
| Envios | 12 de 12, um por item, zero retry, zero fallback |
| Tokens | 25.024 no total (autorizado: 31.595); entrada idêntica à autorizada em cada item |
| Duração por chamada | 61,8 a 119,5 s |
| VM depois da campanha | leitura independente: `TERMINATED`, sem `terminationTime`, zero operações, firewall `bb298e70…` |

## 2. Integridade e proveniência do F4

Antes de qualquer análise, `f4_integrity` reabre e confere [F]:

- a decisão diagnóstica, validada no seu próprio instante de emissão, com os 12 itens
  derivados do lote selado;
- produtor `3e823d85…` e lote C1-v2 `COMPLETE` (manifesto `5a56e871…`, último
  checkpoint `4f265ecf…`);
- no registry, para cada item, os 4 arquivos esperados:
  - exatamente um claim, com o `request_sha256` e os tokens autorizados;
  - a resposta retida, com hash igual ao do desfecho;
- os 4 fechamentos de sessão e os recibos S41, todos `TERMINATED`;
- o executor F1 igual ao das 5 vagas da campanha;
- o selo Q `e20eda28…` e os arquivos da revelação.

Qualquer divergência recusa a análise inteira (`F4_EVIDENCE_REJECTED`). O teste de
adulteração muda um byte de uma resposta retida e confirma a recusa.

**Separação entre origens.** O compilado guarda em blocos separados:

- `original`: o status e o motivo selados na C1-v2 e a observação de desempenho selada.
  A resposta original nunca foi retida.
- `diagnostic`: o reparse da resposta F3 e a referência privada à resposta bruta (caminho
  e SHA-256).

Os arquivos retidos são só lidos. A saída é escrita uma vez, em diretório novo, com
permissão 0600.

**Versões da saída.** A saída `v1` do F4 classificou citações de várias frases como
"segmentação". A inspeção mostrou que as fronteiras internas são fins reais de frase:

- em 9 das 10 fronteiras, um fim de frase;
- 1 de 10 é uma abreviação ou inicial.

A regra descritiva foi corrigida, com a detecção de variantes tipográficas e chaves
duplicadas, e a saída canônica é a `v2` (`compiled.json` `ade83b97…`). Ela foi produzida
pelo script de SHA-256 `5fc2d799…`, idêntico ao script versionado. A `v1` (manifesto
`4c98c571…`) fica preservada sem alteração e marcada `SUPERSEDED` num registro privado
separado (`f4-outputs-status.json`, ao lado dos registros do F2). Classificações e
reparse são idênticos nas duas.

## 3. Populações e denominadores

Cada população tem um denominador próprio e responde a uma pergunta diferente. Os
números não se somam entre linhas.

| Agente | População na C1-v2 [F] | n | Estudada em | Pergunta | Natureza da medida |
| --- | --- | --- | --- | --- | --- |
| A06 | Envios aceitos pelo validador, vazios | 6 de 13 (ranks 1, 3, 8, 11, 12, 15) | Revisão Q | O vazio se justifica? | Cobertura e qualidade [J]; todos julgados `UNJUSTIFIED_EMPTY` |
| A06 | Envio aceito com conteúdo | 1 de 13 (rank 6, 1 menção) | Revisão Q | A extração é correta e suficiente? | Qualidade [J]: menção `CORRECT`, saída `PARTIAL` |
| A06 | Envios rejeitados | 6 de 13 (ranks 4, 10, 20, 21, 22, 23) | F4 | Por que o contrato rejeitou? | Conformidade contratual [F]; qualidade não julgada |
| A08 | Envios aceitos | 2 de 7 (ranks 1 e 3) | Revisão Q | O resumo é bom? | Qualidade [J]: os dois `GOOD` |
| A08 | Envios rejeitados | 5 de 7 (ranks 6, 8, 11, 12, 15) | F4 | Por que o contrato rejeitou? | Conformidade contratual [F]; qualidade não julgada |
| A05 | Envio que não chegou ao modelo | 1 de 23 (rank 2) | F4 | Qual seria a decisão? | Observação diagnóstica [F] |

Fora dessas populações: 10 A06 e 16 A08 `SKIPPED` por decisão ou falha a montante
[F]. Os 22 A05 aceitos estão na comparação C0 × C1-v2 e na revisão Q.

## 4. Método

1. **Reparse canônico.** `c1v2_protocol.parse` com o upstream selado, sem alterar parser
   nem validador. O reparse precisa reproduzir o desfecho gravado na execução
   (`F4_REPARSE_DIVERGES_FROM_EXECUTION`); reproduziu nos 12.
2. **Código de falha.** `s49.diagnostics.failure()` na exceção real; ele expõe a causa
   interna de `INVALID_LITERAL_EVIDENCE` (`EVIDENCE_AMBIGUOUS` ou `EVIDENCE_NOT_FOUND`).
3. **Análise por elemento, descritiva.** Cada menção, evento e trecho é conferido contra
   cada regra do parser e do validador, na ordem do parser:
   - literalidade e unicidade por campo, com ocorrências nos dois campos;
   - chaves, categoria e tipo de evento;
   - qualificadores;
   - contenção das menções ligadas na cláusula do evento;
   - unidade de frase no A08.

   Conta as partes **individualmente válidas** pelas regras. Não muda o desfecho
   oficial.
4. **Classificação**, separando status e motivo:
   - `REPRODUZIDO`: mesmo status e mesmo motivo específico selado;
   - `DIVERGENTE`: outro status ou outro motivo;
   - `PRIMEIRA_OBSERVAÇÃO`: o item original não chegou ao modelo.

Limite essencial: a C1-v2 não reteve respostas brutas. Coincidência de status, motivo e
tokens **não prova** que a resposta F3 seja textualmente igual à original.

## 5. Resultados por requisição

| Item | Motivo selado na C1-v2 [F] | Código `failure()` no F3 [F] | Classe [F] | Primeira regra violada [F] | Partes individualmente válidas [F] | Tokens de saída F3 / C1-v2 [F] |
| --- | --- | --- | --- | --- | --- | --- |
| `r02-A05` | `OPERATIONAL_ERROR` sem envio | — (aceito) | `PRIMEIRA_OBSERVAÇÃO` | — | resposta aceita | 274 / — |
| `r04-A06` | `INVALID_LITERAL_EVIDENCE` | `EVIDENCE_AMBIGUOUS` | `REPRODUZIDO` | menção 3: citação repetida | 10/15 menções, 1/3 eventos | 844 / 570 |
| `r10-A06` | `INVALID_JSON_RESPONSE` | `INVALID_JSON_RESPONSE` | `REPRODUZIDO` | JSON com `mentions` e `events` duplicados | não decodificável | 777 / 787 |
| `r20-A06` | relação sem evidência local | `UNCLASSIFIED_ERROR` | `REPRODUZIDO` | evento 0: ligação fora da cláusula | 1/1 menção, 0/1 evento | 452 / 452 |
| `r21-A06` | `INVALID_LITERAL_EVIDENCE` | `EVIDENCE_AMBIGUOUS` | `REPRODUZIDO` | menção 1: citação repetida | 4/6 menções, 0/1 evento | 526 / 538 |
| `r22-A06` | relação sem evidência local | `UNCLASSIFIED_ERROR` | `REPRODUZIDO` | evento 0: ligação fora da cláusula | 2/2 menções, 0/1 evento | 444 / 446 |
| `r23-A06` | `INVALID_LITERAL_EVIDENCE` | `EVIDENCE_AMBIGUOUS` | `REPRODUZIDO` | menção 1: citação repetida | 4/6 menções, 0/1 evento | 790 / 790 |
| `r06-A08` | chaves ausentes ou desconhecidas | `RESPONSE_SCHEMA_MISMATCH` | `REPRODUZIDO` | `context_references` dentro de `result` | 1/3 trechos | 277 / 277 |
| `r08-A08` | chaves ausentes ou desconhecidas | `RESPONSE_SCHEMA_MISMATCH` | `REPRODUZIDO` | `context_references` dentro de `result` | 0/3 trechos | 377 / 369 |
| `r11-A08` | `INVALID_LITERAL_EVIDENCE` | `EVIDENCE_NOT_FOUND` | `REPRODUZIDO` | trecho 0 não literal | 0/3 trechos | 303 / 316 |
| `r12-A08` | `INVALID_LITERAL_EVIDENCE` | `EVIDENCE_NOT_FOUND` | `REPRODUZIDO` | trecho 1 não literal | 2/3 trechos | 281 / 289 |
| `r15-A08` | `SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT` | `UNCLASSIFIED_ERROR` | `REPRODUZIDO` | trecho 0 com várias frases | 0/3 trechos | 372 / 369 |

**Síntese [F]:**

- **Reprodução:** os 11 itens rejeitados reproduzem **status e motivo específico**; o
  rank 2 é a primeira observação.
- **Tokens de saída:** iguais em 3 itens (`r06`, `r20`, `r23`). Nos outros 8 diferem de
  2 a 274 tokens (`r04`: 844 contra 570), apesar de temperatura 0 e seed 37. A geração
  não foi reproduzível token a token, mas o modo de falha foi estável nos 11.
- **`failure()`:** devolve `UNCLASSIFIED_ERROR` para "relação sem evidência local" e
  para `SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT`, como o F0 previa. A análise por elemento
  supre essa lacuna.

## 6. A05 do rank 2: primeira observação

[F] A requisição que nunca chegou ao modelo na C1-v2 (`s51v2-sci-006`) foi aceita no
F3:

- `classified`, `relevant`, `TOPIC_AMR`, com 1.756 tokens de entrada e 274 de saída.

[F] É o mesmo rótulo do C0 (`relevant`) e do avaliador Q [J] (`RELEVANT`). Isso é
concordância, não acurácia. É uma observação diagnóstica: não substitui o
`OPERATIONAL_ERROR` selado nem entra nos denominadores da C1-v2.

## 7. A06: seis respostas rejeitadas

| Item | Natureza da rejeição | Leitura |
| --- | --- | --- |
| `r10` | **Erro de geração** [F] | O objeto `result` repete as chaves `mentions` e `events`. `json.loads` aceitaria; o `strict_json` recusa chaves duplicadas, corretamente, porque o conteúdo seria ambíguo. |
| `r22` | **Erro de geração** [F] | O evento liga duas menções: uma dentro da cláusula, válida, e outra de outra cláusula. A análise por elemento não acusa nenhuma outra violação; [H] sem essa ligação excedente, a resposta passaria pelas regras verificadas. |
| `r20` | **Restrição contratual com componente semântico** [F] | A única menção ligada não aparece na cláusula do evento (0 ocorrências na cláusula, 1 no campo). O modelo relacionou o evento a um termo de outra frase, como numa anáfora; o contrato só admite menção contida na cláusula. |
| `r04` | **Restrição contratual**, em parte contornável [F] | 5 de 15 menções citam termos repetidos no `prepared_text` (2 a 12 ocorrências). Desses, 2 ocorrem uma única vez no título (errata Q, seção 6) e poderiam ser citados por lá; 3 não são citáveis de forma única em nenhum campo. Dos 3 eventos, 1 é válido. Uma ligação aponta para um termo presente na cláusula mas repetido no campo; outra, para uma menção de outra cláusula. |
| `r21` | **Restrição contratual** [F] | 2 menções repetidas só no texto (2 e 7 ocorrências). O único evento liga duas menções de outra cláusula e declara um local não ligado (`location_index`). |
| `r23` | **Restrição contratual e erro de geração** [F] | 2 menções repetidas só no texto. A cláusula do evento não é literal: o modelo trocou o hífen ASCII pelo hífen não separável (U+2011). O evento também liga menção de outra cláusula e declara uma data não ligada. |

Partes aproveitáveis dentro das respostas rejeitadas [F], nas **5 respostas
analisáveis por elemento** (`r04`, `r20`, `r21`, `r22`, `r23`):

- **Menções:** 21 de 30 individualmente válidas (literais, únicas no campo e de
  categoria conhecida).
- **Eventos:** 1 de 7 válido.
- **`r10` fora da contagem:** o JSON não é decodificável, então não há elementos a
  contar. Ela não entra como extração sem entidades.
- **O validador rejeita a resposta inteira quando um único elemento falha.** Isso
  confirma a hipótese Q. "Válido" aqui é validade estrutural pelas regras: não diz se a
  menção é pertinente, se a categoria está certa ou se é cientificamente correta. Isso
  não foi julgado no F4.

Ligação entre menções e eventos, ranks 20 e 22 em especial [F]:

- Em 6 eventos, alguma ligação aponta para fora da cláusula.
- Em 5 desses eventos, o termo ligado **não ocorre na cláusula**: são relações entre
  frases (`r04` evento 1, `r20`, `r21`, `r22` e `r23`).
- Em 1 evento (`r04` evento 2), o termo está na cláusula mas se repete no campo, e a
  menção foi citada em outra ocorrência.
- Em 2 eventos (`r04` evento 2 e `r22`) havia, ao mesmo tempo, menção válida dentro da
  cláusula; só em `r22` essa ligação excedente é a única violação da resposta.

[H] A regra "menção contida na cláusula" e a regra "citação única no campo" são cada
uma razoável, mas juntas tornam irrepresentáveis eventos cujo sujeito está em outra
frase ou se repete no texto.

## 8. A08: cinco respostas rejeitadas

| Item | Natureza | Leitura [F] |
| --- | --- | --- |
| `r06`, `r08` | **Formato** (e conteúdo) | `context_references` foi aninhado em `result`, em vez de ficar no envelope externo, o que basta para a rejeição. Além disso, 5 dos 6 trechos juntam 2 períodos completos consecutivos, o que também violaria a regra de unidade. |
| `r15` | **Contrato** | Os 3 trechos são literais e únicos, mas juntam 2 ou 3 períodos completos. O validador aceita uma unidade de frase ou o campo inteiro; o prompt S49 pede "complete literal sentences", no plural. |
| `r11` | **Literalidade** | Nenhum dos 3 trechos é literal. Em 2, o modelo trocou o hífen ASCII pelo não separável (U+2011); no outro, há troca de uma letra. Depois da divergência, o restante do trecho volta a coincidir com o texto. |
| `r12` | **Literalidade** | 2 trechos válidos (uma frase cada); o terceiro tem o hífen U+2011. |

Síntese [F]:

- **Trechos:** 3 de 15 individualmente válidos.
- **Duas causas cobrem os 5 itens:**
  - incompatibilidade entre o pedido de "frases" e a unidade única exigida, que aparece
    em 3 itens e 8 trechos;
  - a variante tipográfica do hífen, em 2 itens e 3 trechos.
- **Formato:** soma-se o aninhamento em 2 itens.
- **Segmentação:** nenhuma rejeição do A08 decorre de erro do segmentador. Das 10
  fronteiras internas dos trechos de várias frases, 9 são fins reais de frase e 1 é
  abreviação ou inicial (`r15`).
- **Normalização de espaços:** nenhum caso.

## 9. Síntese Q+F

| Hipótese ou achado Q | Evidência F | Situação |
| --- | --- | --- |
| A06 rejeita a resposta inteira mesmo com partes aproveitáveis (backlog Q 2) | 21/30 menções e 1/7 eventos válidos em respostas rejeitadas [F] | **Confirmada** estruturalmente; aproveitamento científico não julgado |
| Unicidade no campo impede citar termos repetidos (errata Q) | `EVIDENCE_AMBIGUOUS` em `r04`, `r21` e `r23` [F]; em `r04`, 2 de 5 eram únicos no título | **Confirmada e refinada**: parte é limitação do contrato, parte é não usar o título |
| Ligação menção–evento nos ranks 20 e 22 (backlog Q 2) | `r20`: relação entre frases; `r22`: ligação excedente com menção válida na cláusula [F] | **Refinada**: dois mecanismos distintos, um contratual e um de geração |
| Compatibilidade prompt–validador do A08 e normalização (backlog Q 3) | Vários períodos num trecho (3 itens); hífen U+2011 (2 itens); aninhamento do envelope (2 itens) [F] | **Confirmada**, com causas específicas |
| Segmentação limita as unidades do A08 (backlog Q 6) | Fronteiras internas são fins reais de frase em 9 de 10 [F] | **Não sustentada** como causa das rejeições do F; o achado Q de segmentação continua válido para outros documentos |
| Cobertura baixa nas saídas A06 aceitas (backlog Q 1): 6 vazias não justificadas e 1 parcial (rank 6) [J] | O F não avaliou essas 7 saídas, aceitas pelo validador [F] | **Preservada e separada**: é um problema de cobertura, com denominador próprio, e não se confunde com as 6 rejeições contratuais |
| Contexto Q dos documentos com A08 rejeitado | A06 de origem julgado `PARTIAL` ou `INADEQUATE` [J] nos 5 (ranks 6, 8, 11, 12 e 15), com 1 a 8 omissões | Os A08 desses documentos partem de extrações já pobres; o F não muda essa leitura |
| Falha operacional do rank 2 | Primeira observação aceita, `relevant` [F] | Fechada como observação diagnóstica |

## 10. Backlog Q+F por mecanismo de falha

As hipóteses atômicas da revisão Q (55) e do F4 (39) se sobrepõem e **não são
somadas**. A tabela as agrupa pelo mecanismo que as explica. Os itens indicam os
documentos e a natureza da evidência.

| Mecanismo | Evidência Q | Evidência F | Componente | Frente | Prioridade |
| --- | --- | --- | --- | --- | --- |
| M1 Abstenção excessiva no A06 | 6 vazios `UNJUSTIFIED_EMPTY` e 1 parcial [J]; 32 de 35 omissões potencialmente citáveis [F] | — (fora do escopo do F) | Prompt e modelo | A06 cobertura | 1 |
| M2 Título não usado como fonte | 5 omissões únicas só no título (errata Q) [F] | `r04`: 2 menções repetidas no texto e únicas no título [F] | Prompt | A06 cobertura | 1 |
| M3 Definições ausentes | Categorias incertas e `surveillance` [J] | Cláusula, sujeito e relação entre frases sem definição [F] | Contrato e prompt | A06 cobertura e contrato | 2 |
| M4 Rejeição tudo-ou-nada | Hipótese do backlog Q 2 | A06: 21/30 menções e 1/7 eventos válidos descartados; A08: 3/15 trechos [F] | Validador | A06 contrato; A08 validação | 2 |
| M5 Unicidade por campo de termos repetidos | Errata Q | `r04`, `r21`, `r23` [F] | Contrato e validador | A06 contrato | 2 |
| M6 Locais de ligação menção–evento | Ranks 20 e 22 (backlog Q 2) | 5 eventos com relação entre frases; 2 com ligação excedente quando havia menção local (`r04`, `r22`) [F] | Contrato e prompt | A06 contrato | 2 |
| M7 Unidade de trecho do A08 | Backlog Q 3 | 8 trechos de 2–3 frases em `r06`, `r08`, `r15` [F] | Prompt e validador | A08 | 1 |
| M8 Envelope JSON | — | Chaves duplicadas (`r10`); `context_references` aninhado (`r06`, `r08`) [F] | Prompt (especificação) | A06 e A08 | 1 |
| M9 Variante tipográfica nas citações | Normalização (backlog Q 3) | U+2011 em 4 citações de `r11`, `r12`, `r23` [F] | Prompt e política de validação | A08 e A06 | 2 |
| M10 Escopo antiparasitário e antifúngico | Ranks 1 e 7 [J] | — | Guia de relevância | A05 | 3 |
| M11 Segmentação | 4 documentos [F] | Não causou rejeição no F (9 de 10 fronteiras são fins de frase) [F] | Pré-processamento | — | 4 |
| M12 Léxico do C0 | Rank 8, 27 termos fora do léxico [F] | — | Baseline | — | 4 |

Prioridade 1 é o que explica mais rejeições ou vazios com mudança pequena e verificável
offline; 4 é o que não explica nenhuma falha observada no F.

## 11. Melhorias candidatas por frente (não implementadas)

**A06 — cobertura semântica [M]**

- Investigar a abstenção excessiva nas 6 saídas vazias (M1), começando pelas
  instruções restritivas do prompt.
- Explicitar no prompt que o `normalized_title` é fonte de evidência válida e
  preferível quando o termo se repete no texto (M2).
- Definir categorias e critérios de extração com exemplos positivos e negativos (M3).

**A06 — contrato e evidências [M]**

- Avaliar aceitação parcial com registro auditável de cada elemento rejeitado e do
  motivo (M4). Uma entidade estruturalmente válida não é aceita como cientificamente
  correta: a validação semântica continua necessária.
- Rever a unicidade (M5), por exemplo pela ocorrência indicada dentro da cláusula, sem
  perder a localização exata no texto.
- Distinguir relações locais de relações entre frases (M6). Se estas forem admitidas,
  exigir evidência literal das duas frases e marcar a relação como tal.
- Manter a rastreabilidade: toda evidência continua sendo um span exato do
  PreparedDocument.

**A08 — geração e validação [M]**

- Uma única regra de unidade de trecho, escrita igual no prompt e no validador (M7):
  uma frase por trecho, ou frases completas consecutivas.
- Corrigir a especificação do envelope JSON com exemplo completo do nível externo, sem
  reparo automático (M8).
- Avaliar uma política tipográfica restrita (M9), por exemplo só hífens, declarada e
  registrada na evidência, nunca correspondência aproximada.
- Preservar a fidelidade factual e o contexto: não encurtar frases para remover
  negação ou incerteza (regra S49 atual).

**Estratégia experimental.** Qualquer mudança vira uma condição nova e versionada; a
C1-v2 não muda. O E23 passa a ser conjunto de desenvolvimento, e a generalização exige
documentos independentes. As 12 respostas retidas servem como testes offline de
regressão.

## 12. Limitações

- A resposta original da C1-v2 não foi retida: "REPRODUZIDO" significa mesmo status e
  mesmo motivo, não mesma resposta.
- Há uma amostra por requisição: o F não estima taxas.
- "Individualmente válido" é estrutural; pertinência, categoria e correção científica
  das partes aproveitáveis não foram julgadas.
- As hipóteses são regras sobre a estrutura observada, revisadas manualmente nesta
  síntese; não são julgamentos.
- O F cobre só as 12 falhas. As saídas aceitas pelo validador, inclusive os vazios do
  A06, são tema da revisão Q.

## 13. Reprodução

A partir da raiz do repositório:

```bash
python scripts/s51_c1v2_offline_analysis.py f4 --corpus <E23> --corpus-sha256 67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89 --c1-batch <lote> --c1-ledger <ledger> --diagnostic-authorization <decisão F> --gcp-authorization <autorização GCP> --campaign <campanha F3> --q-root <diretório Q selado> --f4-output <diretório novo>
```

A saída canônica privada `data/s51-c1v2-f4-v2/` contém:

- `compiled.json` (`ade83b97…`);
- `items.csv` (`67f504ec…`);
- `backlog.csv` (`2ea46bc5…`);
- `f4-manifest.json`.

A execução não altera nenhuma entrada; os hashes de todas as entradas foram conferidos
antes e depois.
