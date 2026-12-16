# Protótipo ARIES

**Sistema baseado em agentes e LLMs para monitoramento de informações abertas sobre resistência antimicrobiana**

Trabalho de Conclusão de Curso de **Luiz Fernando de Cristo Moloni**, orientado pelo
**Prof. Dr. Marcos Gonçalves Quiles**.
Instituto de Ciência e Tecnologia, Universidade Federal de São Paulo (UNIFESP), 2026.

[Resumo](#resumo) · [Arquitetura](#arquitetura) · [Avaliação](#avaliação-experimental) ·
[Limitações](#limitações) · [Instalação e uso](#instalação-e-uso) ·
[Dados e reprodutibilidade](#dados-e-reprodutibilidade) · [Como citar](#como-citar) ·
[Licença](#licença)

> **Protótipo de pesquisa.** O sistema apoia a triagem de documentos. Ele não emite alertas
> validados, não estima risco epidemiológico e não substitui a revisão por especialistas.

## Resumo

O monitoramento de informações abertas sobre resistência antimicrobiana exige selecionar
documentos heterogêneos e preservar as evidências que permitem conferir seu conteúdo. Este
repositório reúne o código, os testes e a documentação de um protótipo que coleta, prepara,
classifica, extrai, resume e apresenta esses documentos, por meio de funções especializadas
que operam por regras ou com um modelo de linguagem de pesos abertos, o gpt-oss-20b.

O trabalho foi desenvolvido no contexto do Instituto Paulista de Resistência aos
Antimicrobianos (ARIES), centro de pesquisa apoiado pela FAPESP e sediado na UNIFESP, e
adota a abordagem de Saúde Única. A questão que o orienta é:

> Em que medida um protótipo com funções especializadas, contratos e execução rastreável
> consegue processar fontes abertas sobre resistência antimicrobiana, e quais limites de
> conformidade e conteúdo surgem na comparação entre procedimentos determinísticos e um
> modelo de linguagem nas condições investigadas?

O estudo mostrou que o processamento rastreável é tecnicamente viável nos caminhos
demonstrados. Mostrou também que uma resposta aceita pelas regras de validação pode estar
vazia ou deixar de fora a informação central do documento. Funcionamento, conformidade e
qualidade de conteúdo precisam, portanto, ser avaliados separadamente.

<details>
<summary><strong>Abstract (English)</strong></summary>

This repository contains the source code, tests and documentation of a research prototype
that supports the triage of open-source documents on antimicrobial resistance. Specialized
functions collect, prepare, classify, extract, summarize and present documents, using either
deterministic rules or an open-weight language model (gpt-oss-20b), under explicit contracts
and provenance records. An exploratory evaluation on 23 English-language documents found
agreement between the two approaches in 16 of 17 binary relevance decisions, which is not
accuracy against a gold standard. It also found substantial limits in the generative
extraction: six of the seven accepted outputs were empty. Refinements improved some
indicators, but none of the four variants met all predefined criteria. The prototype does not
issue validated alerts and has not been evaluated by domain experts. This is an undergraduate
thesis project at the Federal University of São Paulo (UNIFESP), Brazil.

</details>

## Arquitetura

A figura resume o encadeamento das funções. Cada etapa recebe e devolve dados segundo um
contrato que define campos, tipos e estados possíveis. As menções, os eventos e as sentenças
de resumo precisam apontar para o trecho do texto que os sustenta.

```mermaid
flowchart LR
    P["A01 a A04<br/>Coleta e<br/>preparação"] --> A5["A05<br/>Classificação"]
    R["Recuperação<br/>semântica"] -.->|opcional| A5
    A5 -->|relevante| A6["A06<br/>Extração"]
    A6 -->|aceita| A8["A08<br/>Sumarização"]
    A6 -.->|opcional| A7["A07<br/>Normalização"]
    A8 --> A9["A09<br/>Priorização"]
    A9 --> UI["A11<br/>Portal"]
```

Os documentos são armazenados em SQLite, e os resultados, em envelopes JSON com identificação
de versão e hash de conteúdo. Um documento irrelevante, uma abstenção ou uma falha interrompe
as etapas dependentes, que não são apresentadas como concluídas.

### Componentes

| Código | Responsabilidade | Situação | Código-fonte |
| --- | --- | --- | --- |
| A01–A03 | Coleta por RSS (notícias e comunicações oficiais) e PubMed | Implementada; cobre parte das fontes previstas | [`src/aries/collection`](src/aries/collection) |
| A04 | Preparação textual, com versões bruta e preparada | Implementada; sem tradução nem detecção de idioma | [`src/aries/preprocessing`](src/aries/preprocessing) |
| A05 | Classificação de relevância | Por regras e com modelo de linguagem | [`src/aries/classification`](src/aries/classification) |
| A06 | Extração de menções e eventos candidatos | Por regras e com modelo de linguagem | [`src/aries/extraction`](src/aries/extraction) |
| A07 | Normalização lexical | Opcional; vocabulário local pequeno, não usada na avaliação | [`extensions/s47`](extensions/s47) |
| A08 | Resumo extrativo | Por regras e com modelo de linguagem | [`src/aries/summarization`](src/aries/summarization) |
| A09 | Priorização e fila consultiva | Implementada; indica revisão, sem autorizar alertas | [`src/aries/prioritization`](src/aries/prioritization), [`extensions/a09_consultative`](extensions/a09_consultative) |
| A10 | Revisão por especialistas | Não realizada no escopo avaliado | — |
| A11 | Apresentação e consulta | Parcial: portal de consulta, sem alertas validados | [`demo`](demo), [`frontend`](frontend) |
| — | Recuperação semântica (RAG) | Implementada, mas sem efeito avaliado | [`extensions/s48`](extensions/s48), [`extensions/multi_query`](extensions/multi_query) |

A tabela indica o código das análises por regras. Os agentes que usam o modelo de linguagem, a
supervisão da execução e o grafo generativo estão em [`extensions/s49`](extensions/s49).
Os diretórios com prefixo `s` e número (`s47`, `s48`, `s51_b`) conservam o código da etapa de
desenvolvimento em que foram criados.

### Caminhos de execução

O protótipo tem quatro caminhos de execução. Eles compartilham contratos e componentes, mas
o resultado de um não vale como evidência para outro.

| Caminho | O que faz | Evidência obtida |
| --- | --- | --- |
| Grafo integrado | Reúne as funções de análise em LangGraph, com regras ou modelo de linguagem | Uma execução supervisionada com o modelo, sobre um documento sintético |
| Ciclos persistentes (D4) | Repete aquisição e análise por regras e reconhece documentos já processados | Dois ciclos com três documentos de teste autorais |
| Piloto PubMed (E3) | Adquire documentos reais e os analisa por regras | Quatro documentos admitidos e processados |
| Campanhas experimentais | Comparam as condições sobre o corpus E23, com executores próprios | Resultados da próxima seção |

### Tecnologias

Python 3.12, LangGraph, SQLite, FAISS e MiniLM em formato ONNX para recuperação semântica,
gpt-oss-20b executado com llama.cpp em CPU, React e TypeScript no portal.

## Avaliação experimental

A avaliação é exploratória. Ela utiliza o **E23**, um conjunto de desenvolvimento com 23
documentos reais em inglês (3 notícias, 10 publicações científicas e 10 comunicações
oficiais), selecionados por referência e sem amostragem probabilística.

| Condição | Descrição |
| --- | --- |
| **C0** | Processamento determinístico, por regras |
| **C1-v2** | Processamento com o gpt-oss-20b |
| **C1-v3** | Refinamento das instruções e da validação da C1-v2, em quatro variantes |

O conteúdo da extração e dos resumos foi examinado pela **Q-v2**, um julgamento automatizado
exploratório, sem especialista humano.

### Comparação entre C0 e C1-v2

| Medida | Resultado |
| --- | --- |
| Concordância na classificação, entre pares com decisão binária | 16/17 (94,1%); kappa de Cohen 0,876 |
| Igualdade de estados no conjunto completo | 16/23 (69,6%) |
| Respostas de extração aceitas na C1-v2 | 7/13, das quais seis vazias |
| Respostas de sumarização aceitas na C1-v2 | 2/7 |
| Documentos com extração aceita e não vazia na C0 | 11/11 |

A concordância compara dois procedimentos entre si. Como não há padrão-ouro humano, ela não
mede acurácia, precisão nem revocação.

### Variantes da C1-v3

As contagens têm como base os 13 documentos que a C1-v2 considerou relevantes. As variantes
compartilham respostas do modelo e não são amostras independentes.

| Condição | Extrações informativas ou parcialmente informativas | Resumos utilizáveis | Atendeu aos três critérios |
| --- | --- | --- | --- |
| C1-v2 (referência) | 1/13 | 2/13 | — |
| P: novas instruções, validação estrita | 0/13 | 2/13 | Não |
| P+V2: tolera variantes Unicode do hífen | 0/13 | 3/13 | Não |
| P+V1: aceita extrações parciais | 4/13 | 4/13 | Não |
| P+V1+V2 | 4/13 | 5/13 | Não |

Os critérios, fixados antes da execução, tratavam de controle de erros, ganho informativo e
não regressão da sumarização. **Nenhuma variante atendeu aos três, e nenhuma foi selecionada.**

Registros detalhados:
[comparação C0 × C1-v2](docs/s51-b-c0-c1v2-comparison-v1.md),
[encerramento da C1-v2](docs/s51-b-c1-c1v2-closure-v1.md),
[pré-registro da C1-v3](docs/s51-c1v3-preregistration-e1-v1.md),
[resultados da C1-v3](docs/s51-c1v3-r1-results-v1.md) e
[protocolo da Q-v2](docs/s51-c1v3-q-v2-protocol-v1.md).

## Limitações

- O corpus é pequeno, está em inglês e foi usado durante o desenvolvimento. Ele não permite
  estimar desempenho em outros documentos.
- Não houve avaliação humana independente. Os julgamentos de conteúdo são automatizados.
- A utilidade para especialistas, o impacto epidemiológico e a antecipação de surtos não
  foram avaliados.
- A recuperação semântica e a normalização lexical não participaram da avaliação.
- O agendamento dos ciclos foi verificado com relógio simulado. Não há comprovação de
  operação contínua com fontes reais.
- Parte das respostas rejeitadas da C1-v2 não foi conservada e não pode ser recuperada.

## Instalação e uso

### Requisitos

- Python 3.12
- Node.js 22.13 ou versão 22 posterior, apenas para o portal

Os comandos abaixo são executados na raiz do repositório e não exigem GPU, credenciais nem
acesso ao modelo de linguagem.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-dev.txt
```

### Testes

```sh
.venv/bin/pytest
```

A suíte é offline, usa dados de teste autorais e bloqueia o acesso à rede. Ela tem mais de
três mil testes e pode levar cerca de meia hora, conforme a máquina. Alguns testes que
dependem de arquivos não distribuídos são ignorados. Para conferir a instalação em menos tempo:

```sh
.venv/bin/pytest tests/test_contracts.py tests/test_preprocessing.py tests/test_s47.py
```

### Demonstração com textos autorais

O primeiro comando valida um documento sintético. O segundo processa três textos autorais por
regras e grava os resultados em um diretório novo. O terceiro consulta um deles.

```sh
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s47.demo data/demonstracao
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s47 query data/demonstracao/run-1
```

### Portal de consulta

O portal lê resultados já gravados e verificados. Como esses registros não são distribuídos,
ele não exibe os resultados do estudo a partir de uma cópia nova do repositório. A
configuração está em [frontend/README.md](frontend/README.md), e os testes da interface
funcionam sem dados privados:

```sh
cd frontend
npm ci --ignore-scripts
npm run test
```

A coleta no PubMed é um comando separado, que acessa a rede e exige identificação do usuário;
consulte [docs/development.md](docs/development.md#ingestão-pubmed-manual).

## Dados e reprodutibilidade

| Material | Disponível aqui |
| --- | --- |
| Código, testes, configurações e dados de teste autorais | Sim |
| Protocolos, pré-registro, decisões e resultados agregados | Sim |
| Textos do corpus E23 | Não, em razão das permissões de uso das fontes |
| Respostas brutas do modelo, bancos de dados e registros privados de execução | Não |
| Pesos do gpt-oss-20b | Não; são distribuídos por seus autores |

Com o que está publicado é possível executar os testes, examinar a implementação e conferir
os protocolos. A repetição integral do experimento depende do acesso aos textos e do mesmo
ambiente de execução. Temperatura zero e semente fixa reduzem a variação, mas não garantem
respostas idênticas em outro ambiente.

A versão considerada na monografia é o commit
[`be6aba5`](https://github.com/FernandoGT3/ARIES/tree/be6aba5), de 22 de novembro de 2026.
As mudanças posteriores na ramificação principal são de documentação e licenciamento.

## Organização do repositório

| Local | Conteúdo |
| --- | --- |
| [`src/aries`](src/aries) | Núcleo: contratos, coleta, preparação, análise por regras e persistência |
| [`extensions`](extensions) | Grafo, recuperação semântica, ciclos, piloto e campanhas experimentais |
| [`experimental`](experimental) | Adaptadores de classificação com o modelo de linguagem |
| [`demo`](demo) | API local de consulta |
| [`frontend`](frontend) | Portal em React e TypeScript |
| [`tests`](tests) | Testes automatizados e dados de teste autorais |
| [`scripts`](scripts) | Verificações e análises offline |
| [`config`](config) | Configurações versionadas |
| [`docs`](docs) | Documentação técnica, protocolos e registros de decisão |

Para aprofundar a leitura:

- [Arquitetura](ARCHITECTURE.md) e [registros de decisão](docs/15-decisions.md)
- [Requisitos](docs/03-requirements.md) e [rastreabilidade](docs/traceability.md)
- [Fontes de dados](docs/04-data-sources.md) e [segurança e privacidade](docs/11-security-privacy.md)
- [Glossário](docs/16-glossary.md) e [referências](docs/references.md)
- [Guia de contribuição](CONTRIBUTING.md) e [histórico de mudanças](CHANGELOG.md)
- [Diário de desenvolvimento](docs/historico/README-desenvolvimento.md), com o registro das etapas

Parte da documentação técnica foi escrita durante o desenvolvimento e descreve o estado do
projeto na data de cada registro.

## Como citar

```bibtex
@misc{moloni2026aries,
  author       = {Moloni, Luiz Fernando de Cristo},
  title        = {Sistema Baseado em Agentes e {LLMs} para Monitoramento de
                  Informações Abertas sobre Resistência Antimicrobiana},
  year         = {2026},
  howpublished = {\url{https://github.com/FernandoGT3/ARIES}},
  note         = {Código-fonte do Trabalho de Conclusão de Curso, Universidade
                  Federal de São Paulo. Versão de referência: commit be6aba5}
}
```

Há na literatura outro sistema chamado ARIES, proposto por Wattamwar e Akwafuo para
vigilância epidemiológica. Os dois trabalhos são independentes.

## Licença

Copyright 2026 Luiz Fernando de Cristo Moloni.

- **Código-fonte, testes, configurações e scripts:** [Apache License 2.0](LICENSE).
- **Documentação (`docs/` e demais arquivos Markdown):** [CC BY 4.0](LICENSE-docs).

As licenças valem também para as versões anteriores deste repositório, inclusive o
commit `be6aba5`, citado na monografia. Elas não abrangem o modelo de linguagem, as
bibliotecas nem os textos de terceiros, que seguem suas próprias licenças. O corpus, as
respostas brutas do modelo e os bancos de dados não são distribuídos aqui.
