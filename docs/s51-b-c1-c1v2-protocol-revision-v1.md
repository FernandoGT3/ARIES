# S51-B C1-v2 — revisão versionada do protocolo A05

Estado: `C1_V1_HALTED_AFTER_RANK1 / C1_V2_IMPLEMENTED_OFFLINE / C1_V2_NOT_EXECUTED`.
Registro anterior a qualquer nova sessão generativa. Nenhuma inferência, GCP ou
transmissão do E23 ocorreu nesta revisão.

## Defeito e evidência

Na primeira sessão LIVE (rank 1 `s51v2-sci-014`), o A05 terminou em
`INVALID_RESPONSE` (`classification: campos ausentes/desconhecidos`). O
[RCA](s51-b-c1-rank1-a05-rca-v1.md) demonstrou, a partir do payload exato enviado
(`77a32292…`), que o prompt do A05 continha duas instruções de saída
incompatíveis: o contrato S37-v2 ("exactly these six keys", com três exemplos
diretos) e a instrução S43 de envolver a resposta em
`{"result", "context_references"}`. O parser aceitava só a segunda; os próprios
exemplos do prompt eram rejeitados por ele.

A resposta bruta não é persistida por desenho. Por isso, a forma exata devolvida
pelo modelo não é comprovável: a resposta direta de seis chaves é a explicação mais
provável, mas um envelope incompleto produziria o mesmo erro.

## Por que a C1-v1 foi interrompida

Com o defeito demonstrado, continuar no rank 2 tenderia a consumir a única tentativa
do A05 de cada documento sem produzir classificação. A C1-v1 foi encerrada
cientificamente após o rank 1. Os 56 artefatos da sessão permanecem inalterados, o
ledger não foi editado e o rank 1 não foi repetido dentro da C1-v1. O resultado
`INVALID_RESPONSE` é uma observação de conformidade técnica, não uma classificação
temática.
Tecnicamente, o lote C1-v1 continua `RESUMABLE` (próximo rank 2), porque o ledger
não é alterado; o encerramento é uma decisão científica registrada, e nenhuma sessão
nova será admitida nesse lote.

## Alteração introduzida na C1-v2

Novo módulo `extensions/s51_b_c1/c1v2_protocol.py` (`s51-c1-v2-a05-s37-direct-v1`):

- **A05** usa a requisição S37-v2 sem alteração (`s37-relevance-prompt-v2`, o
  mesmo prompt validado em execução real no piloto S41) e o parser S37-v2 sem
  alteração (`s37-final-quotes-v2`). O resultado recebe o `classifier_id`
  `s51-c1-v2-s37-direct-llama` e `context_references = []`. Uma falha de contrato
  vira `INVALID_RESPONSE` com o código fixo da validação S37
  (`S51_C1_V2_A05_REJECTED:<código>`), metadado estrutural sem conteúdo da
  resposta.
- **A06 e A08** continuam no protocolo S49, delegados sem modificação.
- Qualquer contexto recuperado é recusado (`S51_C1_V2_RETRIEVAL_FORBIDDEN`): a C1
  é a condição sem RAG.
- `run_gcp_live_increment()` usa a C1-v2 por padrão. `run_c1()` e a retomada
  TEST_ONLY mantêm os padrões S49 e não executam GCP LIVE.

S37, S43, S49, S41/S42/S43, ledger, transporte, parsers e corpus não foram
alterados. No runner, só `runner_implementation()` mudou: o fingerprint do produtor
passou a incluir as fontes de prompt/parser (seção seguinte); `_run_document()` e
`run_c1()` não mudaram. O parser não foi afrouxado: a forma em envelope agora é rejeitada pelo
contrato S37-v2.

## Contratos e identidades

| Item | C1-v1 | C1-v2 (local, antes de commit) |
| --- | --- | --- |
| Commit | `c7c4530` | a definir na publicação |
| Produtor `runner_implementation()` | `04aaa145…` (11 arquivos) | `3e823d85…` (16 arquivos) |
| Vínculo do dossiê | `2200b160…` | `fc295ba3…` |
| Driver | `a526c220…` | igual |
| Prompt A05 | S37-v2 + envelope S43 + S49 | S37-v2 puro |
| A05 do rank 1 (contagem exata) | 1.890 tokens | 1.718 tokens |

