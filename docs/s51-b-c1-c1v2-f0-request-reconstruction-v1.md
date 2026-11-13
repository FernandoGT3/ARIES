# S51-B C1-v2 — F0: reconstrução offline das requisições com falha v1

Estado: `F0_DONE / 12_OF_12_EXACT / NO_INFERENCE / EXECUTOR_NOT_IMPLEMENTED`.
Primeira etapa do diagnóstico F ([decisão R2](s51-b-c1-c1v2-r2-review-v1.md#decisão)),
feita em 13/11/2026 só por leitura, sem inferência, GCP ou alteração de artefato
selado. O executor diagnóstico não foi implementado. O conjunto F segue a
[definição pré-registrada](s51-b-c1-c1v2-failure-analysis-v1.md#critério-pré-registrado),
sem mudança.

## 1. Pergunta

É possível reproduzir exatamente a entrada de cada tentativa com falha e executar
só o agente que falhou, usando as saídas anteriores seladas?

## 2. Método

Para cada documento, em ordem de rank, o script:

1. carregou o PreparedDocument congelado do E23 e conferiu seu hash com o checkpoint;
2. reconstruiu a requisição de cada estágio com o mesmo construtor da C1-v2
   (`s51_b_c1.c1v2_protocol.request`) e a mesma montagem HTTP (`s49.protocol.http_payload`),
   sem contexto RAG (`{"chunks": []}`, imposto pela própria C1);
3. alimentou o estágio seguinte com o resultado **selado** do anterior
   (`classification` para o A06; `classification` e `extraction` para o A08);
4. comparou o hash da requisição reconstruída com o `request_sha256` selado.

O produtor conferido no momento da verificação foi `3e823d85…`, o mesmo da execução.

## 3. Resultado

| Rank | Documento | Agente que falhou | Motivo selado | Entrada anterior usada | Hash |
| --- | --- | --- | --- | --- | --- |
| 2 | `s51v2-sci-006` | A05 | `OPERATIONAL_ERROR` sem POST | nenhuma | igual |
| 4 | `s51v2-off-007` | A06 | `INVALID_LITERAL_EVIDENCE` | A05 selado | igual |
| 6 | `s51v2-off-011` | A08 | chaves ausentes ou desconhecidas | A05 e A06 selados | igual |
| 8 | `s51v2e-off-013` | A08 | chaves ausentes ou desconhecidas | A05 e A06 selados | igual |
| 10 | `s51v2e-sci-004` | A06 | `INVALID_JSON_RESPONSE` | A05 selado | igual |
| 11 | `s51v2e-off-014` | A08 | `INVALID_LITERAL_EVIDENCE` | A05 e A06 selados | igual |
| 12 | `s51v2-off-005` | A08 | `INVALID_LITERAL_EVIDENCE` | A05 e A06 selados | igual |
| 15 | `s51v2e-sci-007` | A08 | `SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT` | A05 e A06 selados | igual |
| 20 | `s51v2e-sci-005` | A06 | relação sem evidência local | A05 selado | igual |
| 21 | `s51v2e-sci-008` | A06 | `INVALID_LITERAL_EVIDENCE` | A05 selado | igual |
| 22 | `s51v2e-sci-011` | A06 | relação sem evidência local | A05 selado | igual |
| 23 | `s51v2e-sci-003` | A06 | `INVALID_LITERAL_EVIDENCE` | A05 selado | igual |

**12 de 12 requisições reconstruídas são idênticas às seladas.** Como controle, as 31
requisições das tentativas aceitas também foram reconstruídas: 31 de 31 iguais.

Parâmetros de geração em todas as requisições: `gpt-oss-20b`, temperatura 0, seed
37, até 1.024 tokens de saída, `response_format: json_object`, `reasoning_effort:
low`, sem streaming.

## 4. Classificação

| Classe | Casos | O que o F pode mostrar |
| --- | --- | --- |
| Entrada idêntica e falha original observada | 11: os A06 dos ranks 4, 10, 20, 21, 22 e 23 e os A08 dos ranks 6, 8, 11, 12 e 15 | Se o mesmo motivo de rejeição se repete e qual é a causa (resposta, subcódigo, citação) |
| Entrada idêntica, sem resposta original | 1: o A05 do rank 2, que nunca chegou ao modelo | Apenas uma primeira observação do modelo nesse documento; não há o que reproduzir |
| Depende de informação ausente | O A06 e o A08 do rank 2 | Não há A05 selado. Um A06 diagnóstico teria de usar a saída do A05 diagnóstico, formando uma cadeia nova, que não replica nada da C1-v2 |

**É possível executar só os agentes que falharam.** O construtor é uma função pura
do documento e das saídas anteriores, e todas as saídas anteriores necessárias estão
seladas. O F precisa, portanto, de 12 chamadas, uma por agente que falhou, e não de
refazer as cadeias A05 → A06 → A08 (cerca de 30 chamadas).

## 5. Limitações que permanecem

- **Entrada igual não garante saída igual.** Temperatura 0 e seed fixa tornam a
  repetição provável, mas não garantida: ela depende também do mesmo binário, modelo,
  configuração e hardware do runtime. O F deve conferir a identidade do runtime e
  classificar cada caso como `REPRODUZIDO` (mesmo motivo selado) ou `DIVERGENTE`.
- **A resposta original não existe.** Mesmo num caso `REPRODUZIDO`, só o motivo
  agregado pode ser comparado ao selado. O subcódigo e a citação problemática passam
  a ser conhecidos pela primeira vez no F, e se referem à resposta diagnóstica.
- **Motivo agregado.** "Chaves ausentes ou desconhecidas" não registra em que nível
  do JSON falhou; `INVALID_LITERAL_EVIDENCE` não registra se a citação não foi
  encontrada ou se era ambígua. A coincidência do motivo é, portanto, uma
  coincidência grosseira.
- **Rank 2.** Fica como observação nova, sem par no original, e fora de qualquer
  comparação de reprodução.
- **Separação dos resultados.** As saídas do F nunca substituem os desfechos da
  C1-v2 nem entram em seus denominadores.

## 6. O que o executor precisaria, se autorizado

Sem criar infraestrutura nova além do necessário, reutilizando:

- o construtor e a montagem HTTP verificados aqui, com as saídas anteriores seladas;
- o `LiveExecutor` S49 e o preflight exato de tokens existentes;
- o parser canônico da C1-v2 (`c1v2_protocol.parse`) envolvido por um registrador
  que guarda a resposta bruta em privado e, na rejeição, o subcódigo de
  `s49.diagnostics.failure()`, além das ocorrências e do intervalo de cada citação;
- o controle de sessão S41/S42/S43 já usado nos pacotes.

Decisões necessárias antes: retenção local e privada da resposta bruta, autorização
para desenvolver o executor fora do produtor (com testes offline), número de sessões
(as 12 chamadas somam cerca de 18 minutos de inferência) e autorização LIVE.
