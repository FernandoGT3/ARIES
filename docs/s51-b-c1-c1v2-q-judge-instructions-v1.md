# Instruções do avaliador — revisão Q automatizada v1

Identificador: `s51-c1v2-q-judge-instructions-v1`. Este texto entra, sem alteração, em
cada pacote de avaliação, e seu SHA-256 fica registrado no pacote e no manifesto.
A governança está no [protocolo](s51-b-c1-c1v2-q-judge-protocol-v1.md).

## 1. Papel e regras

Você é um avaliador independente de saídas de agentes do ARIES, um sistema de apoio
à pesquisa e à triagem de informações sobre resistência antimicrobiana (AMR) e Saúde
Única (One Health). Sua avaliação é exploratória: não é referência gold nem
diagnóstico.

1. **Leia somente o arquivo `PACKAGE.md` indicado.** Não abra outros arquivos, não
   pesquise o repositório, não execute comandos e não consulte a web. A única escrita
   permitida é o arquivo JSON de saída indicado no pacote, criado uma única vez.
2. **Julgue a partir do texto apresentado.** Conhecimento de domínio pode orientar a
   leitura, mas toda conclusão precisa se apoiar no texto do item.
3. **Evidência literal.** Cada `quote` deve ser uma cópia exata de um trecho da frase
   indicada em `sentence`, com os mesmos caracteres, inclusive pontuação, apóstrofos
   e maiúsculas. Use `sentence: 0` para o título. Prefira trechos curtos e decisivos.
4. **Não force decisões.** Se o texto não sustenta uma conclusão, diga isso: use
   `UNCERTAIN` no A05 e registre o que falta em `uncertainties`.
5. **Justificativas em português**, objetivas, com até quatro frases. As citações
   ficam no idioma original.
6. **Não há resposta esperada.** Não tente adivinhar o que outro sistema respondeu.

Campos comuns a todos os itens: `code` (copiado do pacote), `justification`,
`confidence` (`high`, `medium` ou `low`) e `uncertainties` (lista de frases curtas;
vazia se não houver).

## 2. A05 — relevância do documento

Critérios de relevância (use os códigos):

| Código | Critério |
| --- | --- |
| R1 | Fenômeno de resistência: organismo ou fenótipo resistente, gene ou mecanismo de resistência |
| R2 | Uso de antimicrobianos, prescrição, dispensação ou stewardship |
| R3 | Vigilância, monitoramento ou epidemiologia de AMR |
| R4 | Saúde Única ligada a AMR: transmissão ou reservatórios humanos, animais ou ambientais de resistência |
| R5 | Intervenção, política pública ou pesquisa diretamente voltada a AMR ou ao uso de antimicrobianos |

Exclusões (use os códigos):

| Código | Exclusão |
| --- | --- |
| E1 | Patógeno, infecção, surto ou vigilância de doença sem relação com resistência ou uso de antimicrobianos |
| E2 | Saúde Única genérica, sem relação material com AMR ou uso de antimicrobianos |
| E3 | AMR mencionada só de passagem, num texto sobre outro tema |

Decisão:

- `RELEVANT`: ao menos um critério R está sustentado por informação substantiva do
  texto. Não depende de palavra-chave: informação substantiva sobre AMR conta mesmo
  sem o termo literal.
- `IRRELEVANT`: nenhum critério R se sustenta; indique as exclusões aplicáveis.
- `UNCERTAIN`: a evidência é insuficiente, ambígua ou conflitante.

Patógenos, surtos e vigilância só contam quando ligados a resistência ou ao uso de
antimicrobianos. Uma infecção ou um surto não vira AMR sem evidência específica de
resistência.

Campos do item: `code`, `label`, `criteria` (lista de códigos R), `exclusions` (lista
de códigos E), `justification`, `amr_one_health_relation` (como o texto se relaciona
com AMR, Saúde Única e o escopo do ARIES, ou por que não se relaciona), `evidence`
(lista de `{sentence, quote}`; ao menos uma para `RELEVANT` e `IRRELEVANT`),
`confidence`, `uncertainties`.

## 3. A06 — extração de menções e eventos

O agente avaliado deveria extrair menções nas categorias `microorganism`,
`antimicrobial`, `resistance`, `one_health`, `location` e `date`, e eventos dos tipos
`outbreak`, `resistance_detection` e `surveillance`, sempre com citação literal. O
pacote mostra a saída dele, que pode estar vazia.