O produtor agora vincula também `experimental/s37_gcp/config.py`,
`experimental/s37_gcp/protocol.py`, `experimental/s37_gcp_v2/protocol.py` e
`extensions/s43_m/agents.py`, fontes dos prompts e parsers efetivamente usados.
As identidades C1-v2 serão recalculadas no commit publicado.

## Preservação e reabertura da C1-v1

O código corrente recusa o lote C1-v1 por divergência de produtor, como previsto.
A reabertura reprodutível usa o código histórico, sem tocar o checkout:

```bash
git archive c7c4530 | tar -x -C <diretório>
```

Com `PYTHONPATH=<diretório>/src:<diretório>/extensions:<diretório>/experimental`
e o repositório como diretório de trabalho, `reopen_gcp_live_resumable()` reabriu o
lote em 11/11/2026: produtor `04aaa145…`, `RESUMABLE`, sessão `TERMINATED`, A05
`INVALID_RESPONSE`, A06/A08 `SKIPPED`, checkpoint idêntico. O registro de
encerramento e a prova ficam no pacote privado da C1-v1.

## Por que corrigir agora e comparabilidade

A correção é registrada antes de qualquer outro documento ser processado, de modo
que nenhuma escolha dependa de resultados da C1-v2. A C1-v2 é uma **condição
revisada**, não um retry transparente: tem produtor, protocolo, ledger, manifesto,
checkpoints e autorizações próprios e deve rodar como lote completo desde o rank 1.
O rank 1 da C1-v1 é relatado à parte, como piloto com defeito de protocolo.

A comparação com C0 continua sobre o mesmo E23, a mesma ordem e o mesmo fluxo
A05 → A06 → A08 condicional, sem RAG. C0 não é referência gold; métricas
supervisionadas continuam ausentes.

## Validação offline

`tests/test_s51_b_c1_v2_protocol.py`, somente fixtures autorais:

- os três exemplos do prompt A05 são aceitos pelo parser do mesmo protocolo;
- o prompt A05 tem uma única instrução de saída e o payload é idêntico ao
  `s37_gcp_v2.request`;
- classificação relevante, irrelevante e abstenção;
- respostas malformadas, envelope C1-v1, chaves extras, identidade estranha e
  evidência ausente, ambígua ou malformada são rejeitadas com códigos fixos;
- contexto recuperado é recusado para os três agentes;
- A06/A08 idênticos ao S49;
- pelo incremento real: A05 → A06 → A08 `SUCCEEDED` com referências vazias;
  A05 irrelevante pula A06/A08; falha de contrato do A05 consome uma única
  tentativa, sem retry.

O preflight exato real, local e sem geração, construiu e validou os payloads A05
C1-v2 dos 23 documentos congelados: zero falhas, 40.547 tokens de entrada no total
(1.546 a 2.002 por documento; rank 1 com 1.718), no máximo 7.449 caracteres de
mensagem (limite 16.000) e 8.729 no limite em bytes do S49 (teto 32.768); reserva A05
agregada de 64.099 tokens, dentro de 1.575.382. Cada payload é idêntico ao
`s37_gcp_v2.request` do documento. O entrypoint LIVE usa os padrões C1-v2 da
retomada GCP, e o teste ponta a ponta do driver confirma a identidade C1-v2 do A05. Regressões S41–S51 no modo do CI (`PYTHONPATH=src`): 917 aprovados,
1 ignorado (opt-in de modelo local); ruff, format, mypy, links e
`git diff --check` aprovados.

## Riscos remanescentes

A06 e A08 mantêm o envelope S49. Em sessões anteriores, com contexto recuperado, o
modelo o respeitou; sem contexto, o comportamento ainda não foi observado. Não há
contradição explícita nesses prompts, mas o A06 contém um fragmento de exemplo
fora do envelope.

## Pendências para uma sessão C1-v2

Commit e CI da revisão; nova decisão de escopo ou confirmação de que o escopo GCP v2
cobre a condição revisada; novo dossiê com o produtor publicado; nova decisão de
sessão do rank 1; S42/S43, janela, orçamento e readback novos; renovação do hold do
`gcloud` se a sessão ocorrer depois de 13/11/2026 às 15:02Z.
