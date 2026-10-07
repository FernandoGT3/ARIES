# Testes offline

Execute `.venv/bin/pytest` na raiz após instalar requirements-dev.txt. Configuração
em pyproject.toml; [comandos completos](../docs/development.md). Os 44 testes unittest
de P1 continuam presentes. S10 preserva os 127 testes P2-01; a suíte P2-02 tinha 234 testes, mais 82 subtestes. S11 preserva integralmente esse baseline e acrescenta 59 testes de P3-01: 293 testes, mais 82 subtestes.

| Arquivos | Cobertura |
|---|---|
| test_contracts.py / test_cli.py / test_repository.py | Contratos P1, JSON, CLI antiga, identidade, snapshots, concorrência SQLite, conflitos, corrupção, lock e rollback. |
| test_pubmed.py | ESearch/EFetch em lotes, PubmedArticle/BookArticle, abstracts/Unicode/labels/datas parciais, metadata opcional, falhas de parsing/registro, contratos v2 e v1, execução vazia/parcial, CLI, replay e versões. |
| test_pubmed_http.py | Transporte falso/urllib isolado, timeout/TLS/HTTP, retries limitados, Retry-After, rate limit, configuração, tamanho e redirects bloqueados. |
| test_rss.py / test_rss_http.py | RSS 2.0, Unicode, opcionais, GUID/URL, datas, XML limitado/inseguro, timeout/retry/HTTP/redirects, CLI, snapshots e falha parcial. |
| test_multisource.py | Dois collectors reais → mesma aplicação → mesma instância repository/SQLite. Mesmo ID/hash entre fontes não funde documentos; replay e histórico/integridade. |
| test_preprocessing.py | PreparedDocument, Unicode/whitespace/markup, símbolos/negação/datas, idiomas/ausências, determinismo, linhagem e conteúdo malicioso inerte. |
| test_prepared_repository.py | Derivados em SQLite separado, replay/versões, ausência de fusão por hash, conflitos/corrupção/lock e raw compatível. |
| test_preparation_service.py | Collectors PubMed/RSS reais → mesmo Preprocessor → derivado; raw intacto, lineage, novos snapshots/transformação, CLI limitada e falhas parciais. |
| conftest.py | Fixture autouse bloqueia sockets/DNS para impedir rede acidental, incluindo chamadas feitas por testes unittest executados pelo pytest. |

Fixtures são pequenas e inteiramente sintéticas; IDs numéricos PubMed não representam
publicações consultadas. Nenhum dado real ou chave é necessário. Sleeps e relógios são
injetáveis. Testes com SQLite usam diretórios temporários. Não há teste live no pytest
ou no CI; o smoke é exclusivamente comando manual separado em development.md.

Ruff verifica src/tests/scripts. Mypy verifica src; testes fora do escopo inicial de
tipagem. Testes não atribuem relevância AMR, confirmação epidemiológica ou qualidade
científica a qualquer conteúdo. Resultado de engenharia não é experimento acadêmico.


## P4-01 — engenharia experimental

S12 acrescenta **72 testes**, total **365 + 82 subtestes**, preservando os testes
P1/P2/P3. test_unicode_policy.py confirma NFC e distinções de compatibilidade;
test_classification.py cobre contratos/regras/abstenção/versões; test_classification_corpus.py
valida exemplos, referências e leakage; test_classification_evaluation.py confere
métricas com contagens manuais; test_classification_service.py integra collectors,
preparação, classifier, CLI e falhas. Não dependem de modelos/rede/credenciais.

[Fixtures classificatórias](fixtures/classification/README.md) são **SYNTHETIC /
ENGINEERING FIXTURES**, sem split, anotador humano ou gold científico. Contêm erros
lexicais conhecidos para verificar o harness; passar testes não mede accuracy real.

## Fechamento S13 — métricas v2

22 casos adicionais, **387 testes + 82 subtestes**. Matrizes mínimas e expectativas
manuais cobrem acertos, FP/FN, gold de uma única classe, classe ausente, precision
indefinida, abstenção positiva/negativa/total, coverage parcial/total e macro null.
FN é decomposto; F1 null quando precision/recall indefinidos, zero apenas quando
ambos são definidos e zero. Replay e ordem das predições não alteram o relatório.

Falhas explícitas geram diagnóstico incomplete sem métricas; omissão silenciosa,
ID extra/duplo, erro sem código seguro e JSON inválido continuam recusados. CLI
retorna stderr/exit 1 para falha. Cobertura existente de guide version obrigatório,
roundtrip, divergência e versionamento foi preservada, sem testes de congelamento
fictício. São testes de engenharia; não houve anotação/avaliação científica.

