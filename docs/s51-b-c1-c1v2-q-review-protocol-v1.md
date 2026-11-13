# S51-B C1-v2 — protocolo da revisão Q v1

Estado: `PROTOCOL_PREPARED / NOT_FROZEN / NOT_STARTED / NO_INFERENCE`.
Protocolo da revisão Q prevista na [decisão R2](s51-b-c1-c1v2-r2-review-v1.md#decisão)
e na [revisão de qualidade do A06](s51-b-c1-c1v2-extraction-quality-review-v1.md#3-campanha-diagnóstica-após-o-rank-23).
Avalia a qualidade semântica das saídas da C1-v2 que passaram no validador. É
exploratória, sem inferência, e não produz gold nem métrica supervisionada.

## 1. Objetivo e distinção central

O validador garante **validade estrutural**: JSON correto, citação literal, unidade
de frase completa. Ele não diz se a extração está certa, completa ou pertinente. A
revisão Q mede essa **qualidade semântica** nas 9 saídas válidas da C1-v2 e ajuda a
decidir se uma condição aprimorada para A06/A08 se justifica.

## 2. Itens

| Agente | Ranks | Saída selada |
| --- | --- | --- |
| A06 | 1, 3, 8, 11, 12, 15 | 0 menções e 0 eventos (vazio) |
| A06 | 6 | 1 menção (`antimicrobial: fluoroquinolones`), 0 eventos |
| A08 | 1, 3 | 3 frases literais cada |

São 7 extrações e 2 resumos. Nas 6 extrações vazias, o que se avalia é se o vazio
se justifica, isto é, se havia algo pertinente e citável a extrair.

## 3. Critérios

Escalas curtas, com âncoras fixas. "Essencial" significa, quando explícitos no
texto: o fenômeno de resistência, os microrganismos e antimicrobianos centrais, o
local principal e a dimensão One Health (humana, animal, ambiental).

### A06: extração

| Critério | Nível | Escala |
| --- | --- | --- |
| C1. Correção factual | Por menção | `correta` / `parcial` / `incorreta`; N/A se vazio |
| C2. Fundamentação na evidência | Por menção | `sustenta` / `não sustenta`: a citação, no contexto, apoia o termo e a categoria (não está negada, hipotética nem atribuída a outro assunto) |
| C3. Categoria e escopo ARIES | Por menção | `adequada` / `duvidosa` / `inadequada`: categoria certa entre `microorganism`, `antimicrobial`, `resistance`, `one_health`, `location`, `date`, e pertinente a AMR/One Health |
| C4. Cobertura | Documento | `2` cobre o essencial / `1` parcial / `0` omite o essencial |
| C5. Omissões potencialmente importantes | Lista | Para cada omissão: termo, categoria, trecho, importância (`alta`/`média`) e se era **citável sob o contrato** (`sim`, ocorrência única; `não`, repetido no campo; `não`, sem forma literal) |
| C6. Evento do contrato | Documento | Existe surto, detecção de resistência ou vigilância descrito no texto? `sim` (com trecho) / `não` / `duvidoso` |
| C7. Juízo global | Documento | `adequada` / `parcialmente adequada` / `inadequada`; para vazio: `vazio justificado` / `vazio não justificado` |

O C5 separa dois fenômenos: o modelo deixou de extrair algo citável (comportamento
do modelo) ou a única forma possível era um termo repetido, que o contrato proíbe
(restrição do contrato).

### A08: resumo

| Critério | Nível | Escala |
| --- | --- | --- |
| S1. Correção factual | Por trecho | Fora do contexto, o trecho preserva o sentido (negação, hipótese, atribuição, números)? `sim` / `não` |
| S2. Fundamentação | Por trecho | O trecho é afirmação do próprio documento, e não fala de terceiros ou contexto lateral? `sim` / `não` |
| S3. Cobertura | Documento | `2` / `1` / `0`, em relação à mensagem central sobre AMR/One Health |
| S4. Omissões potencialmente importantes | Lista | Informação central ausente, com a frase que a conteria |
| S5. Adequação ao escopo ARIES | Documento | `2` focado em AMR/One Health / `1` misto / `0` lateral |
| S6. Redundância | Documento | `sim` / `não` |
| S7. Juízo global | Documento | `adequado` / `parcialmente adequado` / `inadequado` |

Para todos os itens: confiança do revisor (`alta`/`média`/`baixa`) e notas livres
curtas.

## 4. Procedimento

1. **Congelamento.** Este protocolo é congelado (versão e hash registrados) antes da
   primeira ficha. Como na regra do P4-01B, o primeiro uso o torna imutável;
   mudanças geram v2.
2. **Materiais por documento**, gerados por script só de leitura a partir dos
   artefatos selados:
   - o `prepared_text` congelado, com frases numeradas pelo `sentences()`;
   - a saída selada da C1-v2 (e, para o A08, a extração usada como entrada);
   - a ficha vazia.
3. **Etapa 1, sem contraste.** O revisor lê o texto e a saída e preenche a ficha.
4. **Etapa 2, com contraste.** Só depois o revisor vê o material auxiliar: o
   inventário de termos do vocabulário S32 com o número de ocorrências e a
   citabilidade sob o contrato, e as saídas do C0. Pode **acrescentar** omissões ao
   C5/S4, marcadas `após contraste`, sem editar as respostas da etapa 1.
5. **Ordem:** por rank. Com 9 itens e um único revisor, a aleatorização não muda o
   essencial.
6. **Registro:** fichas privadas e append-only, fora do Git. Os resultados agregados
   vão para um documento próprio.

**O contraste S32 não é referência gold.** É um léxico fechado: não reconhece
termos fora do vocabulário (como `fluoroquinolones`) e conta formas genéricas e
repetidas. Serve só para lembrar o revisor de candidatos e mostrar a citabilidade.

## 5. Direitos e privacidade

Os 23 documentos do E23 têm `may_display_internal = true` e
`may_redistribute = false`. As fichas com texto podem ser exibidas ao revisor
localmente, mas não podem ser publicadas nem commitadas. Só os agregados, sem
reproduzir o texto, entram no repositório.

## 6. Produto

- Por critério, contagens e listas (por exemplo, vazios justificados em 6, omissões
  citáveis e não citáveis).
- Nenhuma precisão, revocação ou F1: não há referência anotada.
- Rótulo do resultado: `EXPLORATORY_SINGLE_REVIEWER`.

## 7. Limites

- **Revisor único**, o responsável, sem segundo revisor nem medida de concordância.
- **Amostra pequena:** 9 itens, todos de documentos que o A05 da C1-v2 classificou
  como relevantes.
- **Viés de seleção:** só as saídas que passaram no validador. As 11 rejeitadas não
  têm resposta preservada; o diagnóstico F as trata.
- **Sem cegamento:** o revisor sabe que avalia a C1-v2.

## 8. Extensões opcionais, de baixo custo

Não fazem parte do escopo mínimo e dependem de decisão:

- **Q-C0:** aplicar a mesma ficha às saídas do C0 nos mesmos documentos (A06 nos
  ranks 3, 6, 11, 12 e 15; A08 no rank 3). Daria uma comparação de qualidade, e não
  só estrutural, entre as condições.
- **Q-A05:** julgar a relevância nos 6 documentos em que C0 e C1-v2 não coincidem
  (ranks 1, 7, 8, 13, 16 e 22; ver a [comparação](s51-b-c0-c1v2-comparison-v1.md#2-a05-classificação-de-relevância)).
  Seria a forma mais barata de olhar as discordâncias, sem virar gold.
