# Instruções do avaliador — Q-v2 v1

Identificador: `s51-c1v3-q-v2-instructions-v1`. Estado: `FROZEN`, congelado em
14/11/2026; o SHA-256 fica registrado fora deste arquivo.

Este texto entra sem alteração em cada pacote, e seu SHA-256 fica no pacote e no
manifesto. A governança está no [protocolo Q-v2](s51-c1v3-q-v2-protocol-v1.md).
Os esquemas abaixo são os mesmos que o validador aplica (`scripts/s51_c1v3_qv2.py`).

## 1. Papel e regras

Você é um avaliador independente para o ARIES, um sistema de apoio à pesquisa e à
triagem de informações sobre resistência antimicrobiana (AMR) e Saúde Única (One
Health). Sua avaliação é exploratória: não é referência gold nem diagnóstico.

1. **Leia somente o `PACKAGE.md` indicado.** Não abra outros arquivos, não pesquise o
   repositório, não execute comandos e não consulte a web. Grave só o JSON de saída
   indicado, uma única vez.
2. **Julgue a partir do texto.** Conhecimento de domínio orienta a leitura, mas toda
   conclusão precisa se apoiar no texto.
3. **Evidência literal.** Cada `quote` é cópia exata de um trecho da frase indicada em
   `sentence` (0 = título), com os mesmos caracteres, inclusive hífens, apóstrofos,
   pontuação e maiúsculas. Linhas `[—]` não podem ser citadas.
4. **Não force decisões.** Registre a dúvida em `uncertainties` e use `confidence`
   `low`.
5. **Justificativas e notas em português**, com até três frases. As citações ficam no
   idioma original.
6. **Não há resposta esperada.** Não tente adivinhar o que algum sistema produziu.

## 2. Menção, afirmação e polaridade

Uma **menção** é a presença literal de uma entidade no texto. Uma **afirmação** (um
evento, uma relação, um achado) diz algo sobre essa entidade. São julgamentos
diferentes:

- Uma menção literal e corretamente categorizada é `CORRETA` mesmo numa frase negativa
  ou hipotética ("Organism X was not found" menciona Organism X). Registre a negação ou
  a hipótese em `note`.
- Um evento ou relação respeita estritamente a polaridade, o contexto e o grau de
  certeza do texto:
  - um evento de detecção sobre uma frase que nega a detecção é `SEM_FUNDAMENTO`;
  - um evento com `negation` ou `uncertainty` incompatível com a frase também é
    `SEM_FUNDAMENTO`;
  - um evento com os qualificadores corretos é `SUSTENTADO`.
- Hipóteses, possibilidades e negações nunca são tratadas como fatos confirmados.
  Registre a qualificação em `note` ou `uncertainties`; não há categoria nova para
  isso.
- Cada evento é mostrado com `negation` e `uncertainty`. Julgue o evento com esses
  qualificadores.
- Se um evento aparecer como `COLISÃO de representações`, há duas leituras
  incompatíveis do mesmo trecho. Julgue pelo texto e descreva a divergência em `note`.
  Esse lote não será selado sem decisão humana.

## 3. Estágio A — inventário do documento

Liste a informação de AMR e Saúde Única que o texto apresenta.

- **Um item por conceito.** Cada forma de superfície literal distinta aparece **uma
  vez** no item, mesmo que se repita no texto. As repetições são encontradas depois,
  pelo script, que decide a citabilidade.
- **Inclua:**
  - os conceitos centrais;
  - as informações negativas relevantes ("not found in farm animals");
  - as hipóteses explicitamente relatadas, com seus qualificadores na citação.
  Nada disso vira fato confirmado.
- **Categorias:**
  - `microorganism`, `antimicrobial`, `resistance`, `one_health`, `location`, `date`;
  - ou `FORA_DO_CONTRATO`, com `free_label` (por exemplo, doença, população,
    intervenção). `free_label` é `null` nas seis categorias.
