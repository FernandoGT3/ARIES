# Stack tecnológica

Fonte principal: S1, pp.7–11. **Não há tecnologia de implementação Selected.** O termo “priorizado” no texto acadêmico expressa recomendação conceitual, não configuração ou dependência instalada. Versões, licenças de modelos, custos e compatibilidade devem ser verificados na seleção; este documento não faz recomendação baseada em ranking atual de produtos.

| Categoria | Tecnologia | Status | Justificativa / origem |
|---|---|---|---|
| Linguagem | Python | Candidate | Proposta desta consolidação para integrar o ecossistema de PLN estudado; não consta como escolha explícita em S1. |
| API de aplicação | TBD | Open | TCC não escolhe framework nem define contrato HTTP. |
| APIs externas | PubMed API / E-utilities; Europe PMC; NewsAPI | Candidate | Priorizadas em S1; acessos reais e condições por confirmar. |
| Coleta por feed | RSS | Candidate | Priorizado em S1; feeds concretos TBD. |
| Scraping | Scraping controlado | Candidate | S1 permite quando necessário; biblioteca final não definida. |
| Bibliotecas de scraping | Scrapy, BeautifulSoup, Selenium | Candidate | Histórico resumido/exemplos da discussão; não seleção final documentada no PDF. |
| Database | MongoDB ou PostgreSQL | Open | S1, p.8, mantém alternativas; Figura 1 mostra relacional. Não escolher ambos por inferência. |
| Document storage | Backend de documentos/arquivos TBD | Open | Requer preservar conteúdo e versões; não há object store selecionado. |
| Vector Store | FAISS | Candidate | S1 prioriza busca vetorial mínima. Biblioteca de índice, não substituto do banco de metadados. |
| Vector Database de produção | TBD | Open | Discussão p.11 trata como evolução. Nenhum produto especificado. |
| LLM | Llama 3 ou equivalente | Candidate | Opção de S1 para classificação, extração e sumarização; variante e hospedagem abertas. |
| Encoder biomédico/científico | BioBERT ou SciBERT | Candidate | S1 para apoio à extração; requer avaliar tarefa/modelo/cabeça de inferência apropriados. |
| PLN | spaCy / scispaCy | Candidate | S1 para processamento linguístico; cobertura de idiomas deve ser verificada. |
| Embeddings | Sentence Transformers | Candidate | S1; modelo, dimensão e normalização ainda abertos. |
| Integração de modelos | Hugging Face Transformers | Candidate | S1; biblioteca, não escolha de modelo por si só. |
| Orchestration de agentes | LangChain/LangGraph ou CrewAI | Candidate | S1 considera alternativas; LangChain/LangGraph não precisam ser tratados como produtos mutuamente exclusivos. |
| Scheduler | TBD | Open | Responsabilidade conceitual definida; mecanismo de agendamento não escolhido. |
| Queue / workers | TBD | Open | Fila no diagrama; distribuição adiada no texto. Não há broker obrigatório no piloto. |
| Dashboard | Streamlit ou Grafana | Candidate | Sugestões recuperadas em S3, ausentes como seleção em S1. Requisitos de interação ainda TBD. |
| Cloud | TBD | Open | Nenhum provedor escolhido para o TCC. |
| Containers | TBD | Open | Possibilidade operacional proposta; Docker não é decisão histórica confirmada. |
| Testes, lint e CI | TBD | Open | Devem ser definidos no ambiente mínimo, compatíveis com a linguagem escolhida. |
| Fine-tuning | QLoRA | Candidate / Future | Citada como possibilidade no contexto e em S2; sem estudo experimental, dataset ou aprovação em S1. |

## Como formalizar uma escolha

Registrar tarefa/volume alvo, idioma, licença, custo estimado, requisitos de hardware/privacidade, alternativas comparadas, resultado de experimento quando existir e responsável pela decisão. Atualizar o ADR correspondente, dependências, configuração e roadmap. Não selecionar um componente para solucionar uma necessidade ainda não demonstrada.
