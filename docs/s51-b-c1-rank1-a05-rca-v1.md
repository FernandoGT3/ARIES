# S51-B C1 — RCA offline do A05 `INVALID_RESPONSE` no rank 1

Estado: `DEFECT_DEMONSTRATED_OFFLINE / CAUSAL_LINK_PROBABLE_NOT_PROVEN /
C1_V1_HALTED_AFTER_RANK1`. A correção A foi adotada como condição revisada C1-v2:
ver [revisão do protocolo](s51-b-c1-c1v2-protocol-revision-v1.md). Investigação de 11/11/2026, somente offline:
nenhuma VM, túnel, inferência, nova sessão ou edição de artefatos. Os 56 artefatos
da sessão `s51-c1-rank1-20261111T1830Z-real` foram conferidos por hash antes e
depois e permanecem idênticos.

## Fatos da sessão

Rank 1 `s51v2-sci-014`: A05 `INVALID_RESPONSE` com
`classification: campos ausentes/desconhecidos`; A06/A08 `SKIPPED`; uma chamada,
1.890 tokens de entrada e 240 de saída (`usage`), 84,5 s; checkpoint e recibos
selados; sessão `TERMINATED`; lote `RESUMABLE`. A resposta bruta não é persistida
por desenho e não foi recuperada.

## Cadeia e origem do erro

`s49.protocol.request` → `s43_m.agents.request` (system = `SYSTEM_PROMPT` do
S37-v2 + `CONTEXT_INSTRUCTION` + `REFERENCE_INSTRUCTION` do S49) →
`http_payload` → worker S49 → `s37_gcp.protocol.completion` → runner
`verify_generation` → `s49.protocol.parse` → `s43_m.agents.parse` →
`s37_gcp_v2.protocol.parse_final`.

A mensagem vem de `object_fields()` (`src/aries/classification/contracts.py`), um
validador genérico de conjunto de chaves. Na cadeia do A05:

- `completion()` concluiu: `finish_reason == "stop"` e conteúdo não vazio (do
  contrário o estado seria `OPERATIONAL_ERROR`);
- o conteúdo era JSON válido (do contrário, `INVALID_JSON_RESPONSE`);
- `parse_final` (v1 e v2) converte toda falha em `InferenceError`, que o S43
  traduz para `CLASSIFICATION_RESPONSE_REJECTED`;
- o único ponto que produz exatamente a mensagem observada é
  `object_fields(decoded, {"result", "context_references"})` no S43.

**Conclusão demonstrada:** o modelo devolveu JSON válido cujo objeto de nível
superior não tinha exatamente as chaves `result` e `context_references`.

## Defeito de protocolo demonstrado

O payload reconstruído a partir do código congelado tem o mesmo SHA-256 do enviado
(`77a32292…`). Seu system prompt (5.100 caracteres) contém duas instruções de
formato incompatíveis:

1. na posição 1.061: "Return ONLY one final JSON object with exactly these six
   keys … No other keys", seguida de **três exemplos completos com saída direta de
   seis chaves**;
2. na posição 4.525: "Wrap the answer as {"result": <task JSON>,
   "context_references": [...]}".

O parser do protocolo aceita apenas a forma 2. Os três exemplos canônicos do
próprio prompt são aceitos pelo parser S37-v2, mas **rejeitados pelo parser
S49/S43 com exatamente o erro observado**, e aceitos quando envolvidos no envelope.

| Resposta sintética | Resultado |
| --- | --- |
| JSON direto de seis chaves | `classification: campos ausentes/desconhecidos` |
| `{"result": …, "context_references": []}` | aceito |
| envelope sem `context_references` | `classification: campos ausentes/desconhecidos` |
| envelope com chave extra | `classification: campos ausentes/desconhecidos` |
| envelope com resultado interno inválido | `CLASSIFICATION_RESPONSE_REJECTED` |
| texto não JSON | `INVALID_JSON_RESPONSE` |

A contradição existe também nas sessões S49/P0-B2 anteriores, em que o A05 LIVE
usou o envelope com contexto recuperado não vazio. A C1 é a primeira sessão sem
RAG (`chunks: []`, `allowed_context_references: []`).

A06 e A08 não têm a contradição forte: não há "Return ONLY"/"exactly these" nem
exemplos completos sem envelope; o A06 contém um fragmento de exemplo
(`{"mentions":[],"events":[]}`) fora do envelope, ambiguidade menor.

## Hipóteses remanescentes

- **Provável, não comprovada:** a resposta seguiu a forma direta de seis chaves
  (instrução explícita e três exemplos).
- Também compatíveis com o erro: envelope sem `context_references` ou com chave
  extra.
- Os 240 tokens de saída incluem raciocínio e conteúdo; o envelope acrescenta só
  10 tokens a uma resposta curta (135 → 145, contagem exata). Eles provam uma
  resposta completa, não o formato.
- Não há evidência sobre o conteúdo da classificação; nada se conclui sobre
  relevância do documento.

## Correção mínima proposta no RCA (histórico)

> Registro do momento do diagnóstico. A alternativa A foi depois aprovada e
> implementada como C1-v2; o estado vigente está na
> [revisão do protocolo](s51-b-c1-c1v2-protocol-revision-v1.md). A implementação
> manteve S37, S43 e S49 inalterados, mas ampliou o fingerprint do produtor.

Qualquer correção altera o prompt efetivo do A05 e, portanto, a **condição
experimental**: é uma nova versão (C1-v2), não um conserto silencioso. Ela deve
ficar no pacote C1 (via o parâmetro `request_builder`/`response_parser` já
existente do runner), sem alterar S37, S43 ou S49, cujas identidades sustentam
recibos históricos.

- **A (recomendada):** na C1, sem RAG, o A05 usa o protocolo S37-v2 direto
  (prompt `s37-relevance-prompt-v2` e `parse_final`), já validado LIVE no piloto
  S41 (3/3), com `context_references = []` registrado pelo runner. Nenhum texto
  de prompt novo é criado. A06/A08 permanecem no envelope S49, como nas sessões
  LIVE anteriores bem-sucedidas.
- **B:** manter o envelope e tornar coerente o prompt do A05 (instrução única e
  exemplos envolvidos no envelope). Exige texto de prompt novo.

O parser não é afrouxado em nenhuma das duas.

Regressões: (1) para cada agente, cada exemplo embutido no prompt deve ser aceito
pelo parser do mesmo protocolo; (2) o prompt composto não pode conter diretivas de
formato concorrentes; (3) a cadeia completa do driver com resposta no formato
ensinado. Impacto: novo `runner_implementation()`, novo vínculo de software do
dossiê, nova contagem exata do A05 (o prompt muda) e nova versão de condição.

## Consequências científicas e recomendação

- O resultado C1-v1 do rank 1 permanece imutável e deve ser relatado como achado
  de conformidade técnica, não como classificação.
- Continuar a C1-v1 no rank 2 provavelmente repetiria a falha e consumiria o A05
  de documentos sem gerar resultado utilizável.
- Recomendação: **encerrar a C1-v1 após o rank 1** e pré-registrar uma C1-v2 com a
  correção A, executada como lote próprio desde o rank 1, com novo ledger e novas
  autorizações. A sessão C1-v1 é relatada como piloto com defeito de protocolo.
  Misturar versões no mesmo lote não é recomendado.
- Essa escolha era decisão do responsável; no momento do RCA nenhuma alteração havia
  sido feita no produtor. A C1-v2 foi implementada depois, com produtor próprio.