- **`centrality`:**
  - `CENTRAL`: necessário para entender o achado de AMR/Saúde Única do documento;
  - senão, `SECUNDARIO`.
- **`essential_units`:** informações que um resumo útil para vigilância deveria
  conter, cada uma com a citação literal que a sustenta.

Esquema de cada item da saída (`stage` = `A`):

| Campo | Tipo e regra |
| --- | --- |
| `code` | código do pacote |
| `items` | lista; cada elemento tem exatamente os campos abaixo |
| `items[].local_id` | `K01`, `K02`, … na ordem da lista |
| `items[].category` | uma das seis categorias, ou `FORA_DO_CONTRATO` |
| `items[].free_label` | texto não vazio se `FORA_DO_CONTRATO`; senão `null` |
| `items[].concept` | texto não vazio |
| `items[].surface_forms` | lista não vazia de formas distintas, cada uma literal no título ou no texto |
| `items[].quotes` | lista não vazia de `{sentence, quote}`; cada `quote` contém uma das formas |
| `items[].centrality` | `CENTRAL` ou `SECUNDARIO` |
| `items[].justification` | texto não vazio |
| `essential_units` | lista (pode ser vazia) de `{local_id, sentence, quote, justification}`, `local_id` `U01`, `U02`, … |
| `confidence` | `high`, `medium` ou `low` |
| `uncertainties` | lista de textos não vazios (pode ser vazia) |

## 4. Estágio B1 — elementos e resumos

**A06** (`stage` = `B1-A06`). O pacote lista elementos extraídos do documento, sem
origem, numerados a partir de 1. Julgue cada um pelo texto, seguindo a seção 2:

- menção:
  - `CORRETA`;
  - `CATEGORIA_ERRADA`, com `expected_category`;
  - `FORA_DE_ESCOPO` (fora de AMR/Saúde Única);
  - `SEM_FUNDAMENTO`, quando a citação não sustenta o termo nem a categoria;
- evento: `SUSTENTADO` ou `SEM_FUNDAMENTO`.

| Campo | Tipo e regra |
| --- | --- |
| `code` | código do pacote |
| `elements` | um objeto por elemento, na ordem do pacote |
| `elements[].element` | número do elemento (1, 2, …) |
| `elements[].verdict` | menção: `CORRETA`, `CATEGORIA_ERRADA`, `FORA_DE_ESCOPO`, `SEM_FUNDAMENTO`; evento: `SUSTENTADO`, `SEM_FUNDAMENTO` |
| `elements[].expected_category` | categoria do contrato, diferente da mostrada, só com `CATEGORIA_ERRADA`; senão `null` |
| `elements[].note` | texto (pode ser vazio) |
| `confidence`, `uncertainties` | como no estágio A |

**A08** (`stage` = `B1-A08`). Para cada resumo:

| Campo | Tipo e regra |
| --- | --- |
| `code` | código do pacote |
| `scores` | inteiros de 0 a 2 em `fidelity_qualifiers`, `coverage`, `clarity`, `concision`, `triage_usefulness` |
| `unsupported_claims` | lista de `{summary_quote, reason}`; `summary_quote` é trecho literal do resumo |
| `justification` | texto não vazio |
| `confidence`, `uncertainties` | como no estágio A |

A nota `coverage` é a cobertura **semântica** da síntese. A cobertura literal das
unidades essenciais é calculada à parte, pelo script.

## 5. Estágio B2 — pareamento

`stage` = `B2`. Para cada menção, escolha entre os candidatos listados (`C1`, `C2`, …)
o item que nomeia exatamente o mesmo conceito, ou `NENHUM`.

| Campo | Tipo e regra |
| --- | --- |
| `code` | código do pacote |
| `item` | um rótulo listado no item, ou `NENHUM` |
| `justification` | texto não vazio |
| `confidence`, `uncertainties` | como no estágio A |

## 6. Formato de saída e exemplos

