# S45-E — Consumo contextual e comparação prospectiva

**CONTRACT PREPARED / VERIFIED OFFLINE; REAL RAG NOT EXECUTED.** O TCC I
(pp.7–9, arquitetura em camadas e agentes) prevê recuperação antes da análise;
S45 preserva essa intenção sem atribuir eficácia à busca lexical atual.

## Interface existente adotada

Reutilizar `s42_m.retrieval.Retriever.retrieve`, `s43_m.context.construct/verify`,
`ContextOptions` e `s43_m.agents.request/parse`. Não criar outro grafo, parser S12
ou índice. A05/A06/A08 são consumidores elegíveis S43; A09 não ganha integração
contextual automaticamente. S44 conserva `retrieval_consumed=false`.

| Informação | Campo/contrato existente |
| --- | --- |
| Índice | context_version/context_sha256 e context_base_sha256; quatro fragmentos autorais |
| Consulta | prepared_id, input_sha256 e query_sha256; título + corpo exatos |
| Estratégia | lexical-tf-l2-faiss-flat-ip-v1; TF normalizado, FAISS FlatIP |
| Ordenação | score decrescente e id crescente; top_k=3 |
| Contexto enviado | chunks integrais, id, fonte, texto, score, versão, direitos e hash |
| Limite | ContextOptions: até 3 chunks / 1200 caracteres por padrão; não truncar frase |
| Separação | untrusted_document versus retrieved_context; contexto não é EvidenceSpan documental |
| Proveniência | request.mode=SIMULATED, modelo/runtime observados nulos |
| Consumo | envelope efetivamente enviado + referências retornadas e validadas; não apenas retrieve |

Enabled sem retrieval válido falha `CONTEXT_UNAVAILABLE`; resultado vazio ou
orçamento que exclui todos os chunks gera contexto vazio explícito, sem inventar
referências. Disabled exige retrieval nulo. Hash ou documento divergente falha
fechada. Resposta não pode usar texto externo como citação do documento original.
Enviar contexto comprova disponibilidade, não prova influência causal do modelo;
referência declarada por modelo também precisa de avaliação de suporte.

S43 já possui envelope contextual próprio, distinto do protocolo GCP v2 sem RAG.
Não modificar retrospectivamente o prompt v2 para fingir comparabilidade. Uma
execução real contextual exigirá versão/adapter e plano próprios, mantendo os
contratos de saída e uma comparação prospectiva; S45 não implementa esse LIVE.

## Comparação controlada proposta

| Braço | Método | Estado |
| --- | --- | --- |
| A | baseline lexical canônica, sem LLM/RAG | Implementação existente; nova avaliação não executada |
| B | LLM sem contexto externo | S41 sintético LIVE histórico; avaliação comparativa pendente |
| C | Mesmo modelo com contexto efetivamente enviado | SIMULATED S43; LIVE pendente |

Congelar antes das predictions: corpus/snapshot/hash, grupos/splits, direitos,
guia, referências humanas, modelo/runtime, prompt de cada braço, parser,
parâmetros, orçamento, estratégia/índice e cutoff temporal. Entre B/C variar
somente o fator contextual e seu envelope necessário; registrar essa diferença,
ordem e limites. A não compartilha parâmetros de geração, mas recebe o mesmo
snapshot integral. Falhas e abstenções preservam denominadores do evaluator v2.

## Controle de vazamento antes de construir índice real

O futuro manifesto privado do índice deve listar IDs/versões/hashes de documentos,
chunks, grupos transitivos, datas de disponibilidade e direitos. Confrontar com o
manifesto de avaliação: nenhuma identidade, versão, corpo exato, componente ou
família conhecida de test poderá entrar no índice nem nos exemplos de prompt.
Labels, rationale e adjudicações nunca entram na recuperação. Falta de grupo ou
proveniência impede declarar independência. Curadoria humana trata eventos
relacionados não detectados deterministicamente; similaridade não confirma evento.

Calibração não vira teste. O índice autoral atual não tem corpus real nem labels,
e não demonstra que um futuro índice passará esses gates. A auditoria de vazamento
real e sua implementação sobre manifestos reais permanecem pré-requisitos antes
da avaliação. BioBERT/SciBERT continuam candidatos biomédicos, não substitutos
diretos de um gerador.

[Testes](../tests/test_s45_context.py) exercitam recuperação FAISS e montagem de
request reais com snapshots sintéticos, separação documental/contextual, contexto
ausente/desabilitado/vazio, hashes e identidade divergentes. Os testes S43 cobrem
consumo simulado, parser e controles negativos. Não há medidas científicas, ganho
RAG, embeddings semânticos ou garantia geral contra prompt injection.
