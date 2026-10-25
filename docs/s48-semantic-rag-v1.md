# S48 — Recuperação semântica e consumo contextual offline

## Escopo e estado

**PUBLISHED / CI VERIFIED — REAL LOCAL EMBEDDINGS / SIMULATED CONSUMERS.**
S48 especializa a recuperação no grafo existente; não executa modelo generativo,
cloud, corpus científico, feedback humano ou avaliação. A aceitação é de engenharia.
A demonstração usa somente textos autorais novos. Guia NOT FROZEN, calibração humana
pendente, Protocolo A metodologicamente autorizado mas não executado, B condicional.
A09 experimental encaminha para revisão, sem score e com `alert_authorized=false`.

O fechamento local foi produzido sobre a baseline auditada
`e24663dfd0c94cba3b5c6ba04f4532f456072732`, com árvore e índice inicialmente
limpos. A publicação posterior foi confirmada no commit
`1a339819383fab8bb90aa1146a2faec5859112ae`: o
[Quality 40048511800](https://github.com/FernandoGT3/ARIES/actions/runs/40048511800),
acionado por `push` em `main`, terminou `completed/success`, com jobs `quality` e
`frontend` aprovados. Essa evidência de engenharia não altera os limites científicos
abaixo. Não foi encontrado o PDF original do TCC I no repositório; a ligação
conceitual usa [fontes documentadas](00-context-sources.md), especialmente S1 pp.7–9.

## Matriz de reutilização

| Capacidade           | Existente / reutilizado                            | Lacuna S48 e risco tratado                                   |
| -------------------- | -------------------------------------------------- | ------------------------------------------------------------ |
| Admissão e direitos  | S47 admission; RightsRecord S15                    | Grant explícito S48; acesso público não concede direitos     |
| Preparação A04       | S11 e snapshot preparado S47                       | Uma preparação, lineage reaberto sem preparar novamente      |
| Chunking             | Sentenças S33                                      | Tail preservado, campos/offsets Unicode e limite explícito   |
| Embeddings           | Nenhum encoder adequado/weights local na auditoria | ONNX MiniLM fixado; CPU, hash e licença verificados          |
| FAISS                | Tecnologia de S42, numpy já instalado              | IndexFlatIP semântico próprio; índice lexical preservado     |
| Contexto A05/A06/A08 | request/parse e executor SIMULATED S43             | Instrumentação de acesso ao texto; não alega compreensão LLM |
| LangGraph            | build S42, hooks S43/S44                           | Overrides prospectivos; mesma topologia e rotas S44          |
| A07/A09              | Normalização e encaminhamento S47                  | A07 opcional; prioridade experimental sem score              |
| Persistência         | Storage S39, logical S43, identidade S47           | Envelope S48 exclusivo e privado; reabertura independente    |
| Consulta             | Padrão CLI S47                                     | inspect com direitos vigentes; audit sanitizado sem texto    |

Nenhum arquivo de implementação S11–S47 foi alterado. Não há segundo StateGraph,
classificador baseline, parser de evidências, servidor, banco ou serviço distribuído.
[ADR-048](15-decisions.md#adr-048--embeddings-locais-e-envelope-semântico-s48)
registra a decisão prospectiva, preservando ADR-045/046 e os recibos anteriores.

## Modelo e dependências

Modelo **sentence-transformers/all-MiniLM-L6-v2**, mantido por Sentence Transformers,
revisão `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, licença Apache-2.0 conforme
[model card fixado](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/README.md).
Escolhido por ser encoder de sentenças leve, compatível com CPU, inglês e busca
por produto interno normalizado. A aquisição autorizada verificou a identidade do
artefato ONNX oficial: 90.405.214 bytes, SHA-256
`6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452`.
Pesos, metadata e recibo de aquisição permanecem privados e ignorados.

| Alternativa               | Avaliação e decisão                                                              |
| ------------------------- | -------------------------------------------------------------------------------- |
| MiniLM L6 v2              | Encoder de sentenças disponível oficialmente em ONNX; selecionado                |
| MiniLM multilíngue        | Interesse futuro PT/EN; não instalado nem avaliado neste incremento              |
| BioBERT/SciBERT           | Pré-treino biomédico não basta para contrato de sentence embedding; não adotados |
| GPT-2/GPT-Neo locais      | Artefatos históricos encontrados não substituem encoder de recuperação           |
| Representação lexical S42 | Preservada para seu uso histórico; não serve de evidência AC01/02                |

Não se afirma adequação científica ao domínio biomédico nem desempenho em português.
Unicode é preservado nos contratos; competência multilíngue não foi validada.
O ambiente auditado tinha aproximadamente 14 GiB RAM (5,2 GiB disponíveis) e
37 GiB livres. Recursos efetivamente observados constam no registro de demonstração.

`requirements-s48.txt` fixa onnxruntime 1.31.0 e tokenizers 0.23.3 e suas dependências;
reutiliza numpy 2.5.4, faiss-cpu 1.15.1 e LangGraph 1.2.16 de S42. Evita PyTorch,
Transformers e instalação completa de sentence-transformers para essa execução.
Dependências de desenvolvimento incluem S48; runtime stdlib do núcleo é preservado.

O ONNX oficial exporta estados por token. S48 reproduz os módulos declarados pelo
modelo: média ponderada pela attention mask, seguida de L2. Não é pooling treinado
ou inventado para BioBERT. A [documentação oficial ONNX](https://www.sbert.net/docs/sentence_transformer/usage/efficiency.html)
explica a necessidade do pooling/normalização ao consumir diretamente esse export.
Tokenizer local uncased, sem prefixo, sem padding em batch unitário; documentos e
consultas usam o mesmo encoder. CPUExecutionProvider, duas threads intra-op, uma
inter-op; dimensão 384, float32. Limite 256 tokens incluindo especiais; texto vazio
ou acima do limite é rejeitado, nunca truncado silenciosamente. Telemetria ORT é
desativada antes da sessão. Não há Hub, download ou código remoto no runtime.

## Documentos, direitos e chunking

`governance.grant` exige admissão S47 válida mais finalidade prospectiva
`S48_LOCAL_EMBEDDING_RETRIEVAL_CONTEXT_DISPLAY` e autorização específica.
O grant S48 não amplia direitos de corpora anteriores. RightsRecord precisa permitir
armazenamento/exibição internos, vincular hash do RawDocument e possuir evidência;
validade temporal e revogação são verificadas. `snapshot` valida antes de S11.
Indexação valida fontes antes/depois de vetorização; execução valida consulta/fontes;
consumidores revalidam antes de encaminhar contexto; reabertura valida para exibir.
A revogação é informação fornecida pelo chamador (`revoked`), não consulta automática
a uma autoridade externa. Uma revogação conhecida bloqueia o bundle integralmente.

`s48-sentence-spans-v1`: título e corpo preparados, sentenças S33 com complemento do
sufixo não pontuado; zero overlap, até 450 caracteres por fragmento. Sentença longa
é rejeitada, não cortada no meio. Limites adicionais: 12 fontes / 64 chunks por
índice. O texto preparado não muda. Cada chunk registra documento/prepared, fonte, grant/direitos, campo, offsets
Unicode semiabertos, texto literal e SHA-256; a versão original é reaberta pelo
snapshot-fonte vinculado;
`chunk_id` incorpora a identidade integral. Não equivale a segmentação científica
universal: abreviações e escopo de negação entre sentenças exigem avaliação futura.

## Índice e recuperação

O manifesto privado guarda fontes, chunks ordenados por identidade, vetores,
modelo/configuração e `index_sha256`. Vetores exigem dimensão, finitude e norma L2.
FAISS IndexFlatIP realiza busca exata em memória, com top_k inteiro de 0 a 3.
Ranking: score arredondado a seis casas descendente e chunk_id ascendente nos
empates. Não há reranker ou corte científico de score. Índice vazio retorna lista
vazia explicitamente. Query é título+corpo integral preparado; limite do tokenizer
é aplicado também à query, sem substituí-la por resumo.

Hits preservam document_id, prepared_id, chunk_id, source, rights_reference,
model_id, versão do índice, rank, score, content_sha256 e texto autorizado.
A identidade da consulta é vinculada no resultado de recuperação. Índices/modelos,
dimensões, direitos, offsets e hashes incompatíveis falham fechados.
Similaridade não representa probabilidade, confiança clínica ou relevância científica.

Persistem-se vetores JSON e metadados verificáveis; não se deserializa índice FAISS
binário ou pickle de origem não confiável. Reabertura verifica o ranking por produtos
internos numpy dos vetores persistidos, sem FAISS e sem recalcular embeddings.
Tolerância de score é 2e-6; hashes e identidade não possuem tolerância. Repetição no
ambiente fixado exige hash lógico igual; outro runtime requer novo envelope, sem
reescrever o anterior. Hashes detectam corrupção, não constituem assinatura contra
um administrador capaz de substituir todos os artefatos e suas referências.

## Mesmo grafo e consumo contextual

Fluxo real: A04 → retrieval → A05 → A06 → A07 opcional → A08 → A09 → validação.
A topologia é `s42_m.graph.build` com overrides. Relevante segue; irrelevante e
abstenção param distintamente conforme S44, dependentes SKIPPED. Falhas param como
STOP_FAILURE/FAILED; falha opcional A07 mantém resultados anteriores e PARTIAL.
A09 usa encaminhamento S47, NEEDS_HUMAN_REVIEW, score null e sem alerta autorizado.

Mensagens e parsers são S43: sistema, documento, contexto e upstream separados em
estrutura LangChain. Evidências S12/S32/S33 permanecem literais do documento;
contexto complementar não pode virar span original. Identidades experimentais
S43 não são renomeadas como baseline. Apenas transporte SIMULATED é admitido.

| Evento    | Evidência persistida                                                                | Limite da afirmação                                    |
| --------- | ----------------------------------------------------------------------------------- | ------------------------------------------------------ |
| retrieved | Hits FAISS, scores, query e índice                                                  | Recuperação vetorial real                              |
| included  | Chunks selecionados na mensagem, orçamento                                          | Conteúdo encaminhado integralmente                     |
| consumed  | InstrumentedConsumer lê a mensagem; hashes, caracteres e qualificadores processados | Acesso/processamento determinístico de texto           |
| cited     | context_references da saída, validadas contra included                              | Referência sintética, não sustentação factual avaliada |

Consumidor registra efeito determinístico do texto efetivamente acessado, incluindo
contagem de qualificadores (no/not/may/possible/suspected), sem alterar labels para
simular benefício de RAG. Repetir IDs em uma resposta não é usado como única prova
de consumo. Mensagem sem contexto produz zero caracteres e efeito distinto.
Consumo offline não comprova interpretação semântica por modelo generativo.

Orçamento padrão: três chunks / 1.200 caracteres, máximo configurável 4.000.
Trechos que não cabem são omitidos integralmente, nunca truncados. Contexto vazio
é distinto de falha de recuperação. Falha não provoca fallback lexical silencioso.
Conteúdo de documentos/contexto é dado não confiável, sem ferramentas/executores
associados. Testes de injeção demonstram separação de mensagens e rejeição de spans
fabricados; não atestam resistência de uma LLM real a ataques.

## Persistência, reabertura e segurança

Identidades de conteúdo usam o fingerprint SHA-256 da representação JSON canônica
existente no projeto; hashes físicos de arquivos/modelos usam os bytes do arquivo.
Os dois tipos não são intercambiáveis.

Cada execução privada possui `plan.json`, `index.json`, `result.json`, `receipt.json`,
envelopes SHA-256, referências cruzadas, software/dependências, métodos, respostas,
estados, duração e hash lógico. Storage S39 exige diretório sob data/, sem symlinks,
criação exclusiva, 0700/0600 e arquivos de até 1 MiB na leitura. Limite destinado
à demonstração pequena, não armazenamento de corpora. Outputs existentes são
reabertos se plano idêntico; conflito/incompletude falham sem novo processamento.
Concorrência local reivindica diretório uma vez; não é exactly-once distribuído.

`inspect` revalida direitos e contratos; `audit` permite apenas identidade/hashes,
status e disponibilidade de acesso quando expirado/revogado, sem texto ou resultados.
Ambos exigem software correspondente. Datas/durações de execução e pasta não mudam
o hash lógico; identidade do snapshot e plano permanece parte dele. Sem autorização,
não se reprocessa para atualizar fingerprints de históricos.

A segunda abertura da demo ocorre em processo independente, com preparação,
Encoder, FAISS, grafo, retriever e consumidor substituídos por sentinelas que falham
se chamados. Compara resultado e hashes físicos antes/depois. Não há rede no teste.
Sem dados reais, 60 candidatos, oito documentos funcionais, chaves ou recibos no Git.

## Reprodução local

Ambiente Python 3.12, dependências instaladas conforme requirements-dev.txt. Pesos
não fazem parte da instalação. Provisionar separadamente, após verificar direitos
e permissão de aquisição, os sete arquivos enumerados em
`extensions/s48/embedding.py:ARTIFACTS`, a partir do caminho oficial:

```text
https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/<arquivo>
```

Preservar subpastas `onnx/` e `1_Pooling/` em um diretório privado sob data/;
conferir todos os hashes ARTIFACTS antes de uso. Manter model card, licença e recibo
de aquisição privados. Não usar revisão main mutável, trust_remote_code ou download
implícito. O Encoder rejeita artefato diferente antes de carregar a sessão.

```sh
export PYTHONPATH=src:extensions:experimental
.venv/bin/python -m s48.demo data/s48-demo-new --model-directory data/s48-model-minilm-1110a243
.venv/bin/python -m s48 inspect data/s48-demo-new/context-0
.venv/bin/python -m s48 audit data/s48-demo-new/context-0 --revoked
ARIES_S48_MODEL=data/s48-model-minilm-1110a243 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/test_s48.py
```

A demo cria três fontes e três consultas autorais com paráfrases, One Health e
negação. Para cada snapshot: A baseline S44 sem consumo; B semântico contextual;
C contexto vazio; D recuperação indisponível; repetição B. São três controles A e
12 bundles S48, sem geração. Direitos autorais de engenharia são registrados para
esses textos novos; não equivalem a autorização sobre material de terceiros.
Teste real é opt-in para CI offline não adquirir pesos. A demonstração e o teste
real executados localmente são a evidência AC01/02, não os vetores sintéticos usados
em testes de falhas. Resultados/recursos finais em [development](development.md#s48--recuperação-semântica-e-consumo-offline).

## Aceitação e limites

| Critério | Evidência verificável                                               | Estado         |
| -------- | ------------------------------------------------------------------- | -------------- |
| AC01     | Encoder ONNX fixado, execução real e testes opt-in                  | PASS local     |
| AC02     | Vetores 384 reais, FAISS, paráfrase/controle e repetição            | PASS local     |
| AC03     | Chunks rederivados, offsets Unicode, direitos/hashes                | PASS local     |
| AC04     | build S42 e regressões S42/S43/S44/S47                              | PASS local     |
| AC05     | Mensagens + acesso textual + efeito + referências; controles vazios | PASS local     |
| AC06     | Sem editar implementações históricas; baseline no mesmo snapshot    | PASS local     |
| AC07     | RightsRecord + grant S48, validade/revogação, gates negativos       | PASS local     |
| AC08     | Envelopes, hashes e outro processo com sentinelas                   | PASS local     |
| AC09     | Três consultas autorais, condições A/B/C/D e repetição              | PASS local     |
| AC10     | Suíte e checks registrados em development                           | PASS local     |
| AC11     | Diff sem pesos, recibos, bancos, segredos ou corpus                 | PASS local     |
| AC12     | Gates científicos e humanos preservados                             | PASS no escopo |

Sem corpus real autorizado, avaliação de recuperação, compreensão generativa,
resistência geral a injection, benefício científico de contexto ou desempenho em
português demonstrados. S49 deverá conectar executor generativo autorizado ao mesmo
grafo com este contexto; S50 portal/feedback autenticado; S51 Protocolo A com
referência/direitos/governança. Demonstração futura com documentos reais autorizados
continua marco explícito do TCC II. Não executados neste incremento.
