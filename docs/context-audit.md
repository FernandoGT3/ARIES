> Registro histórico da consolidação S1–S6, preservado abaixo. A evolução posterior de S7/S8 está em [development.md](development.md) e ADR-014/015/016: Foundation Python com persistência SQLite local e testes; agentes/pipeline e tecnologias-alvo continuam planejados. As afirmações de ausência de código abaixo referem-se ao momento desta auditoria.

# Auditoria do contexto

## Context Audit

Data de consolidação: **2026-09-28**. Esta é a base documental inicial solicitada para uso em repositório; não equivale a aprovação do orientador, homologação do Instituto ARIES ou evidência de protótipo executado.

### Consolidated Decisions

- O TCC é de Luiz Fernando de Cristo Moloni, UNIFESP, com orientação de Marcos Gonçalves Quiles (S1, capa).
- O objetivo é desenvolver e avaliar protótipo para monitorar notícias, publicações e fontes abertas sobre AMR, apoiando pesquisadores/gestores do Instituto ARIES sob One Health (S1, pp.2–5).
- O estado documentado do TCC I é conceitual/bibliográfico/metodológico, sem implementação, testes ou experimentos apresentados (S1, pp.6,11; S3).
- A arquitetura prevê camadas e onze agentes, incluindo normalização de entidades; orquestração, persistência, feedback e apresentação são partes conceituais (S1, pp.7–8).
- RAG/embeddings estão incorporados à visão conceitual; seus contratos, modelos e avaliação permanecem abertos (S1, pp.7–9).
- Fonte, trecho, entidades e critérios devem sustentar alertas; revisão humana continua necessária, especialmente para maior prioridade (S1, pp.10–11).
- A instrução atual estabelece documentação persistente para agentes e atualização no mesmo conjunto de mudanças; proíbe implementar apenas para preencher a estrutura (S2).

### Proposed Decisions

- Stack histórica candidata: LangChain/LangGraph ou CrewAI; Llama 3/equivalente; BioBERT/SciBERT; spaCy/scispaCy; Sentence Transformers/Transformers; MongoDB ou PostgreSQL; FAISS.
- Python, divisão proposta de módulos, contratos de dados/execuções, estados de processamento e práticas operacionais detalhadas são propostas desta consolidação, não escolhas finais do TCC.
- IDs e prioridades dos requisitos, matriz de rastreabilidade, modelo conceitual, protocolo detalhado de métricas e fases técnicas são organização nova explicitamente identificada.
- Entidades adicionais e eixos de evidência/estado sugeridos nos briefings permanecem propostas, sem ontologia aprovada.
- QLoRA, reranking, busca híbrida e infraestrutura distribuída não são requisitos de início.

### Open Questions

Vinte questões estão detalhadas em [open-questions.md](open-questions.md). As mais próximas da implementação são: fonte/recorte do piloto, linguagem e ambiente, persistência mínima, contratos de entrada/saída, modelo e corpus de avaliação. Priorização, política de revisão, normalização, acesso, retenção, deployment e canais precisam ser decididos antes dos incrementos que deles dependem.

**Nenhuma tecnologia de implementação foi marcada como Selected.**

### Missing Information

- Repositório, código, protótipo ou evidência de progresso técnico posterior ao relatório.
- Versão integral recuperável de todas as conversas; a busca de histórico fornece sínteses selecionadas.
- Apresentações Beamer, roteiros, relatórios/propostas anteriores, diagramas editáveis e pareceres explícitos do orientador.
- Artigos completos e verificação bibliográfica independente de todas as entradas do PDF.
- Corpus, rótulos, guia de anotação, especialistas confirmados, resultados e thresholds de aceitação.
- Endpoints/consultas concretos, credenciais, limites, frequências e termos de uso das fontes.
- Orçamento, hardware, cloud, papéis operacionais, licença do código e cronograma acadêmico atualizado.

O PDF de 13 páginas foi lido integralmente; Figura 1 (p.8) e cronograma (p.12) foram inspecionados visualmente. O prompt `Texto colado.txt` foi lido e não oferece decisões históricas independentes. As buscas e o inventário acessível não localizaram os demais artefatos citados. Esta limitação não prova que eles não existam no Projeto.

