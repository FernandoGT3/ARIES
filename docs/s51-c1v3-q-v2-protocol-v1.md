# S51-B C1-v3 — protocolo Q-v2 (E4) v1

Estado: `FROZEN / NOT_STARTED / EXPLORATORY_AUTOMATED_JUDGE`, congelado em 14/11/2026.
O SHA-256 deste arquivo e o das instruções ficam registrados fora deles: no
`AGENTS.md`, no `CHANGELOG.md` e nas constantes de `scripts/s51_c1v3_qv2.py`.
Identificador: `s51-c1v3-q-v2`. Instruções lidas pelo avaliador:
[instruções Q-v2](s51-c1v3-q-v2-instructions-v1.md).

Este documento operacionaliza a seção 9 do [pré-registro E1](s51-c1v3-preregistration-e1-v1.md#9-q-v2),
que está congelado. Não muda nada do que o E1 fixa:

- populações;
- estágios;
- conjuntos;
- categorias do contrato;
- regra de correspondência;
- vereditos;
- rubrica;
- critérios C1–C3;
- regra de seleção;
- falhas.

Em caso de divergência, vale o E1.

Reaproveita o mecanismo da [revisão Q automatizada v1](s51-b-c1-c1v2-q-judge-protocol-v1.md):

- pacotes neutros;
- contexto novo;
- validação literal;
- selo antes da revelação.

O protocolo e as instruções Q v1, seus julgamentos e o selo `e20eda28…` ficam intactos.

## 1. Objetivo e limites

O Q-v2 é a referência automatizada da C1-v3 para:

- inventariar a informação central de AMR/Saúde Única dos 13 documentos de P13
  **antes** de qualquer saída da C1-v3 (estágio A);
- julgar às cegas os elementos aceitos de todas as condições (estágio B1);
- parear menções a itens do inventário quando a correspondência exata não basta
  (estágio B2).

Limites:

- É referência **exploratória**, nunca gold.
- Não se calculam P/R/F1. Concordância com o avaliador não é acurácia.
- O avaliador é o próprio Claude Code, em sessões novas e independentes. Não há API,
  SDK nem cliente próprio.
- Os julgamentos não alteram resultados selados nem entram nos denominadores
  operacionais.

## 2. Ordem e selos

| Etapa | Entrada | Selo | Pré-condição |
| --- | --- | --- | --- |
| Congelamento | Este arquivo e as instruções, commitados e sem alterações locais | SHA-256 de ambos no manifesto de cada estágio | Autorização própria |
| Estágio A | Só os 13 documentos de P13 | `A/seal.json` e `A/inventory.json` | Antes da fase A06 da P·r1; recusado se a decisão A06 já tiver item reivindicado |
| B1-r1 | Elementos A06 aceitos (C0 em P10, C1-v2, variantes P·r1) e resumos A08 aceitos (C1-v2, P·r1, A08-iso) | `B1/seal.json` | Estágio A selado; P·r1 e A08-iso encerradas |
| B2 | Candidatos não exatos, derivados após o selo B1 | `B2/seal.json` | B1 selado |
| Revelação | Selos A, B1 e B2, mais os resultados por reabertura canônica | `reveal/` de escrita única | Todos os selos válidos |
| B1-r2 | Só a configuração congelada da r2 | Selo próprio, em diretório próprio | r2 encerrada |

Nenhum estágio vê o resultado de outro estágio antes do seu selo. O estágio A vê só o
documento.

## 3. Menção, afirmação e polaridade

Este é o critério comum a A e B1, detalhado nas instruções, seção 2.

- **Menção:** é a presença literal de uma entidade. Uma menção literal e corretamente
  categorizada é `CORRETA` mesmo numa frase negativa ou hipotética. A qualificação vai
  em `note`.
- **Evento ou relação:** respeita estritamente a polaridade, o contexto e a certeza do
  texto. Detecção sobre uma frase que a nega, ou com `negation`/`uncertainty`
  incompatível com a frase, é `SEM_FUNDAMENTO`.
- **Hipóteses e negações:** nunca são tratadas como fatos confirmados. Não há
  categoria nova; as qualificações vão em `note` e `uncertainties`.

## 4. Estágio A — inventário

**Unidade:** um documento.

**Lotes:** os 13 documentos em 3 lotes de até 5, equilibrados (5, 4 e 4), como na
revisão Q v1.

**Códigos:** `A01`–`A13`, em ordem pseudoaleatória fixa (SHA-256 do protocolo, do
estágio e do candidato), sem relação com o rank.

**Pacote:**

- título como frase 0 e texto em frases numeradas (`numbered_text` da revisão Q v1),
  com os trechos fora de frase visíveis como `[—]`;
- sem rank, identificador, fonte, nem saída de C0, C1-v2 ou C1-v3.

**Saída:** esquema na seção 3 das instruções.

- Cada forma de superfície literal distinta é registrada **uma vez por conceito**. As
  repetições são identificadas pelo script.
- Informações negativas relevantes e hipóteses relatadas entram com seus
  qualificadores na citação, sem virar fato confirmado.

**Identificadores estáveis:** depois do selo, o script atribui `I-rNN-kk` (item) e
`U-rNN-kk` (unidade essencial) pelo mapeamento privado código → rank do manifesto. O
avaliador nunca vê o rank.

**Derivação após o selo** (determinística, `inventory.json`; reaberta e recalculada a
cada uso):

- todas as ocorrências de cada forma, nos dois campos, inclusive sobrepostas, como no
  localizador exato;
- **citável**: ao menos uma ocorrência única no seu campo;
- **I_c**: itens `CENTRAL`;
- **C\***: I_c com categoria do contrato e citáveis;
- **I_nr**: I_c − C\*, com o motivo `CATEGORIA_FORA_DO_CONTRATO` ou
  `SEM_OCORRENCIA_UNICA`;
- **unidade essencial**: posição absoluta da citação no seu campo.

## 5. Estágio B1 — veredito por elemento

**Unidade A06:** um documento, com a união deduplicada dos elementos A06 aceitos
(`ACCEPTED` ou `PARTIAL`) de todas as condições:

- C0 em P10;
- C1-v2;
- as saídas das variantes P, P+V2, P+V1 e P+V1+V2 da P·r1.

Os elementos aparecem sem rótulo de origem e em ordem pseudoaleatória fixa. O pacote
não mostra quantas condições propuseram cada elemento.

**Identidade** (a do E1, inalterada):

- menção: (campo, início, fim, categoria);
- evento: (campo, início, fim, tipo, identidades ligadas).

**Qualificadores do evento:** `negation` e `uncertainty` não entram na identidade.
Cada evento leva suas **representações**, isto é, as combinações de qualificadores
propostas pelas condições, e o pacote as mostra ao avaliador.

**Colisão:** dois eventos com a mesma identidade do E1 e qualificadores diferentes são
uma colisão. Representações diferentes de negação ou certeza são incompatíveis.

- Não são fundidas em silêncio, e o mesmo veredito nunca é atribuído automaticamente
  às duas.
- O manifesto B1 registra a colisão (código, lote, elemento, identidade e
  representações, com as condições).
- O pacote a mostra como `COLISÃO de representações`.
- O selo B1 é recusado (`QV2_EVENT_IDENTITY_COLLISION`): `blocked.json` registra as
  colisões e pede uma decisão humana específica.
- A revelação também recusa um B1 com colisão.

**Lotes A06:** até 5 documentos por lote. Um documento sem nenhum elemento aceito em
nenhuma condição não vai para julgamento e continua nas classes do E1.

**Vereditos:** seção 4 das instruções. Um evento só é `SUSTENTADO` se o seu
significado, com os qualificadores mostrados, for compatível com a polaridade e a
certeza da evidência.

**Unidade A08:** um resumo aceito por item, deduplicado pelos spans dos trechos (um
resumo idêntico em várias condições é julgado uma vez). Lotes de até 5.

- **Rubrica 0–2 por dimensão:** `fidelity_qualifiers`, `coverage` (cobertura
  semântica), `clarity`, `concision` e `triage_usefulness`. Não se somam.
- **Afirmações não sustentadas:** cada uma cita literalmente o resumo.

## 6. Estágio B2 — pareamento semântico

**Candidatos** (E1): menções `CORRETA` em B1 que sobrepõem uma ocorrência expandida de
um item da mesma categoria, no mesmo campo, e que **não** são par exato.

**Par exato:** o span é idêntico a uma ocorrência, e a menção é candidata a um só item.
O par exato é determinístico e não vai a B2.

**Pacote:**

- a menção (texto, categoria, frase);
- os candidatos com rótulos neutros `C1`, `C2`, …, mostrando conceito, categoria e
  formas.

Os identificadores `I-rNN-kk` ficam no manifesto. Não há rótulo de condição. Lotes de
até 5.

**Resposta:** um rótulo listado ou `NENHUM`. Uma menção cobre no máximo um item. Sem
confirmação, não cobre nada. O registro guarda (item, menção, base `EXATO` ou
`CONFIRMADO_B2`).

## 7. Cálculos da revelação

Determinísticos, sem julgamento novo:

- **Por documento e condição:**
  - I_rec: itens de C\* cobertos por menções `CORRETA` pareadas;
  - cobertura contratual |I_rec|/|C\*|, que vale 0 nas classes `FALHA_OPERACIONAL` e
    `REJEITADA`;
  - cobertura semântica exploratória |I_rec|/|I_c|, sempre ao lado de |I_c|, |C\*|,
    |I_rec| e |I_nr|;
  - classe A06 (as 8 do E1);
  - contagem de vereditos de menções e de eventos.
- **A08:**
  - **cobertura literal das evidências**: quantas unidades essenciais têm a citação
    contida num trecho do resumo. É a medida determinística do E1. Não é cobertura
    semântica nem qualidade da síntese, que ficam na rubrica do B1;
  - resumo utilizável: aceito, `fidelity_qualifiers` 2, nenhuma afirmação não
    sustentada e `triage_usefulness` ≥ 1.
- **Critérios e seleção (E1, seções 11 e 12), por variante, contra a C1-v2 no mesmo
  Q-v2:**
  - C1, com tolerâncias ⌊0,10·n⌋ e ⌊0,20·n⌋, `SEM_FUNDAMENTO` = 0 inclusive em eventos,
    e a regra por documento;
  - C2, documentos informativos maior que a C1-v2;
  - C3, zero afirmação não sustentada, resumos utilizáveis ≥ C1-v2 e nenhuma piora
    pareada no A08-iso;
  - gates H0, pelos invariantes da E3 sobre as respostas retidas;
  - elegibilidade (pares bloqueados ou fora do orçamento);
  - ordem P → P+V2 → P+V1 → P+V1+V2.
- **Variante não avaliável:** uma variante com algum elemento ou resumo sem julgamento
  é **não avaliável** e inelegível; nunca é aprovada por omissão.

Toda proporção é relatada com k/n.

## 8. Isolamento, tentativas, bloqueio e selo

**Isolamento** (igual à revisão Q v1, seção 5):

- **Sessão:** contexto novo do Claude Code por lote, nunca `fork`, aberto na pasta do
  lote, em diretório privado fora do repositório.
- **Conteúdo do pacote:** o pacote, o `LAUNCH.txt` (e `LAUNCH-r2.txt`) e só o caminho
  de saída. O `manifest.json` fica fora da pasta do lote.
- **Avaliador:** um lote por contexto. O avaliador grava só a saída e registra
  `evaluator.model` e `evaluator.surface`.

**Colisões de identidade de evento:** bloqueiam o B1 antes do selo (seção 5).

**Tentativas:** no máximo duas por lote, cada uma num contexto novo:

- vale a primeira válida;
- um lote com a primeira inválida e sem a segunda está **pendente**;
- **duas inválidas bloqueiam o estágio**:
  - `blocked.json` é gravado uma vez, com os arquivos, hashes e motivos de cada
    tentativa;
  - as respostas são preservadas;
  - o selo é recusado (`QV2_STAGE_BLOCKED`);
  - nada é corrigido à mão;
  - resultado parcial não é aceito como estágio selado.

Um estágio bloqueado só avança com decisão humana registrada (por exemplo, uma nova
versão do protocolo). Os critérios que dependem dele ficam não avaliáveis.

**Selo:**

- só com todos os lotes válidos;
- gravado uma única vez, com o hash do manifesto, a tentativa válida de cada lote e o
  hash de **todos** os arquivos de saída, inclusive as tentativas inválidas.

**Depois do selo:**

- qualquer edição, acréscimo ou remoção de saída é recusada
  (`QV2_SEALED_JUDGMENTS_CHANGED`);
- qualquer pacote alterado é recusado (`QV2_PACKAGE_CHANGED`);
- um inventário que não confira com a rederivação é recusado
  (`QV2_INVENTORY_CHANGED`).

**Proveniência no manifesto de cada estágio:**

- os hashes do protocolo e das instruções;
- o hash do E1;
- o hash do E23;
- a vinculação do lote C1-v2;
- a assinatura C1-v3;
- o hash do script de análise;
- o mapeamento privado código → candidato e rank.

## 9. Comandos

O motor fica em `scripts/s51_c1v3_qv2.py`, com funções puras e testáveis. Os
subcomandos de `scripts/s51_c1v3_analysis.py` (ADR-052) são só a interface. Todos são
somente leitura sobre os artefatos selados e escrevem uma única vez no diretório
privado indicado por `--root`.

**Reprodução da E3:** a E3 continua reproduzível no commit `b5ade8c`, cujo script
(`3c91f114…`) está registrado no manifesto da E3. A evolução do script não altera essa
proveniência, e um teste confere o hash naquele commit.

| Comando | Faz | Recusa |
| --- | --- | --- |
| `qv2-a-prepare` | Reabre E23, C1-v2 e C0; confirma P13; gera os lotes, os pacotes, os `LAUNCH` e o manifesto | Protocolo ou instruções sem commit, alterados ou com hash diferente do informado; diretório existente; decisão A06 com item reivindicado |
| `qv2-a-check` | Estado de cada lote (`VALID`, `PENDING`, `BLOCKED`) e os erros, sem escrever | — |
| `qv2-a-seal` | Sela e deriva `inventory.json` | Lote pendente ou bloqueado; selo existente |
| `qv2-b1-prepare` | Monta as condições (C0, C1-v2 e, com `--a06/--a08/--iso-decision`, as variantes P·r1 e o A08-iso a partir dos registries); deduplica e embaralha; gera os lotes A06 e A08 | Estágio A não selado ou alterado |
| `qv2-b1-check`, `qv2-b1-seal` | Como no estágio A; o check lista as colisões de identidade de evento | Colisão de identidade de evento (`QV2_EVENT_IDENTITY_COLLISION`) |
| `qv2-b2-prepare` | Deriva os candidatos não exatos e gera os lotes (pode haver zero) | B1 não selado; inventário alterado |
| `qv2-b2-check`, `qv2-b2-seal` | Como acima | — |
| `qv2-reveal` | Calcula a seção 7 e grava `reveal/compiled.json`, `items.csv` e o manifesto | Selo ausente ou alterado; revelação existente |

## 10. Volume previsto

Conforme o E1, seção 18:

| Estágio | Lotes |
| --- | --- |
| A | 3 |
| B1-r1 | 3 A06 + até 12 A08 |
| B2 | até 3 |
| r2 | 3 + 3 + até 3 |

Teto de cerca de 31 lotes, cada um numa sessão nova.

## 11. Limites

- O avaliador é da mesma família de modelos usada no desenvolvimento e não é
  independente como um revisor humano.
- A saída não é determinística.
- O isolamento é por instrução e conteúdo neutro, não técnico.
- O inventário é de um único avaliador; os itens `CENTRAL` refletem o julgamento dele.
- Lotes de até 5 podem induzir comparação entre documentos.
- O E23 é conjunto de desenvolvimento; nada se generaliza.
- O inventário não mede omissões de conceitos que o próprio avaliador não perceber.

## 12. Congelamento e execução

1. Congelamento: commit deste arquivo e das instruções. Os SHA-256 ficam registrados
   fora deles e nas constantes do motor. `qv2-*-prepare` exige que
   `--protocol-sha256` e `--instructions-sha256` coincidam com essas constantes e com
   os bytes commitados.
2. Autorização do estágio A (E1, seção 18, item 3).
3. `qv2-a-prepare` → sessões novas, uma por lote, com o `LAUNCH.txt` → `qv2-a-check`
   → `qv2-a-seal`, antes de qualquer claim da fase A06.
4. B1, B2 e revelação, cada um após a P·r1 e o A08-iso e com autorização própria.
5. Qualquer mudança de significado depois do congelamento exige uma v2 destes
   documentos.
