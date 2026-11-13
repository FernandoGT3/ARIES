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

## 6. Reprodução

O resultado acima é reproduzido pelo subcomando `f0` do
[script de análise offline](../scripts/s51_c1v2_offline_analysis.py), que reabre o
corpus e o lote pelos validadores canônicos e imprime um JSON determinístico (mesmo
SHA-256 em execuções repetidas). Comandos em
[scripts/README](../scripts/README.md#s51-b-c1-v2--análises-offline-e-revisão-q).
O script também lista as dependências de informação ausente (A06 e A08 do rank 2).

## 7. Desenho mínimo do F1–F4 (não implementado)

Verificação feita contra o código existente, sem implementar nada.

### Limites que já existem

| Limite | Valor | Fonte |
| --- | --- | --- |
| Chamadas por sessão supervisionada | 1 a 3 | `s41_p.contracts.Limits.max_calls` e `s49.executor.LiveExecutor` |
| Tokens por sessão (entrada + reserva de saída acumuladas) | ≤ 60.000 | `s49.diagnostics` (preflight exato) |
| Saída por chamada | 1.024 tokens | parâmetros da requisição (seção 3) |
| Janela por slot de pacote | STOP lógico em +45 min, `terminationTime` em +50 | [pacote de sessões](s51-b-c1-session-pack-v1.md) |
| Teto de custo por sessão | 0,25 USD (teto de autorização, não medição) | pacotes da C1-v2 |

Esses limites não precisam mudar. Uma sessão diagnóstica comporta no máximo 3
chamadas. As 12 requisições têm de 1.425 a 1.756 tokens de entrada; 3 delas, com a
reserva de saída, somam no máximo cerca de 8.300 tokens, muito abaixo de 60.000. Com
até 120 s por chamada (o maior valor observado), 3 chamadas cabem em uns 6 minutos
de inferência, dentro da janela de 45 minutos.

### Desenho proposto

- **4 sessões de 3 chamadas**, uma chamada por agente que falhou, sem repetir
  documento: (ranks 2, 4, 10), (20, 21, 22), (23, 6, 8) e (11, 12, 15). Cerca de
  40 minutos de VM, contra cerca de 85 minutos com 12 sessões de 1 chamada. Um slot
  reserva para o aborto antes do claim, como nos pacotes.
- **Mesma VM, modelo e túnel** (`aries-llm-dev`, `gpt-oss-20b`, runtime e
  configuração conferidos pela evidência de runtime antes de cada transporte), sob um
  contrato operacional próprio: uma autorização diagnóstica humana que lista
  exatamente as 12 tuplas (rank, agente, `request_sha256`) deste F0, o agrupamento
  por sessão, a política de retenção e a validade. O executor reconstrói cada
  requisição como no F0 e recusa enviar qualquer uma cujo hash não esteja na lista.
  Cada item é enviado no máximo uma vez.
- **Retenção local e privada** da resposta bruta (`Generation.final`), do usage e da
  duração, em diretório privado ignorado pelo Git, com arquivos exclusivos de
  permissão 0600 e SHA-256 registrado. Nada fica no lado remoto, como já exige o
  `GCP_RETENTION`. Isso exige decisão própria, porque a C1 primária não guarda
  respostas.
- **Subcódigos e evidências.** Na execução, só o desfecho do parser canônico
  (`c1v2_protocol.parse`) e o código permitido por `s49.diagnostics.failure()`. Depois,
  offline, o mesmo parser é reaplicado à resposta guardada, que é determinística e não
  exige nova inferência, para obter a causa exata (por exemplo, citação não
  encontrada ou ambígua), as ocorrências e o intervalo de cada citação, e a checagem
  de unidade de frase. Isso importa porque `failure()` classifica a mensagem
  "relação sem evidência local" como `UNCLASSIFIED_ERROR`.
- **Classificação** de cada item: `REPRODUZIDO` (mesmo motivo selado), `DIVERGENTE`
  (outro motivo ou resposta aceita) ou `PRIMEIRA_OBSERVAÇÃO` (A05 do rank 2).
- **Separação integral.** Diretórios e registro de tentativas próprios; o lote, o
  ledger e os checkpoints do E23 são só lidos, pela reabertura canônica. O módulo
  diagnóstico fica em `extensions/s51_b_c1_operational/`, fora dos arquivos que
  compõem `runner_implementation()`, então o produtor `3e823d85…` não muda. Os
  resultados são rotulados diagnósticos e nunca entram nos denominadores da C1-v2.
  **Correção (13/11/2026, F1):** o local indicado preserva o produtor, mas não a
  assinatura das sessões C1: `s51_b_c1_operational.driver.implementation()` calcula o
  hash de todos os `.py` desse pacote, e os dossiês selados a conferem. O executor foi
  implementado em `extensions/s51_b_c1_diagnostic/`
  ([F1](s51-b-c1-c1v2-f1-diagnostic-executor-v1.md#2-separação-e-reprodutibilidade)).
- **Segurança.** Zero retry e zero fallback; a mesma supervisão S41/S42/S43, com
  watchdog, STOP, leitura independente e limpeza do scheduling dos pacotes; leitura
  limpa nova antes da montagem; renovação do hold da revisão 724 do `gcloud` e
  conferência do hash do túnel; qualquer estado inesperado para a campanha.

### Esforço e decisões

O F1 é um módulo pequeno, que reutiliza o construtor, a montagem HTTP, o
`LiveExecutor`, o preflight exato, o parser canônico e o controle de sessão dos
pacotes, com testes offline sobre o lote sintético existente. A parte de maior risco
é ligar o alvo diagnóstico ao caminho de sessão do driver. Estimativa: um a dois dias
de trabalho.

Decisões necessárias antes do F1: retenção local da resposta bruta; autorização para
desenvolver o executor; agrupamento (4 × 3 ou 12 × 1); e, depois, a autorização LIVE
com janela própria.