### Potential Inconsistencies

| Tema | Evidências divergentes ou ambíguas | Tratamento adotado |
|---|---|---|
| Instituto ARIES versus artigo ARIES | S1 usa a sigla para o instituto e cita trabalho homônimo de Wattamwar/Akwafuo | Separar identidades; não presumir vínculo, código compartilhado ou implementação do artigo. |
| ARIES versus AIRES | Uma conversa recuperada usa “AIRES” | Adotar ARIES conforme PDF e solicitação atual; não criar outro projeto. |
| Fonte “selecionada” versus integração pronta | S1 fala em seleção/priorização, mas declara ausência de desenvolvimento | Interpretar como seleção conceitual de candidatos; contratos e fontes finais do piloto abertos. |
| Relacional versus MongoDB/PostgreSQL | Figura 1 nomeia banco relacional; texto oferece duas alternativas | Registrar OQ-003/ADR-005; modelo conceitual independente de backend. |
| Fila de mensagens versus distribuição futura | Figura inclui fila; discussão p.11 deixa filas distribuídas para evolução | Manter coordenação lógica; não tornar broker obrigatório no piloto. |
| Ordem de validação/priorização | Exemplo do pedido coloca validação antes de prioridade; Figura 1 coloca prioridade antes da revisão final | Preservar Figura 1: prioridade candidata → validação → apresentação; verificações locais ao longo do fluxo. |
| RAG no diagrama versus sequência rígida | Layout mostra classificação/extração e depois um bloco LLM/RAG | Interpretar RAG como apoio às tarefas, não obrigação de classificar/extrair duas vezes em série. |
| Quantidade de agentes | Lista abreviada do pedido não destaca normalização | Incluir A07, explicitamente presente em S1 p.7/Figura 1. |
| Cronograma versus progresso | PDF planeja implementação jul–set e testes ago–out; não há prova de execução | Preservar como histórico, sem marcar entregas concluídas. |
| Meses de revisão bibliográfica | Síntese recuperada indica mar–abr; tabela do PDF marca abr–mai | Registrar tabela visual do PDF e divergência; aprovação da versão atual TBD. |
| Data do PDF | Capa de proposta em 17/06/2026, com seções de andamento; histórico cita ajustes posteriores | Usar data nominal, declarar revisão desconhecida; não presumir ordem exata das versões. |
| Bibliografia | GDELT citado no corpo sem ficha; BioCaster/Kaur & Butt/Zhou apenas lembrados | Manter TODOs; não inventar obras, anos ou DOI. |
| ProMED/CDC e datas | Ano de citação/acesso/publicação pode ser confundido | Preservar campos do PDF e marcar dados ausentes; não inferir última atualização atual. |
| Briefings recentes versus decisões | S4 contém propostas do assistente, não confirmação do usuário/orientador | Classificar como Proposed, mesmo sendo posteriores ao PDF. |

### Recommended Next Implementation Step

Executar futuramente **P1-01 — contrato do piloto e ambiente mínimo**: delimitar uma fonte inicial do grupo priorizado, recorte e condições de uso; decidir linguagem/ambiente e persistência mínima; formalizar documento/execução e uma fixture permitida. Só então implementar o primeiro coletor e pré-processamento com origem e idempotência verificáveis. O agente de classificação depende desses contratos e de rótulos/corpus de referência.

**Nenhuma dessas funcionalidades foi iniciada nesta entrega.**

### Documentation Quality Review

O pacote contém os documentos solicitados, documentos adicionais de origem/stack/auditoria e READMEs nas pastas reservadas. A revisão confere links internos, presença de seções, IDs e cobertura dos 37 requisitos na matriz, 18 fichas de fontes, 11 agentes, 13 ADRs e 20 questões abertas. Verificação técnica não substitui revisão científica/acadêmica nem valida APIs ou referências externas.

Sem fonte suficiente, a documentação registra TBD/TODO. Não há migrations, inferências executadas, métricas de desempenho obtidas, código de aplicação, containers ou notificações enviadas.
