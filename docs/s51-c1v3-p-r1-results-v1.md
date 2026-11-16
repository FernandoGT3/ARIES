# S51-B C1-v3 — rodada P·r1 (A06 + A08): resultados estruturais por configuração (v1)

**Status:** P·r1 executada, validada offline (E1, seções 7.3 e 7.5) e **encerrada** em 16/11/2026.
Registro estrutural; **avaliação científica NOT_PERFORMED** (Q-v2 B1-r1 ainda não
executado). Conjunto de desenvolvimento E23, sem generalização. Registro canônico privado:
`data/s51-c1v3-p-r1-closure-v1/closure.json` (SHA-256
`7d8297966d38c2b2a82ab842e4594daaff7958b2d2d23c76fd0f2386fc5a0f24`); A06 em
[resultados A06](s51-c1v3-a06-results-v1.md). Respostas brutas e citações não entram no Git.

**Atualização (16/11/2026):** a avaliação Q-v2 da r1 foi concluída e revelada; o
resultado e o encerramento da C1-v3 estão em [resultados r1](s51-c1v3-r1-results-v1.md).
Este registro permanece como estava na data da fase.

## 1. Fase A08 (campanha `a08-v2`)

- Escopo v6 `cd10c7c7…`, decisão A08 v2 `0a8b6909…` (11 pares idênticos aos da v1
  `a6d432a3…`), produtor `9eabc416…`, campanha `09a2f72c…`.
- 4 sessões `C1V3_SESSION_COMPLETED` (3/3/3/2 chamadas), todas `TERMINATED`, scheduling
  limpo e readback na linha de base (`b3427bce…`, firewall `bb298e70…`).
- 11 envios, 11 respostas retidas (hash conferido com o desfecho), zero retry, zero
  fallback, nenhuma falha operacional. Validador original: 6 `SUCCEEDED`,
  5 `INVALID_RESPONSE`.
- Campanha anterior `a08-v1`: `SLOT_REJECTED` na vaga 1
  (`CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT` após `setScheduling`), VM nunca iniciada, zero
  claims; agendamento residual limpo com autorização própria. Incidente de campanha, não
  falha de item.
- Ledger agregado da C1-v3: 24 chamadas (A06 13, A08 11), 77.021 tokens, 20 vagas;
  24 débitos = 24 claims = 24 transportes; 22 respostas retidas; 2 resultados remotos
  desconhecidos (r10, r21 na A06); nenhuma anomalia, nenhum estorno.

## 2. Validação por configuração (E1, seção 7.5)

Validador A08: original em P e P+V1; V2 em P+V2 e P+V1+V2. 36 combinações elegíveis
(7 documentos × 4 + 4 × 2) sobre 11 inferências únicas; 16 combinações sem A08 (A06 não
aceito na variante ou falha operacional).

| Doc. | Upstream A06 | P | P+V2 | P+V1 | P+V1+V2 |
| --- | --- | --- | --- | --- | --- |
| r01 | vazio | aceita, sem frase adequada | idem | idem | idem |
| r03 | vazio | rejeitada (unidade literal incompleta) | idem | idem | idem |
| r06 | vazio | aceita, sem frase adequada | idem | idem | idem |
| r08 | vazio | aceita, 3 frases | idem | idem | idem |
| r11 | vazio | rejeitada (evidência literal inválida) | **aceita, 3 frases** (V2: 2 ajustes) | rejeitada | **aceita, 3 frases** (V2: 2 ajustes) |
| r12 | vazio | aceita, 2 frases | idem | idem | idem |
| r15 | vazio | rejeitada (unidade literal incompleta) | idem | idem | idem |
| r04 | parcial | — (A06 rejeitado) | — | rejeitada (unidade literal incompleta) | rejeitada (idem) |
| r20 | parcial | — | — | aceita, 3 frases | aceita, 3 frases |
| r22 | parcial | — | — | aceita, 3 frases | aceita, 3 frases |
| r23 | parcial | — | — | rejeitada (evidência literal inválida) | rejeitada (V2: 1 ajuste; resta unidade incompleta) |
| r10, r21 | falha operacional A06 | — | — | — | — |

