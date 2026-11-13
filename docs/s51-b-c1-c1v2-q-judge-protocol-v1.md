# S51-B C1-v2 — protocolo da revisão Q automatizada pelo Claude Code v1

Estado: `PROTOCOL_READY_TO_FREEZE / NOT_STARTED / EXPLORATORY_AUTOMATED_JUDGE`.
Identificador: `s51-c1v2-q-judge-v1`. Versão automatizada da revisão Q prevista na
[decisão R2](s51-b-c1-c1v2-r2-review-v1.md#decisão). O
[protocolo Q v1](s51-b-c1-c1v2-q-review-protocol-v1.md), de revisão humana, é
preservado como histórico e continua disponível; este documento não o substitui nem
o edita. Instruções lidas pelo avaliador:
[instruções v1](s51-b-c1-c1v2-q-judge-instructions-v1.md).

## 1. Objetivo e limites

Avaliar, com o próprio Claude Code como avaliador, a qualidade semântica das saídas
da C1-v2 e a relevância dos 23 documentos do E23, para fundamentar a manutenção dos
agentes. O resultado é uma **referência exploratória automatizada**
(`EXPLORATORY_AUTOMATED_JUDGE`):

- não é gold, não substitui resultados selados e não entra nos denominadores da C1-v2;
- concordância com o avaliador não é acurácia;
- não se calculam precision, recall ou F1 contra o avaliador, conforme as
  [referências permitidas no Protocolo A](scientific-evaluation-post-v18-proposal.md#referências-permitidas-no-protocolo-a);
- recomendações nunca são aplicadas automaticamente.

## 2. Direitos

Por decisão do responsável, registrada em 13/11/2026, a questão de direitos dos
documentos do E23 para esta avaliação está **fechada e aprovada**: o processamento
dos textos pelo Claude Code, nos serviços aos quais o responsável já tem acesso, está
coberto. Não se desenvolve integração de API, SDK ou cliente próprio. Os pacotes e
os julgamentos ficam em diretório privado, de preferência fora do repositório, ou
ignorado pelo Git; nada com texto dos documentos é commitado.

## 3. Itens e lotes

| Agente | Itens | Código neutro | Lotes |
| --- | --- | --- | --- |
| A05 | os 23 documentos | D01–D23 | 5 lotes: 5, 5, 5, 4 e 4 itens |
| A06 | as 7 extrações estruturalmente válidas | E01–E07 | 2 lotes: 4 e 3 |
| A08 | os 2 resumos estruturalmente válidos | S01–S02 | 1 lote |

Os códigos seguem uma ordem pseudoaleatória fixa (SHA-256 do identificador), sem
relação com o rank. Os pacotes não trazem rank, identificador do documento nem
resultado de C0 ou C1-v2. Nos lotes A06 e A08, o avaliador vê o texto e a saída
selada do agente avaliado, que é o objeto da avaliação, mas não o C0 nem os estados
dos outros agentes.

## 4. Organização privada

```text
<diretório privado, de preferência fora do repositório>/
  manifest.json            código → candidato, rank e hash; hashes do protocolo,
                           das instruções, do corpus e dos checkpoints C1-v2
  batches/<lote>/
    PACKAGE.md             cabeçalho, instruções congeladas e itens numerados
    LAUNCH.txt             prompt exato de lançamento (1ª tentativa)
    LAUNCH-r2.txt          prompt exato da 2ª tentativa, se necessária
  outputs/<lote>.json      gravado pelo avaliador
  outputs/<lote>.r2.json   2ª tentativa, só se a 1ª for inválida
  seal.json                selo dos julgamentos, antes de qualquer revelação
```

O avaliador recebe só o caminho do `PACKAGE.md` e o caminho de saída. O
`manifest.json` fica fora da pasta do lote.

## 5. Isolamento das sessões

O Claude Code não oferece um sandbox que impeça um subagente de ler outros arquivos.
O isolamento combina contexto novo, conteúdo neutro e instrução:

1. **Contexto novo, nunca bifurcado.** Cada lote é avaliado por uma sessão nova do
   Claude Code em que o responsável cola o `LAUNCH.txt` (preferida, sobretudo no A05)
   ou por um subagente iniciado sem herdar a conversa (nunca o tipo `fork`). A sessão
   que conhece os resultados não avalia; no máximo lança o subagente com o texto exato
   do `LAUNCH.txt`.
2. **Sessão aberta na pasta do lote, fora do repositório.** Com o diretório privado
   fora do repositório, a sessão nova não carrega o `AGENTS.md`, que resume os
   resultados da C1-v2, nem a memória do projeto. A única gravação é a do JSON de
   saída, fora da pasta do lote, que o Claude Code pede para aprovar.
3. **Um lote por contexto**, e cada contexto avalia um único lote.
4. **Conteúdo neutro:** códigos sem rank e sem identificadores; nenhum resultado nos
   pacotes; o mapeamento fica no `manifest.json`.
5. **Instrução:** ler só o pacote, gravar só a saída, não pesquisar o repositório, não
   executar comandos e não acessar a web.
6. **Modelo:** o padrão é o modelo da sessão (Claude Opus 5.5). O avaliador informa o
   identificador do modelo em `evaluator.model`. Uma segunda leitura, quando houver,
   pode usar outro modelo disponível no Claude Code, como o Sonnet, para alguma
   independência.

Limites residuais, declarados: o Claude Code não impede tecnicamente que o avaliador
leia outros caminhos do disco, inclusive o repositório, o `manifest.json` ou outros
lotes; instruções gerais do usuário, se existirem, também são carregadas; e o modelo
é o mesmo que o desenvolvedor usa. O cegamento não é absoluto. A verificação possível
é que a saída não cite nada além do pacote.

## 6. Saída, validação e congelamento

O formato está nas [instruções, seção 5](s51-b-c1-c1v2-q-judge-instructions-v1.md#5-formato-de-saída).
O subcomando `judge-check` do
[script de análise offline](../scripts/s51_c1v2_offline_analysis.py) verifica, sem
escrever nada:

- se o pacote não mudou desde a geração (SHA-256);
- o esquema: chaves exatas, valores permitidos e coerência (por exemplo, `RELEVANT`
  exige critério; `IRRELEVANT` exige exclusão e nenhum critério; `UNCERTAIN` exige
  incerteza registrada);
- se os códigos dos itens são exatamente os do lote, na ordem;
- se `batch_id` e `package_sha256` coincidem;
- **cada citação**: deve ser trecho literal da frase indicada, conferido contra o
  documento congelado reaberto pelos validadores canônicos, e não contra o pacote;
- no A06, um julgamento por menção selada; omissões com `term` contido na citação;
  `empty_verdict` coerente com a saída selada;
- no A08, um julgamento por trecho selado.

**Tentativas:** no máximo duas por lote. Uma saída inválida é preservada e o lote é
reavaliado num contexto novo com `LAUNCH-r2.txt`. Vale a primeira tentativa válida.
Lote sem tentativa válida fica registrado como tal; nada é corrigido à mão.

**Congelamento:** `judge-seal` só prossegue se todos os lotes forem válidos. Ele grava
`seal.json` uma única vez, com o SHA-256 de cada saída. Depois do selo, `judge-check`
recusa qualquer julgamento editado, acrescentado ou removido
(`SEALED_JUDGMENTS_CHANGED`). Sem selo válido, a revelação é recusada (`NOT_SEALED`).
Só depois do congelamento os resultados de C0 e C1-v2 são revelados.

**Congelamento do protocolo:** `judge-prepare` exige este arquivo e o de instruções
commitados, sem alterações locais, e seus SHA-256. Mudanças de significado depois da
geração exigem v2.

## 7. Revelação e compilado (próximo incremento)

Depois do selo, um subcomando `judge-reveal`, a implementar, juntará os julgamentos aos
resultados de C0 e C1-v2 pelas reaberturas canônicas e gerará um compilado privado
em JSON e CSV, com:

- os 23 julgamentos A05, as 7 avaliações A06 e as 2 A08, com evidências;
- os resultados de C0 e C1-v2 e as classes de concordância (os três iguais, avaliador
  igual a um só, todos diferentes, avaliador `UNCERTAIN`);
- no A06, a citabilidade de cada omissão sob o contrato, calculada pelo script
  (ocorrência única, repetida ou sem forma literal), separando omissão do modelo de
  informação que o contrato impede extrair;
- no A08, a separação entre fidelidade literal (garantida) e qualidade da síntese;
- limitações por agente, hipóteses de causa e recomendações, rotuladas como hipóteses.

**Backlog técnico-científico:** cada achado recebe uma categoria entre modelo, prompt,
parser, validador, cobertura semântica, encadeamento entre agentes e falha só
operacional. É a mesma taxonomia da síntese conjunta com o diagnóstico F.

**Segunda leitura (opcional):** para itens `UNCERTAIN`, de baixa confiança ou com
divergência relevante, um novo contexto relê o mesmo pacote. Uma discordância entre
leituras deixa o item `CONTESTED`.

## 8. Relação com o diagnóstico F

O diagnóstico F continua separado, voltado às 12 tentativas com falha e à captura de
respostas brutas. Os julgamentos Q não reprocessam nada nem substituem resultados
primários. A decisão sobre uma condição experimental nova para A06/A08 vem depois da
síntese conjunta de F e Q.

## 9. Limites

- O avaliador pertence à mesma família de modelos que o desenvolvedor do ARIES usa no
  Claude Code; não é independente como um revisor humano.
- A saída não é determinística: o Claude Code não expõe temperatura nem semente.
- O isolamento é por instrução e conteúdo neutro, não técnico.
- No A06 e no A08, o avaliador sabe que avalia a saída de um agente.
- Lotes de 4 ou 5 itens podem induzir comparação entre documentos do mesmo lote.
- Amostra pequena: 23, 7 e 2 itens.

## 10. Reprodução

Comandos em [scripts/README](../scripts/README.md#s51-b-c1-v2--análises-offline-e-revisão-q).
