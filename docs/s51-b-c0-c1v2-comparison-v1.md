# S51-B — comparação pareada C0 × C1-v2 no E23 v1

Estado: `PAIRED_COMPARISON_DONE / OFFLINE / NO_GOLD / NOT_ACCURACY`.
Comparação descritiva das duas condições executadas sobre os mesmos 23 documentos do
E23. Feita em 13/11/2026, só por leitura: os dois resultados foram reabertos pelos
validadores canônicos (`reopen_deterministic()` para o C0 e
`reopen_gcp_live_resumable()` para a C1-v2), sem inferência, sem GCP e sem alterar
artefato selado. Nenhum resultado diagnóstico foi usado.

**Concordância não é acurácia.** Não há referência gold. Quando as duas condições
concordam, isso não mostra que estão certas; quando discordam, não diz qual está
certa.

## 1. Condições e pareamento

| | C0 `RULE_BASELINE` | C1-v2 |
| --- | --- | --- |
| A05 | Regras léxicas `rule-baseline-v1` | `gpt-oss-20b`, protocolo S37-v2 direto |
| A06 | Extrator léxico S32 `limited-en-v1` | `gpt-oss-20b`, contrato `s49-explicit-source-fields-v3` |
| A08 | Extrativo S33 (até 3 frases) | `gpt-oss-20b`, frases literais completas (S49) |
| Execução | Local, 07/11/2026, determinística | VM GCP, 11–13/11/2026, temperatura 0, seed 37 |
| Registro | [estado C0](../AGENTS.md#s51-a-v2-encerrado--s51-b-c0-executada-localmente) | [encerramento](s51-b-c1-c1v2-closure-v1.md) |

O pareamento é exato: nos 23 documentos, `candidate_id`, `prepared_id`,
`prepared_sha256` e `content_sha256` são iguais nas duas condições, na mesma ordem.
Corpus `67009260…` conferido.

## 2. A05: classificação de relevância

### Tabela cruzada (23 documentos)

| C0 \ C1-v2 | relevante | irrelevante | erro operacional | Total C0 |
| --- | --- | --- | --- | --- |
| relevante | 10 | 0 | 1 | 11 |
| irrelevante | 1 | 6 | 0 | 7 |
| abstenção | 2 | 3 | 0 | 5 |
| **Total C1-v2** | 13 | 9 | 1 | 23 |

- **Os dois decidiram** (relevante ou irrelevante) em 17 documentos. Concordaram em
  16 (94,1%), com κ de Cohen = 0,88. Com 17 pares e uma única discordância, o κ é
  instável; serve só para descrever a concordância entre as condições.
- **Discordância:** rank 8 (`s51v2e-off-013`, OFFICIAL). O C0 não encontrou regra
  (`NO_RULE_MATCH`, irrelevante) e a C1-v2 classificou como relevante (`TOPIC_AMR`).
- **Abstenções do C0** (5): a C1-v2 decidiu todas. Os ranks 1 e 22 viraram relevantes
  (o 22 era `TITLE_ONLY_SIGNAL` no C0); os ranks 7, 13 e 16 viraram irrelevantes.
- **Erro operacional da C1-v2** (rank 2): o C0 classificou como relevante. A C1-v2
  não tem observação do modelo nesse documento.
- **A C1-v2 nunca se absteve.** Isso não é uma vantagem em si: sem gold, não se sabe
  se as 5 decisões que substituíram abstenções estão certas.

Concordância exata incluindo abstenção e erro como categorias: 16/23.

### Por estrato

| Estrato | C0 rel / irr / abst | C1-v2 rel / irr / erro | Pares concordantes entre os decididos |
| --- | --- | --- | --- |
| NEWS (3) | 0 / 2 / 1 | 0 / 3 / 0 | 2/2 |
| OFFICIAL (10) | 5 / 3 / 2 | 6 / 4 / 0 | 7/8 |
| SCIENTIFIC (10) | 6 / 2 / 2 | 7 / 2 / 1 | 7/7 |

### Evidência citada

Nos 10 documentos relevantes nas duas condições, a evidência da C1-v2 (1 a 3 trechos)
se sobrepõe a algum trecho do C0 (1 trecho) em 7. Nos ranks 6, 10 e 21 elas apontam
para partes diferentes do texto. Os códigos de motivo são de taxonomias distintas
(`EXPLICIT_AMR_PHRASE` × `TOPIC_AMR`) e não se comparam diretamente.

## 3. A06: extração

| Situação | Documentos | C0 | C1-v2 |
| --- | --- | --- | --- |
| A06 executado nas duas | 10 (ranks 3, 4, 6, 10, 11, 12, 15, 20, 21, 23) | 10 válidos, todos não vazios (1 a 8 pares categoria-termo) | 5 válidos (1 não vazio) e 5 rejeitados |
| Só no C0 | 1 (rank 2) | válido, 8 pares | `SKIPPED` (erro operacional no A05) |
| Só na C1-v2 | 3 (ranks 1, 8 e 22) | `SKIPPED` | ranks 1 e 8 válidos e vazios; rank 22 rejeitado |
| Eventos candidatos | — | 0 | 0 |

A extração foi comparada por conjuntos de (categoria, termo em minúsculas), não por
contagem de menções. Nos 10 documentos executados nas duas condições, **a
interseção é vazia em todos**. A única menção válida da C1-v2 (rank 6,
`antimicrobial: fluoroquinolones`) não está no vocabulário S32, enquanto o C0
encontrou ali `antibiotic`, `antibiotics` e `antimicrobial resistance`. Os
conjuntos do C0 são produto de um léxico fechado e não são referência: muitos
termos são genéricos ou repetidos (por exemplo, `animal`/`animals`, `e. coli`/
`escherichia coli`).

A diferença de A06 entre as condições é, portanto, sobretudo estrutural: o
extrator léxico sempre produz saída válida, e a C1-v2 ou se abstém ou é rejeitada
pelo contrato. Este resultado não diz qual condição extrai melhor; isso é papel da
[revisão Q](s51-b-c1-c1v2-q-review-protocol-v1.md).

## 4. A08: sumarização

| Situação | C0 | C1-v2 |
| --- | --- | --- |
| Executado | 11 (todos os relevantes do C0) | 7 |
| Válidos | 11, com 3 trechos cada (33) | 2 (ranks 1 e 3), com 3 trechos cada |
| Rejeitados | 0 | 5 |
| `SKIPPED` por A06 rejeitado | — | 6 |

Só o rank 3 tem resumo válido nas duas condições: 2 dos 3 trechos são as mesmas
frases. O rank 1 tem resumo só na C1-v2, porque o C0 se absteve no A05.

## 5. Custos, tempos e tokens

| Medida | C0 | C1-v2 | Completude |
| --- | --- | --- | --- |
| Tempo de processamento dos agentes | 0,048 s no total (CPU local) | 3.298 s de inferência (≈55 min), da partida do transporte até o desfecho, nas 43 tentativas | Completo nos dois |
| Inferência por tentativa | — | A05 63,6–94,1 s; A06 válido 50,5–80,5 s e rejeitado 83,0–120,2 s; A08 válido 68,4–93,1 s e rejeitado 69,0–81,7 s | Completo |
| Envelope da sessão (START até `TERMINATED` confirmado) | — | 11.223 s (≈3 h 7 min) nas 23 sessões do ledger, de 346 a 623 s por documento | **Incompleto:** exclui as 2 sessões abortadas antes do claim, as Recovery A, a preparação e o tempo de GCE fora do envelope |
| Tokens de entrada (contagem exata do preflight) | 0 | 69.367 enviados (51.816 aceitos e 17.551 rejeitados) | Completo; os 1.756 do A05 do rank 2 não foram enviados |
| Tokens de saída | 0 | 6.064 nas 31 respostas aceitas | **Incompleto:** as 11 rejeitadas não têm usage (no máximo 1.024 cada) |
| Total real registrado no ledger | 0 | 57.880 (só respostas aceitas) | **Incompleto**, pelo mesmo motivo |
| Custo em dinheiro | 0 | Não medido | Só existe o teto de 0,25 USD por sessão da autorização, que não é medição |

O rank 2 registrou 18,8 s entre a marca de transporte e o erro, sem POST ao modelo.
Esse tempo está incluído nos 3.298 s.

## 6. Leitura

- **A05:** as duas condições concordam fortemente quando ambas decidem, e a C1-v2
  resolve as abstenções do C0. É o agente em que a comparação é informativa. Saber
  se as decisões estão certas exige referência humana, fora deste documento.
- **A06 e A08:** o C0 sempre produz saída estruturalmente válida; a C1-v2 raramente.
  A diferença reflete o contrato e o comportamento do modelo diante dele, não a
  qualidade da extração ou do resumo. A qualidade semântica das 9 saídas válidas da
  C1-v2 é avaliada na [revisão Q](s51-b-c1-c1v2-q-review-protocol-v1.md), e os
  mecanismos de rejeição no diagnóstico F.
- **Custo:** a C1-v2 custou cerca de 55 minutos de inferência e 3 horas de sessões
  de VM para 23 documentos; o C0, frações de segundo.

## 7. Limites

- Sem gold e sem métrica supervisionada; amostra de 23 documentos (3, 10 e 10 por
  estrato).
- O C0 e a C1-v2 diferem em método, não só em modelo; a comparação é entre
  condições inteiras.
- A taxonomia de motivos do A05 difere entre as condições.
- O κ é instável com 17 pares e uma discordância.
- Os custos de saída da C1-v2 são parciais, como indicado na seção 5.

## 8. Reprodução

Todos os números deste documento são reproduzidos pelo subcomando `compare` do
[script de análise offline](../scripts/s51_c1v2_offline_analysis.py). Ele reabre o
corpus, o C0 e a C1-v2 pelos validadores canônicos, confere o pareamento e imprime um
resumo JSON determinístico (mesmo SHA-256 em execuções repetidas). O detalhe por
documento só é gravado com `--rows`, em caminho privado ignorado pelo Git. Comandos
em [scripts/README](../scripts/README.md#s51-b-c1-v2--análises-offline-e-revisão-q).
