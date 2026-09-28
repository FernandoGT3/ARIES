# Changelog

## 2026-09-28 — P1-01 Foundation concluída (S8)

- Dois horizontes explícitos: implementação local e arquitetura-alvo; status tecnológicos canônicos.
- Python 3.12 CONFIRMED, SQLite LOCAL/DEV e PostgreSQL TARGET; LangChain/LangGraph TARGET-CANDIDATE, FAISS TARGET-PROTOTYPE, CrewAI ALTERNATIVE e LangSmith OPTIONAL / OPEN.
- DocumentRepository e adapter sqlite3: snapshots, dupla externa única, replay idempotente e histórico de coletas, com erros/rollback explícitos.
- Identidade documental separada do SHA-256 existente; versões antigas preservadas e conflito de alteração sob mesmo token rejeitado.
- CLI mantém validação e acrescenta --database explícito; contadores opcionais e estado failed_retryable em ExecutionRecord.
- PubMed definido somente como primeira fatia futura multi-fonte; collector boundary conceitual, sem interface vazia.
- 44 testes offline passaram; requisitos, ADRs, questões encerradas, roadmap e rastreabilidade sincronizados.
- P2-01 permanece Planned; nenhum HTTP, LLM, embedding, RAG ou framework-alvo instalado.

## 2026-09-28 — Fundação local de P1-01

- Python 3.12, venv e unittest confirmados pelo usuário e registrados em ADR-014.
- Contratos v1 imutáveis de documento bruto e tentativa finalizada, com validação explícita.
- CLI de validação JSON local, hash SHA-256 do texto e registro operacional sem corpo/URL.
- Fixture sintética e 15 testes offline de contratos, proveniência, datas e falhas.
- Documentação, requisitos e rastreabilidade sincronizados; P1-01 parcialmente implementado.
- Fonte/recorte, persistência, ingestão e agentes analíticos continuam pendentes.

## 2026-09-28 — Preparação do versionamento

- Inicialização do repositório Git com os arquivos documentais existentes.
- Complementação do `.gitignore` para caches, cobertura e empacotamento de um futuro projeto Python.

## 2026-09-28 — Base documental inicial

- Consolidação do TCC I, histórico recuperável e instruções atuais.
- Registro da arquitetura conceitual, onze agentes, fontes e stack candidata.
- Requisitos, rastreabilidade, ADRs, roadmap, avaliação e questões abertas.
- Regras operacionais para agentes de programação e preservação da integridade científica.
- Auditoria de cobertura, conflitos e limitações de acesso ao contexto.
- Nenhuma funcionalidade, integração, inferência, coleta ou infraestrutura implementada.

O histórico anterior do desenvolvimento não foi fornecido. Esta data identifica a consolidação, não a conclusão do TCC nem aprovação institucional.
