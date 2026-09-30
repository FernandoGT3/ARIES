# SYNTHETIC / ENGINEERING FIXTURES — P4-01

Nove exemplos inteiramente sintéticos, escritos para testar software. Não são
corpus científico, gold standard, amostra de PubMed/RSS ou anotação por especialista.
Tarefa relevance-task-v1; guia relevance-guide-v1; corpus synthetic-corpus-v1.
Nenhum annotator_id humano; todos os splits permanecem null.

- raw_documents.json: RawDocument v1 fictícios, URLs example.org e instantes fixos.
- prepared_documents.json: snapshots produzidos com preprocessing-v1 em CPython
  3.12.3 / UCD 15.0.0. Permanecem congelados para verificar referências/hash inclusive
  quando os testes rodam em outra versão patch. Não regenerar silenciosamente.
- corpus.json: LabeledExample com referência completa, expectativas sintéticas,
  offsets, rationale, provenance/status/versões e grupos de teste.

Casos: AMR temática com negação; AMR ambiental; notícia geral; One Health incerto;
corpo ausente; espanhol fora do vocabulário do baseline; descrição de resistência
sem keyword exata (falso negativo deliberado); menção metalinguística (falso positivo
deliberado); instrução maliciosa tratada como dado. Não adaptar as regras para
eliminar essas limitações artificialmente. Nenhum arquivo traz predições congeladas:
o teste do harness fornece resultados controlados e a CLI recebe predições explícitas.

O loader não depende da origem concreta dos exemplos. Datas fixas não representam
coleta/anotação humana real. [Guia e protocolo](../../../docs/classification-task-v1.md).
