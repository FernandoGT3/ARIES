# S51-B C1-v2 — protocolo da revisão Q v1

Estado: `PROTOCOL_READY_TO_FREEZE / NOT_STARTED / NO_INFERENCE`.
Nota de 13/11/2026: preservado como protocolo da revisão humana. A avaliação
automatizada pelo Claude Code segue protocolo próprio,
[`s51-c1v2-q-judge-v1`](s51-b-c1-c1v2-q-judge-protocol-v1.md), sem alterar este.
Protocolo da revisão Q prevista na [decisão R2](s51-b-c1-c1v2-r2-review-v1.md#decisão)
e na [revisão de qualidade do A06](s51-b-c1-c1v2-extraction-quality-review-v1.md#3-campanha-diagnóstica-após-o-rank-23).
Avalia a qualidade semântica das saídas da C1-v2 que passaram no validador, com uma
extensão opcional para a relevância (A05). É exploratória, sem inferência, e não
produz gold nem métrica supervisionada. O congelamento ocorre na geração das fichas
([seção 5](#5-congelamento-e-geração-das-fichas)).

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
| A05 (extensão opcional) | 1–23 | rótulos de C0 e C1-v2 ocultos na etapa 1 |

São 7 extrações e 2 resumos no escopo mínimo. Nas 6 extrações vazias, o que se
avalia é se o vazio se justifica, isto é, se havia algo pertinente e citável a
extrair.

## 3. Critérios

Escalas curtas, com âncoras fixas. "Essencial" significa, quando explícitos no
texto: o fenômeno de resistência, os microrganismos e antimicrobianos centrais, o
local principal e a dimensão One Health (humana, animal, ambiental). Na ficha, cada
critério é uma linha `chave = valor`; os valores permitidos estão abaixo.

### A06: extração

| Chave na ficha | Critério | Nível | Valores |
| --- | --- | --- | --- |
| `Mn.C1.correcao` | Correção factual | Por menção | `correta` / `parcial` / `incorreta` |
| `Mn.C2.fundamentacao` | Fundamentação na evidência: a citação, no contexto, apoia o termo e a categoria (não está negada, hipotética nem atribuída a outro assunto) | Por menção | `sustenta` / `nao_sustenta` |
| `Mn.C3.categoria_escopo` | Categoria certa entre `microorganism`, `antimicrobial`, `resistance`, `one_health`, `location`, `date`, e pertinente a AMR/One Health | Por menção | `adequada` / `duvidosa` / `inadequada` |
| `C4.cobertura` | Cobertura | Documento | `2` cobre o essencial / `1` parcial / `0` omite o essencial |
| `C5.omissao.N` | Omissões potencialmente importantes | Lista | `termo \| categoria \| frase \| importância (alta/media) \| citável (sim / nao_repetido / nao_literal)`; na primeira linha, `nenhuma` se não houver |
| `C6.evento` e `C6.evento_trecho` | Evento do contrato (surto, detecção de resistência, vigilância) descrito no texto | Documento | `sim` (com a frase) / `nao` / `duvidoso` |
| `C7.juizo` | Juízo global | Documento | `adequada` / `parcial` / `inadequada`; para vazio: `vazio_justificado` / `vazio_nao_justificado` |

O C5 separa dois fenômenos: o modelo deixou de extrair algo citável (comportamento
do modelo) ou a única forma possível era um termo repetido, que o contrato proíbe
(restrição do contrato).

### A08: resumo

| Chave na ficha | Critério | Nível | Valores |
| --- | --- | --- | --- |
| `Tn.S1.correcao` | Fora do contexto, o trecho preserva o sentido (negação, hipótese, atribuição, números) | Por trecho | `sim` / `nao` |
| `Tn.S2.fundamentacao` | O trecho é afirmação do próprio documento, e não fala de terceiros ou contexto lateral | Por trecho | `sim` / `nao` |
| `S3.cobertura` | Cobertura da mensagem central sobre AMR/One Health | Documento | `2` / `1` / `0` |
| `S4.omissao.N` | Informação central ausente, com a frase que a conteria | Lista | texto livre curto; `nenhuma` na primeira linha se não houver |
| `S5.escopo` | Adequação ao escopo ARIES | Documento | `2` focado / `1` misto / `0` lateral |
| `S6.redundancia` | Redundância entre os trechos | Documento | `sim` / `nao` |
| `S7.juizo` | Juízo global | Documento | `adequado` / `parcial` / `inadequado` |

### A05: relevância (extensão opcional)

| Chave na ficha | Critério | Valores |
| --- | --- | --- |
| `A05.rotulo` | Relevância pelo recorte do [guia de relevância](classification-annotation-protocol-v1.md#recorte-primário--oq-011-closed): AMR/AMU material, inclusive One Health ligado a AMR; One Health genérico sem relação material com AMR/AMU é `irrelevant` | `relevant` / `irrelevant` / `needs_review` |
| `A05.motivo` | Motivo curto, obrigatório para `needs_review` | texto livre |
| `A05.frases` | Frases que sustentam o rótulo | números das frases |

Para todos os itens: `confianca` (`alta`/`media`/`baixa`) e `notas` livres curtas.

## 4. Procedimento

1. **Materiais por documento**, gerados pelo script de leitura a partir dos artefatos
   selados reabertos pelos validadores canônicos:
   - o título e o `prepared_text` congelados, com frases numeradas pelo `sentences()`
     (trechos fora das frases aparecem marcados `[—]`, nunca ocultos);
   - a saída selada da C1-v2 (A06 ou A08) ou, na extensão A05, nenhuma saída;
   - o bloco de respostas vazio.
2. **Etapa 1, sem contraste.** O revisor lê o texto e a saída e preenche todas as
   chaves obrigatórias. As fichas A05 têm código neutro (D01–D23), em ordem
   embaralhada fixa, sem rank nem identificador do documento.
3. **Selo.** O comando `q-reveal` só prossegue se todas as fichas da etapa 1 estiverem
   completas. Ele grava o SHA-256 de cada uma em `stage1-seal.json` (criação
   exclusiva) e só então gera as fichas da etapa 2. Não há segunda revelação.
4. **Etapa 2, com contraste.** As fichas da etapa 2 mostram o material auxiliar: o
   inventário de termos do vocabulário S32 com o número de ocorrências e a
   citabilidade sob o contrato, as saídas do C0 e, na extensão A05, os rótulos e as
   frases citadas pelo C0 e pela C1-v2. O revisor pode **acrescentar** omissões
   (`omissao_apos_contraste`) ou uma nota (`A05.pos_contraste`), sem editar a etapa
   1. A agregação futura confere os SHA-256 selados.
5. **Ordem:** A06 e A08 por rank; A05 pelos códigos neutros.
6. **Registro:** fichas privadas, fora do Git, com permissão 0600. Os resultados
   agregados vão para um documento próprio.

**O contraste S32 não é referência gold.** É um léxico fechado: não reconhece
termos fora do vocabulário (como `fluoroquinolones`) e conta formas genéricas e
repetidas. Serve só para lembrar o revisor de candidatos e mostrar a citabilidade.

## 5. Congelamento e geração das fichas

O protocolo é congelado no momento em que as fichas são geradas:

1. este arquivo deve estar commitado e sem alterações locais;
2. o revisor calcula o SHA-256 do arquivo (`sha256sum`) e o passa ao gerador;
3. `q-prepare` recusa hash divergente ou arquivo não commitado, grava o hash em cada
   ficha e no `manifest.json` privado, e recusa um diretório de saída já existente
   ou rastreável pelo Git.

Depois da geração, mudanças de significado exigem v2, nunca edição desta versão.
Como na regra do P4-01B, o primeiro uso torna a versão imutável.
Comandos em [scripts/README](../scripts/README.md#s51-b-c1-v2--análises-offline-e-revisão-q).

## 6. Extensão A05: viabilidade e enquadramento

**Viável com ficha simples, sem plataforma de anotação.** São 23 textos de 1.000 a
2.700 caracteres. Estimativa: 2 a 4 minutos por documento na etapa 1 (cerca de 60 a
90 minutos) e uns 15 minutos na etapa 2. O gerador já produz as 23 fichas com
`--include-a05`.

**Enquadramento no Protocolo A.** A [proposta científica](scientific-evaluation-post-v18-proposal.md#referências-permitidas-no-protocolo-a)
admite observação acadêmica simples para análise qualitativa, desde que autor,
procedimento e limites sejam declarados, e veda precision, recall e F1 em
documentos reais sem referência independente. Por isso, o resultado da extensão é
uma **observação acadêmica de revisor único** (`EXPLORATORY_SINGLE_REVIEWER_OBSERVATION`):

- relata, por condição, quantos rótulos coincidem com a observação e lista as
  divergências por documento;
- não calcula precision, recall, F1 nem κ contra a observação;
- não é `HumanAnnotation`, não usa os 60 da calibração nem altera os gates
  S15/S24/S25 do Protocolo B.

**Cegamento parcial.** Os rótulos ficam ocultos na etapa 1 e as fichas não trazem
rank nem identificador. Mesmo assim, o revisor já leu a
[comparação](s51-b-c0-c1v2-comparison-v1.md), que nomeia as discordâncias. Isso deve
constar como limite.

## 7. Direitos e privacidade

Os 23 documentos do E23 têm `may_display_internal = true` e
`may_redistribute = false`. As fichas com texto podem ser exibidas ao revisor
localmente, mas não podem ser publicadas nem commitadas. O gerador recusa diretório
de saída dentro do repositório que não seja ignorado pelo Git. Só os agregados, sem
reproduzir o texto, entram no repositório.

## 8. Produto

- Por critério, contagens e listas (por exemplo, vazios justificados em 6, omissões
  citáveis e não citáveis).
- Na extensão A05, coincidências e divergências com a observação, por condição.
- Nenhuma precisão, revocação ou F1: não há referência anotada.
- Rótulo do resultado: `EXPLORATORY_SINGLE_REVIEWER`.

## 9. Limites

- **Revisor único**, o responsável, sem segundo revisor nem medida de concordância.
- **Amostra pequena:** 9 itens no escopo mínimo, todos de documentos que o A05 da
  C1-v2 classificou como relevantes.
- **Viés de seleção:** só as saídas que passaram no validador. As 11 rejeitadas não
  têm resposta preservada; o diagnóstico F as trata.
- **Cegamento:** inexistente para A06/A08 (o revisor sabe que avalia a C1-v2) e
  parcial para A05 (seção 6).

## 10. Extensão opcional Q-C0

Não faz parte do escopo mínimo: aplicar a mesma ficha às saídas do C0 nos mesmos
documentos (A06 nos ranks 3, 6, 11, 12 e 15; A08 no rank 3). Daria uma comparação de
qualidade, e não só estrutural, entre as condições. Exige decisão própria e um v2
deste protocolo, porque as fichas atuais mostram as saídas do C0 só como contraste
na etapa 2.