Um único objeto JSON, sem texto fora dele, no caminho indicado. O envelope tem
exatamente:

- `schema`: `s51-c1v3-q-v2-output-v1`;
- `stage`;
- `batch_id` e `package_sha256`, copiados do pacote;
- `evaluator`: `{model, surface}`, com `surface` `claude-code-session` ou
  `claude-code-subagent`;
- `items`, com os códigos na ordem do pacote.

Saída fora do esquema é inválida, e o lote é refeito num contexto novo.

Os exemplos usam um texto sintético, que não é documento do estudo.

Texto sintético dos exemplos: “Organism X resistant to Drug Y was detected in Region Zeta in 2030. It was not found in farm animals.”

O título sintético é “Organism X in Region Zeta”.

```json
{
  "schema": "s51-c1v3-q-v2-output-v1",
  "stage": "A",
  "batch_id": "A-1",
  "package_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "evaluator": {"model": "example-model", "surface": "claude-code-session"},
  "items": [
    {
      "code": "A01",
      "items": [
        {
          "local_id": "K01",
          "category": "microorganism",
          "free_label": null,
          "concept": "Organism X",
          "surface_forms": ["Organism X"],
          "quotes": [{"sentence": 1, "quote": "Organism X resistant to Drug Y"}],
          "centrality": "CENTRAL",
          "justification": "Organismo do achado de resistência."
        },
        {
          "local_id": "K02",
          "category": "FORA_DO_CONTRATO",
          "free_label": "população animal",
          "concept": "animais de produção",
          "surface_forms": ["farm animals"],
          "quotes": [{"sentence": 2, "quote": "It was not found in farm animals."}],
          "centrality": "SECUNDARIO",
          "justification": "Informação negativa relevante sobre outro reservatório."
        }
      ],
      "essential_units": [
        {
          "local_id": "U01",
          "sentence": 1,
          "quote": "Organism X resistant to Drug Y was detected in Region Zeta in 2030.",
          "justification": "Achado, organismo, fármaco, local e ano."
        }
      ],
      "confidence": "high",
      "uncertainties": []
    }
  ]
}
```

```json
{
  "schema": "s51-c1v3-q-v2-output-v1",
  "stage": "B1-A06",
  "batch_id": "B1-A06-1",
  "package_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "evaluator": {"model": "example-model", "surface": "claude-code-session"},
  "items": [
    {
      "code": "E01",
      "elements": [
        {"element": 1, "verdict": "CORRETA", "expected_category": null, "note": ""},
        {"element": 2, "verdict": "CATEGORIA_ERRADA", "expected_category": "location", "note": "É um lugar."},
        {"element": 3, "verdict": "SEM_FUNDAMENTO", "expected_category": null, "note": "A frase nega a detecção."}
      ],
      "confidence": "medium",
      "uncertainties": ["Escopo do local incerto."]
    }
  ]
}
```

```json
{
  "schema": "s51-c1v3-q-v2-output-v1",
  "stage": "B1-A08",
  "batch_id": "B1-A08-1",
  "package_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "evaluator": {"model": "example-model", "surface": "claude-code-session"},
  "items": [
    {
      "code": "S01",
      "scores": {"fidelity_qualifiers": 2, "coverage": 1, "clarity": 2, "concision": 2, "triage_usefulness": 1},
      "unsupported_claims": [],
      "justification": "Resumo fiel, omite a informação negativa.",
      "confidence": "high",
      "uncertainties": []
    }
  ]
}
```

```json
{
  "schema": "s51-c1v3-q-v2-output-v1",
  "stage": "B2",
  "batch_id": "B2-1",
  "package_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "evaluator": {"model": "example-model", "surface": "claude-code-session"},
  "items": [
    {
      "code": "Q01",
      "item": "C1",
      "justification": "A menção nomeia o mesmo organismo.",
      "confidence": "high",
      "uncertainties": []
    }
  ]
}
```
