# S51-B C1-v3 — fase A08-iso: resultados estruturais (v1)

**Status:** A08-iso executada nos 7 documentos de P7 e validada offline (E1, seções 6–7)
em 16/11/2026. Registro estrutural; **avaliação científica NOT_PERFORMED** (Q-v2 B1-r1
não executado). Conjunto de desenvolvimento E23, sem generalização. Registro canônico
privado: `data/s51-c1v3-a08iso-closure-v1/closure.json` (SHA-256
`9884201919cbc997a2491831eb15931841844544461ae6ad7ced8dc400c0f924`). Relacionado:
[resultados A06](s51-c1v3-a06-results-v1.md) e [resultados P·r1](s51-c1v3-p-r1-results-v1.md).

**Atualização (16/11/2026):** a avaliação Q-v2 da r1 foi concluída e revelada; o
resultado e o encerramento da C1-v3 estão em [resultados r1](s51-c1v3-r1-results-v1.md).
Este registro permanece como estava na data da fase.

## 1. Execução

- **Upstream:** A05 e A06 **selados da C1-v2** (lote `5a56e871…`/`4f265ecf…`,
  método `s49-llm-selection`), nunca as extrações da C1-v3. Prompt H3
  (`s51-c1v3-h3-a08-prompt-v1`), 1.024 tokens de saída, produtor `9eabc416…`.
- **Campanha `a08iso-v1`** (escopo v7 `b8f1385c…`, decisão v1 `96185b3c…`): vaga 1
  concluída (r01, r03, r06); vaga 2 abortada com `READ_TIMEOUT` na verificação de
  runtime **antes** do claim do r12, depois de r08 e r11 concluídos; causa desconhecida;
  `SLOT_REQUIRES_REVIEW`. r12 e r15 nunca reivindicados.
- **Campanha `a08iso-v2`** (escopo v8 `9600e9ad…`, decisão v2 `da5c3100…`, 7 itens
  idênticos aos da v1): só r12 e r15, uma vaga cada, sem reserva;
  `C1V3_CAMPAIGN_COMPLETED`.
- Todas as sessões terminaram `TERMINATED`, com scheduling limpo e readback na linha de
  base. 7 respostas retidas, zero retry, zero fallback, nenhuma falha operacional
  A08-iso.

## 2. Desfechos (validador original e V2)

| Doc. | A06 C1-v2 selado | Original | V2 | Frases |
| --- | --- | --- | --- | --- |
| r01 | vazio | aceito, sem frase adequada | idêntico | 0 |
| r03 | vazio | aceito, sem frase adequada | idêntico | 0 |
| r06 | 1 menção | aceito, sem frase adequada | idêntico | 0 |
| r08 | vazio | aceito, sem frase adequada | idêntico | 0 |
| r11 | vazio | aceito, resumo | idêntico | 3 |
| r12 | vazio | aceito, resumo | idêntico | 2 |
| r15 | vazio | rejeitado (`SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT`) | rejeitado (sem ajuste tipográfico candidato) | — |

Original: 6 aceitos (2 com resumo), 1 rejeitado. A V2 não encontrou ajuste tipográfico
em nenhum documento e não muda nenhum desfecho, inclusive o do r15.

## 3. Matriz pareada estrutural em P7 (descritiva)

| Doc. | P·r1 P (A06 C1-v3 vazio) | P·r1 P+V2 | A08-iso (A06 C1-v2) |
| --- | --- | --- | --- |
| r01 | aceito, 0 frases | aceito, 0 frases | aceito, 0 frases |
| r03 | rejeitado | rejeitado | aceito, 0 frases |
| r06 | aceito, 0 frases | aceito, 0 frases | aceito, 0 frases |
| r08 | aceito, 3 frases | aceito, 3 frases | aceito, 0 frases |
| r11 | rejeitado | aceito, 3 frases | aceito, 3 frases |
| r12 | aceito, 2 frases | aceito, 2 frases | aceito, 2 frases |
| r15 | rejeitado | rejeitado | rejeitado |

P7 coincide com os 7 documentos cujo A06 da C1-v3 foi aceito (vazio); os upstreams
diferem (C1-v3 vazio; C1-v2 vazio salvo r06). As respostas são inferências distintas,
com hashes distintos (no registro canônico). A comparação é só estrutural: não indica
superioridade de configuração, não mede cobertura nem fidelidade e não substitui o
Q-v2 B1-r1 nem os critérios C1–C3.

## 4. Ledger e recursos

Ledger agregado da C1-v3 após a A08-iso: 31 chamadas (A06 13, A08 11, A08-iso 7),
96.693 tokens reservados, 26 vagas; 31 débitos = 31 claims = 31 transportes;
29 respostas retidas; 2 resultados remotos desconhecidos (r10 e r21, só na A06);
nenhuma anomalia, nenhum estorno. Restam 54 chamadas e 10 vagas (exatamente as sessões
regulares da r2, sem reserva). Orçamento declarado acumulado US$ 3,35; teto histórico
das sessões executáveis ≈ US$ 3,13; sem medição nem corte de cobrança.

## 5. Limitações e ameaças à validade

- n = 7; geração não reproduzível token a token; uma única rodada.
- 4 dos 6 aceitos não têm frase; o A08-iso depende quase só do documento.
- `READ_TIMEOUT` sem causa identificada; a continuação consumiu as 2 vagas que eram
  folga da r2.
- **Acessos ao inventário Q-v2:** o conteúdo do inventário do estágio A foi lido duas
  vezes, só para verificar ausência de coincidência textual (preflight A06: 0 de 476
  frases nas mensagens de sistema; documentos do commit `c8de522`: 0 coincidências),
  com apenas contagens exibidas. O inventário não influenciou requisições, upstreams,
  decisões nem seleção; o acesso fica registrado como ameaça à validade a considerar
  no B1.