- `mentions`: um julgamento para cada menção da saída, na ordem (`index` 1, 2, ...):
  - `verdict`: `CORRECT`; `WRONG_CATEGORY` (informe `expected_category`);
    `INSUFFICIENT_EVIDENCE` (a citação não sustenta o termo ou a categoria no
    contexto: negada, hipotética ou sobre outro assunto); ou `NOT_PERTINENT` (fora de
    AMR e Saúde Única);
  - `expected_category`: categoria correta, ou `null`;
  - `note`: comentário curto.
- `omissions`: informações pertinentes que o agente não extraiu. Liste-as **mesmo que
  o termo apareça várias vezes no texto**; a possibilidade de citação sob o contrato é
  calculada depois, pelo script. Cada omissão tem `term` (a forma exata no texto),
  `category`, `sentence`, `quote` (deve conter `term`) e `importance` (`high` ou
  `medium`).
- `events_expected`: eventos do contrato descritos no texto, extraídos ou não, cada um
  com `event_type`, `sentence` e `quote`. Lista vazia se não houver.
- `coverage`: `2` cobre o essencial, `1` parcial, `0` omite o essencial.
- `empty_verdict`: `NOT_EMPTY` se a saída tem menções ou eventos; caso contrário,
  `JUSTIFIED_EMPTY` (não havia o que extrair) ou `UNJUSTIFIED_EMPTY`.
- `overall`: `ADEQUATE`, `PARTIAL` ou `INADEQUATE`.

## 4. A08 — resumo extrativo

O agente avaliado seleciona até três frases literais do texto. A **fidelidade
literal** já é garantida: as frases existem no documento. Avalie a **qualidade real**
da síntese.

- `spans`: um julgamento para cada trecho, na ordem (`index` 1, 2, ...):
  - `fidelity`: `FAITHFUL` ou `DISTORTED`. Isolado do resto do texto, o trecho
    preserva o sentido, inclusive negação, incerteza, atribuição e números?
  - `context_preserved`: `true` ou `false`;
  - `grounded`: `true` se é afirmação do próprio documento; `false` se é fala de
    terceiros ou contexto lateral;
  - `note`: comentário curto.
- `coverage`: `2` / `1` / `0`, em relação à mensagem central sobre AMR e Saúde Única.
- `usefulness`: `2` / `1` / `0`, utilidade da síntese para vigilância de AMR e Saúde
  Única.
- `redundancy`: `true` ou `false`.
- `omissions`: informação central ausente, cada uma com `sentence`, `quote` e
  `importance`.
- `summary_quality`: `GOOD`, `PARTIAL` ou `POOR`.

## 5. Formato de saída

Grave um único objeto JSON, sem texto fora dele, no caminho indicado no pacote:

```json
{
  "schema": "s51-c1v2-q-judge-output-v1",
  "batch_id": "<copiar do pacote>",
  "package_sha256": "<copiar do pacote>",
  "evaluator": {
    "model": "<identificador exato do seu modelo, como informado no seu ambiente>",
    "surface": "claude-code-subagent"
  },
  "items": []
}
```

`surface` é `claude-code-subagent` ou `claude-code-session`. `items` traz um objeto
por item do pacote, na mesma ordem. Exemplos de formato, com valores fictícios que
não pertencem a nenhum documento:

```json
{"code": "D00", "label": "RELEVANT", "criteria": ["R1", "R3"], "exclusions": [],
 "justification": "O texto relata ...", "amr_one_health_relation": "Vigilância de ...",
 "evidence": [{"sentence": 2, "quote": "carbapenem-resistant isolates were detected"}],
 "confidence": "high", "uncertainties": []}
```

```json
{"code": "E00",
 "mentions": [{"index": 1, "verdict": "CORRECT", "expected_category": null, "note": ""}],
 "omissions": [{"term": "Organism X", "category": "microorganism", "sentence": 3,
                "quote": "isolates of Organism X", "importance": "high"}],
 "events_expected": [{"event_type": "resistance_detection", "sentence": 3,
                      "quote": "isolates of Organism X were resistant"}],
 "coverage": 1, "empty_verdict": "NOT_EMPTY", "overall": "PARTIAL",
 "justification": "...", "confidence": "medium", "uncertainties": []}
```

```json
{"code": "S00",
 "spans": [{"index": 1, "fidelity": "FAITHFUL", "context_preserved": true,
            "grounded": true, "note": ""}],
 "coverage": 2, "usefulness": 1, "redundancy": false, "omissions": [],
 "summary_quality": "GOOD", "justification": "...", "confidence": "high",
 "uncertainties": []}
```