## P4-01B — S14

42 novos casos; total verificado: **429 passed, 82 subtests passed**.

[test_annotation.py](test_annotation.py) cobre manifesto, referência exata, versões,
duplicatas/ausentes, pseudônimos/rodada, decisões/spans, cegamento e governança,
discordância sem voto automático, adjudicação preservando originais, congelamento/
fingerprints/escrita exclusiva, Unicode e conteúdo malicioso inerte, import/export
pela CLI e split_version sem alterar métricas v2. [Fixtures](fixtures/annotation/README.md)
exclusivamente SYNTHETIC / ENGINEERING ONLY. Não há anotação humana, agreement,
gold científico ou split real; regressões P1/P2/P3/P4-01A permanecem na suíte.

## S15 — preparação da calibração

[test_scientific_calibration.py](test_scientific_calibration.py) acrescenta 29 casos
SYNTHETIC / ENGINEERING ONLY: fronteiras AMR/One Health e needs_review no contrato;
seleção reproduzível, precisão temporal, lineage/raw, grupos transitivos e déficit;
rights por artefato/reference_only/ausência de informação privada no export/logs;
rodada completa/fechada antes de agreement, kappa indefinido, consenso e unresolved
sem freeze; imutabilidade após uso humano simulado somente em memória; CLI/replay/NFC.
Nenhum arquivo de resposta humana real é produzido. As simulações com discriminator
human testam guards, não são participantes ou evidências científicas. Suíte bloqueia
rede; [checks completos](../docs/development.md#calibração-científica--s15).

## S16 — aquisição histórica e reposição

[test_historical_acquisition.py](test_historical_acquisition.py) acrescenta 23 testes
SYNTHETIC / ENGINEERING ONLY: consultas/limites, datas numéricas e recorte, frames,
zero resultados, retries/bloqueio/budget e execução parcial, replay de snapshots,
hashes/corrupção/lineage, governança antes de persistir, permissões separadas,
reference_only/cegamento, CLI privada, déficit e sucesso com 60 candidatos/pacotes
exclusivamente sintéticos. Reposição preserva outros
selecionados, fonte/estrato/ordem; testa déficit, grupo conhecido, motivo por label
recusado e uso humano simulado em memória bloqueando reposição. Testes S15/S14 mantêm
os casos de 60 sintéticos, quotas/seed e compatibilidade. Rede continua bloqueada na
suíte; aquisição real S16 foi CLI opt-in separada e não produz labels.

S17: `test_reaudit.py` usa apenas XML/HTML sintéticos e transportes injetados.
Cobre dp versus datas editoriais, precisão/ausência, licença/identidade/conteúdo
exatos, escopo editorial ECDC, filtros ignorados, limites/retries/bloqueios,
permissão interna sem redistribuição, replay, adulteração e nenhuma criação N=60.
A suíte padrão continua offline; testes reais são opt-in por CLI documentada.

S18: [test_governed_expansion.py](test_governed_expansion.py) cobre direitos por fonte,
exceções por artefato, projeção unknown, quatro dimensões, ECDC editorial/terceiros,
PMC licença/texto, expansão/replay/deduplicação, vista auditada, quotas/grupos, total
>=60 com déficit, v1/v2/v3/reposição e diagnóstico sem seleção/classifier. Somente
fixtures sintéticas, inclusive simulação de discriminadores humanos em memória;
nenhum resultado de estudo real. Rede bloqueada na suíte padrão.

## S20 — prova exata de margens

[test_calibration_capacity.py](test_calibration_capacity.py): somente fixtures
SYNTHETIC / ENGINEERING ONLY. Oráculo independente por enumeração exaustiva,
instâncias determinísticas, margens simultâneas, ECDC/AMR zero factível, contraexemplo
a greedy, grupos transitivos via inelegível, permutação/replay, corrupção e ausência
como incomplete, contratos/seed/precedência legados, nenhuma seleção/export/classifier.
A suíte não requer os artefatos privados S19; prova real é replay offline separado.
[Resultados e comandos](../docs/development.md#viabilidade-marginal-da-calibração--s20).

## S21 — preferência lexicográfica e seleção privada

[test_calibration_selection.py](test_calibration_selection.py): 32 casos sintéticos,
4.608 instâncias exaustivas e 250 aleatórias de seed fixa contra enumeração de
subconjuntos independente. Inclui greedy bloqueado, alternativas do mesmo componente,
ponte inelegível, múltiplas soluções, desempate, margens 36/24+21/18/15/6, replay,
contratos antigos, corrupção e amostra factível rehasheada que perde pelo ranking.
CLI sem checkpoint/escopo indevido, saída existente/symlink, permissões, erro de
escrita, diagnóstico sem IDs e guards contra classificação/avaliação/export são
verificados offline. Fixtures não são anotação ou corpus científico.

## S22 — pacotes internos e verificação independente

[test_annotation_packages.py](test_annotation_packages.py): 43 casos sintéticos,
60 referências iguais A/B, direitos internos sem redistribuição, projeção exata,
gates/lineage, duplicação/ausência, schema/unknown fields, vazamento de metadados,
recibos corrompidos, diretório existente/symlink/permissões, replay e ausência de
seleção/rede/ciência. Exportador/manifesto legado mantém sua semântica. O loader de
origem é controlado nos testes de disco; reabertura integrada real é verificação
privada separada, sem exigir corpus real na suíte. Não são resultados científicos.

## S23 — fixtures de checkpoint e integração

[test_preannotation.py](test_preannotation.py): fixtures SYNTHETIC / ENGINEERING ONLY,
com gates PENDING/APPROVED/REJECTED, integridade/lineage, schemas, IDs, duplicações,
ausências, troca A/B, drafts, primeiro uso observado, histórico explícito, replay,
permissões e falhas sem exposição de conteúdo. Testes usam o HumanAnnotation real;
aprovações e provenance=human são dados sintéticos, nunca revisão de pessoas.
[Contrato e limites](../docs/preannotation-checkpoint-and-response-integration-v1.md); resultados canônicos em development.

## S24 — ordens distintas, conteúdo preservado

[test_reviewer_presentation.py](test_reviewer_presentation.py) usa somente fixtures
SYNTHETIC / ENGINEERING ONLY: ordens por slot, desempate, replay, verificador sem
builder, membership/projeção, corrupção mesmo rehasheada, troca A/B, governance
sem autoaprovação, histórico S23, permissões, symlink e ausência de ciência/rede.
[Contrato](../docs/reviewer-presentation-and-human-governance-v1.md); contagens finais em development.

## S25 — contratos de desenvolvimento

[test_provisional_labeling.py](test_provisional_labeling.py) usa somente fixtures
sintéticas. Cobre integridade de request/pass/recibos, membership/ordem/semântica
de needs_review, rejeições de leakage/promoção humana, I/O privado, verificador
independente, replay e reabertura histórica. Não representa anotação científica.

## S26 — somente engenharia sintética

[test_machine_executor.py](test_machine_executor.py): descriptor/capabilities, cada gate,
plano/âncora externa e corrupção rehasheada, 20 casos canônicos, ranking lexicográfico,
proveniência/isolamento, replay, privacidade e criação exclusiva. FixtureExecutor existe
somente nesta suíte e não processa S21. Não mede desempenho científico/agreement.
[Resultados canônicos](../docs/development.md#executor-local-e-seleção-prospectiva--s26).

## Incremento S27

`test_candidate_provisioning.py`, `test_candidate_local.py`, `test_candidate_plan.py`:
86 testes sintéticos de mismatch/aceitação/ranking, gates, hashes/replay,
privacidade, isolamento, timeout/cancelamento e preflight. Não baixam nem executam
modelos. Probes reais opt-in e separados em [development](../docs/development.md#provisionamento-prospectivo-de-candidatos--s27).

## S28 — processo e decisão verificáveis offline

[test_model_benchmark.py](test_model_benchmark.py) usa processos mockados e respostas
sintéticas: framing, timeout/crash, isolamento, proveniência, parsing independente,
planos rehasheados, replay canônico, tentativas ausentes/duplicadas, UNKNOWN de custo
e gatilho de escalada. Os testes S27 de aceitação/ranking/desempate continuam válidos.
Nenhum modelo/rede/corpus real na suíte. [Resultados](../docs/development.md#benchmark-local-prospectivo--s28).

## S29 — decisão do modelo e gates de prontidão

test_initial_model.py: fixtures/mocks para pin/configuração, política local/VM, capacidade, Harmony final/CoT, timeout/rede, canonical bytes em processo separado e context gate 60 com tokenizer simulado. Não baixa modelo, não usa os 60 reais e não valida prontidão do runtime gpt-oss.
[Contrato e limites S29](../docs/gpt-oss-20b-execution-and-readiness-v1.md).
