# Estratégia de RAG

## Consumidores prospectivos S49

[S49](s49-generative-convergence-v1.md) separa contexto recuperado, incluído,
enviado, citado e validado. Embeddings reais locais S48 permanecem inalterados;
SIMULATED não registra envio ao endpoint nem retrieval_consumed=true. O executor
LIVE está integrado; a sessão v4 enviou dois chunks e registrou
`retrieval_consumed=true`, mas o modelo citou um par inexistente e a resposta foi
rejeitada. A correção prospectiva expõe a projeção canônica
`allowed_context_references` no envelope e antes do POST; o parser continua
exigindo subconjunto exato. Consumo como entrada não prova influência causal ou
benefício. Contexto não substitui evidência literal da fonte.

## Estado atual S48

[Contrato S48](s48-semantic-rag-v1.md), ADR-048: recuperação semântica real
implementada localmente com MiniLM ONNX e FAISS IndexFlatIP, índice privado separado
do lexical histórico. Três consultas autorais e controles demonstram consumo
textual determinístico pelos consumidores experimentais, sem geração LIVE.
Configuração S48: dimensão 384/L2, sentenças até 450 caracteres sem overlap,
query integral até 256 tokens, top_k até 3, contexto padrão 1.200 caracteres.
Os itens propostos abaixo continuam referentes ao desenho geral/produção e aos
estados anteriores; não revogam essa implementação restrita. Ainda faltam corpus
real autorizado, consumo generativo S49 e avaliação científica da recuperação.

## Papel e status

S1, pp.4,7–9, incorpora recuperação semântica/RAG à arquitetura conceitual. O texto prevê embeddings de documentos coletados e consulta a contexto antes de tarefas de análise. No fechamento S8 não havia índice implementado; FAISS era TARGET-PROTOTYPE e LangChain TARGET-CANDIDATE quando útil. **S42-M implementa recuperação lexical FAISS sobre quatro fragmentos autorais**, conforme [contrato](functional-multiagent-graph-v1.md). Não indexa corpus real, não usa modelo de embeddings nem injeta contexto na baseline. Geração aumentada, recuperação semântica profunda e backend de produção continuam futuros/OPEN.

RAG é pertinente quando o documento isolado não fornece contexto suficiente e existe material externo autorizado, relevante e rastreável. Extração literal e classificação simples podem funcionar sem recuperação. Contexto não pode ser usado para atribuir ao documento fatos que ele não contém. Recuperar texto relevante não elimina alucinação.

## Base de conhecimento candidata

- Documentos científicos e oficiais selecionados, com tipo, data, versão e condições de uso.
- Documentos coletados pertinentes, preservando origem, status editorial e duplicação.
- Vocabulários/guias de domínio aprovados para normalização, caso sejam selecionados.

Não indexar indiscriminadamente todo conteúdo como referência validada. Notícias e preprints mantêm seu status. Saídas geradas pelo próprio modelo não se tornam evidência primária. Correções e documentos removidos precisam refletir-se na recuperação. Curadoria e retenção: OQ-005/OQ-021.

## Fluxo proposto

| Passo | Contrato conceitual | Decisão pendente |
|---|---|---|
| Elegibilidade | Confirmar acesso/uso, tipo, qualidade e versão do documento | Critérios de entrada no corpus |
| Chunking | Dividir por unidades legíveis, manter documento e localização do trecho | Tamanho, sobreposição e estratégia por formato |
| Embeddings | Registrar modelo, versão, dimensão e transformação | Modelo e idiomas |
| Indexação | Associar vetor ao chunk e seus metadados | FAISS TARGET-PROTOTYPE; modelo/atualização e backend de produção OPEN |
| Recuperação | Buscar contexto segundo tarefa e filtros | Consulta, quantidade e corte TBD |
| Reranking | Reordenar candidatos se houver benefício mensurável | Alternativa futura; nenhum reranker selecionado |
| Montagem do contexto | Incluir trechos identificados, limites e instruções de uso | Orçamento de contexto e formato |
| Geração/análise | Responder com suporte ou abster-se | Modelo/prompt e contrato da tarefa |
| Verificação | Conferir existência e suporte de citações | Rubrica e processo humano |

## Chunking e metadados

Proposta: preservar títulos/seções e contexto de tabelas quando necessário; evitar cortar qualificadores e números de sua unidade/população. Cada chunk deve referenciar documento, versão, posição/página quando conhecida, idioma, origem, data/intervalo aplicável, tipo de publicação e condições de uso. Não inventar coordenadas em conteúdo que não as fornece.

O identificador de chunk deve mudar quando seu conteúdo/versão mudar. Alteração de modelo de embedding requer estratégia de reindexação; vetores incompatíveis não devem ser misturados silenciosamente.

## Recuperação e filtros

Filtros candidatos: data disponível até a consulta, idioma, tipo de fonte, dimensão One Health, documento/versão elegível e permissões. Filtro excessivo pode reduzir recall; o efeito deve ser medido. Busca híbrida é alternativa discutida como evolução, não requisito implementado.

Para avaliação retrospectiva de detecção, não recuperar documentos publicados depois do instante que está sendo simulado. Deduplicar republicações para não amplificar artificialmente uma evidência. Sem resultado relevante, declarar contexto insuficiente; não gerar referências de memória.

## Citações e rastreabilidade

Registrar consulta, filtros, candidatos recuperados, ranking/score quando disponível, chunks efetivamente enviados e resposta analisada. Citação válida exige que o chunk exista e sustente a afirmação; referência existente mas irrelevante continua sendo erro. URLs públicas de origem e identificadores internos atendem papéis diferentes.

No S49 corrigido, a prova por `spawn` permanece SIMULATED: chunks recuperados e
incluídos são reabertos, mas `sent_to_endpoint=[]` e `retrieval_consumed=false`.
Isso comprova integração e lifecycle, não transmissão real, influência causal ou
benefício do RAG. A tentativa v3 incluiu contexto em A05, sem envio confirmado.

## Avaliação e próximos passos

Comparar sem RAG versus com RAG no mesmo conjunto e tarefa; medir relevância/cobertura da recuperação, suporte das afirmações, factualidade, custo e latência. Reranking só entra se resolver falha observada. Ver RR-006, [10-evaluation.md](10-evaluation.md) e ADR-006. Parâmetros numéricos permanecem TBD.

## Boundaries do alvo (S8)

Documento ARIES → chunking → EmbeddingProvider → VectorStore → retrieval/contexto
→ LLM → resultado com suporte. VectorStore terá adapter FAISS no protótipo;
LangChain poderá integrar etapas quando validado e útil. São fronteiras conceituais,
sem interfaces vazias em Python. PostgreSQL TARGET armazena documentos/metadados e
histórico; FAISS não o substitui. P7-01a/b/c organiza essa evolução sem renumerar IDs
históricos. Nenhum embedding, índice vetorial ou RAG existe em P1-01.

## Complemento S43-M — integração contextual offline

S43-M acrescenta construção e consumo contextual à busca lexical S42:
orçamento por caracteres, fragmentos integrais, direitos, fontes e hashes.
O contexto chega aos três agentes simulados; controle negativo envia lista
vazia. Não demonstra embeddings semânticos nem ganho científico.
[Contrato e limites](contextual-multiagent-offline-v1.md).