**Totais por configuração (13 documentos):**

| Configuração | A08 aceitos | com resumo (`SUMMARIZED`) | A08 rejeitados | sem A08 |
| --- | --- | --- | --- | --- |
| P | 4 | 2 | 3 | 6 |
| P+V2 | 5 | 3 | 2 | 6 |
| P+V1 | 6 | 4 | 5 | 2 |
| P+V1+V2 | 7 | 5 | 4 | 2 |

"Aceito" é aceitação estrutural pelo validador da configuração; r01 e r06 são aceitos sem
nenhuma frase (`NO_SUITABLE_SENTENCE`). Nada aqui mede cobertura, correção ou fidelidade.

**Denominadores distintos:** P e P+V2 têm A08 em 7 documentos (os 7 com A06 aceito);
P+V1 e P+V1+V2, em 11 (os 7 mais os 4 recuperados pela V1). As contagens acima não são
taxas comparáveis entre si e **não indicam configuração vencedora**: a escolha segue a
regra da seção 12 do E1, depois do Q-v2 B1-r1 e dos critérios C1–C3.

## 3. Efeito das variantes (estrutural)

- **V1 (A06):** recupera parcialmente 4 rejeições A06 (r04, r20, r22, r23), viabilizando
  4 pares A08; 2 deles geram resumo aceito.
- **V2 (A06):** nenhum efeito isolado (nenhuma rejeição A06 recuperada).
- **V2 (A08):** recupera r11 (2 ajustes tipográficos, de rejeitado para 3 frases aceitas);
  em r23 o ajuste é aplicado, mas a resposta continua rejeitada por outra regra.
- **Upstream vazio × parcial:** dos 7 pares com A06 vazio, 4–5 são aceitos conforme a
  configuração, mas só 2–3 com frases (r01 e r06 aceitos sem frase); dos 4 parciais, 2 são
  aceitos com frases (r20, r22).

## 4. Governança da janela LIVE

A campanha `a08-v2` foi montada e executada com t0 = 12:40Z por autorização explícita:
o responsável propôs t0 12:40Z, a divergência dos horários listados (15:30Z/15:35Z
correspondiam a t0 14:00Z) foi apresentada antes da montagem, o responsável confirmou
"Sim, t0 12:40Z" e, após o GO/NO-GO com os horários reais (fim S41 14:10Z), concedeu
"Autorizo LIVE" às 12:32Z. Nenhum desvio de governança.

## 5. Limitações e ameaças à validade

- n pequeno (13 documentos; 11 pares); E23 é conjunto de desenvolvimento.
- 7 dos 11 upstreams A06 são vazios; o A08 nesses casos depende só do documento.
- Duas falhas operacionais A06 sem código persistido; hipótese de teto de 1.024 tokens
  não comprovada.
- Geração não reproduzível token a token; uma única rodada (r1).
- Aceitação estrutural ≠ utilidade científica; a escolha da configuração (seção 12 do
  E1) depende do Q-v2 B1-r1 e dos critérios C1–C3, ainda não aplicados.

## 6. Próximas etapas previstas no E1 (não executadas)

1. **A08-iso** (LIVE, 7 chamadas sobre o A06 selado da C1-v2 em P7, H3; validação
   original e V2 offline), com escopo, decisão, janela e autorização próprios.
2. **Q-v2 B1-r1**, cego à condição, sobre C0, C1-v2, as saídas distintas das variantes
   de P·r1 e o A08-iso, **antes da escolha**; B2 para pares não exatos.
3. **Seleção** (ordem P → P+V2 → P+V1 → P+V1+V2; primeira elegível que satisfaça H0 e
   C1–C3) e congelamento da configuração antes da r2.
4. **r2** (até 26 chamadas) e B1-r2; confirmação de estabilidade (seção 13).
