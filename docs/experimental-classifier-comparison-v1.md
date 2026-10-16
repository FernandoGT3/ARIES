# S39-P — comparação experimental de classificadores

Camada de engenharia em [extensions/s39_p](../extensions/s39_p/__init__.py), por
[ADR-043](15-decisions.md#adr-043--comparação-experimental-por-snapshot-preparado-exato).
FR-003/010, NFR-001/002/004/005/006/007/008/010, RR-002/006, AO-04/AO-05.
Resultados e checks efetivamente realizados ficam no
[registro S39-P](development.md#comparação-experimental-prospectiva--s39-p).
S39-P é a trilha de processamento; S39-UI/S40-UI/S41-UI são incrementos distintos.

## Objetivo e fronteiras

Executar métodos registrados sobre o **mesmo snapshot preparado integral**, conservar
cada resultado/falha e consultar uma comparação descritiva. Não mede desempenho
científico. Concordância não prova acerto; divergência não identifica qual método
está errado. Nenhuma métrica, evaluator, RAG, extração/sumarização LLM, UI ou alerta.

Este incremento aceita somente quatro fixtures autorais conhecidas. Três são as
entradas sintéticas originais S37-GCP.1; a quarta, texto sobre céu azul, demonstra
baseline irrelevante e bloqueio do adapter fora de sua allowlist original. Nenhum
documento real, oito funcionais ou 60 científicos é consumido para classificação.
Reabertura de históricos S35/S37 para preservação continua somente leitura.

## Auditoria e arquitetura

- `ClassificationService` S12 já injeta Classifier, confere raw/prepared e valida
  resultado/política. S31 também aceita injeção, com baseline por padrão.
- S35 e S37-P instanciam RuleBaselineClassifier diretamente; FunctionalAnalysisResult
  exige sua política. Esses consumidores e validações não são relaxados.
- Classifier aceita PreparedDocument e retorna ClassificationResult. PreparedReference
  cobre snapshot inteiro, incluindo created_at, runtime/Unicode e transformações.
- LlamaClassifier v2 aceita apenas três PreparedReference originais, usa prompt
  field/quote e deriva offsets de ocorrência literal única. Seu transporte é injetável.
- Os probes GCP têm source_id sintético e nenhum external_id. Não são admissões
  PubMed/ECDC e não podem ser convertidos artificialmente em items S31.
- Uma comparação legítima requer referência/snapshot idênticos, tarefa/guia,
  método/configuração, direitos, origem, software e recibos verificáveis. Mesmos
  título, texto ou source_id isoladamente não estabelecem equivalência.

```mermaid
flowchart TD
    A[RawDocument e direitos autorais explícitos] --> B[Preparação S11 na admissão sintética]
    B --> C[Snapshot persistido e RightsRecord por artefato]
    C --> P[Plano prospectivo com hash esperado]
    P --> R[RuleBaselineClassifier original]
    P --> L[Adapter v2 com transporte simulado ou recibo histórico]
    R --> V[Validação individual S12]
    L --> V
    V --> S[Attempts privados e recibo completo]
    S --> Q[Consulta e comparação sem análise]
    C --> Q
```

Não há novo banco, framework, endpoint ou dependência. A extensão reutiliza
RawDocument, Preprocessor, PreparedDocument, PreparedReference, EvidenceSpan,
ClassificationResult, RightsRecord S15, I/O exclusivo S14/S37 e adapter v2. Seu
bundle não é FunctionalAnalysisResult, ClassificationRun S31 nem bundle S35/S37.

## Contratos e identidades

Schema geral: `experimental-classifier-comparison-v1`. Admissão:
`s39-synthetic-admission-v1`. Registry: `s39-method-registry-v1`.

| Artefato | Conteúdo e validação |
| --- | --- |
| `inputs.json` | RawDocument integral e PreparedDocument integral por fixture; vínculo raw/prepared, unicidade, hashes e allowlist |
| `rights.json` | Dois RightsRecord existentes por item, ligados aos hashes raw e preparado; armazenamento/exibição internos explícitos; redistribuição não concedida |
| `plan.json` | UUID do experimento, created_at, referências exatas, hashes dos arquivos de admissão/direitos, descritores dos métodos, configuração, política, fingerprints de software e origem histórica opcional |
| `attempt-i-j.json` | Entrada, descritor do método, estado, resultado S12 ou null, erro, início/fim/duração observados, tokens/identidade observada ou null; tentativa histórica original quando aplicável |
| `receipt.json` | UUID da execução, vínculo ao plano/hash esperado e arquivos, software, tempos reais, membership/ordem e hashes de todas as tentativas; hash lógico separado |
| `invalid.json` | Lote inválido por corrupção/erro inesperado; erro sanitizado e referências às tentativas já preservadas; não substitui recibo completo |

Artefatos novos, salvo o arquivo revogável `rights.json`, usam envelope
`{value, sha256}` sobre JSON canônico existente. Classificação conserva tanto
result_id/result_sha256 históricos quanto o hash do arquivo integral, que inclui
created_at. Nenhum timestamp original é removido ou reescrito.

A admissão prepara somente fixtures conhecidas. A consulta verifica a allowlist
por digest de raw/snapshot predefinido, com marcador exclusivamente para a versão
Python do host, que também deve corresponder ao snapshot. Isso evita executar
Preprocessor na consulta e permite testar em patches Python 3.12 diferentes.
**Essa projeção não é usada na igualdade de entradas, plano ou comparação**:
esses vínculos usam o snapshot integral com runtime real. Reabrir sob runtime
incompatível é bloqueado; não se corrige o snapshot histórico. Unicode permanece
fixado pela fixture. Os hashes da allowlist não autorizam conteúdo semelhante.

## Métodos e política

| Seleção | Comportamento | Proveniência |
| --- | --- | --- |
| RULE_BASELINE / EXECUTE | Instancia RuleBaselineClassifier original | `rule-baseline-v1`, `rules-pt-en-v1`; sem modelo/tokens |
| LLM_EXPERIMENTAL / SIMULATED | Instancia LlamaClassifier v2 com SyntheticTransport | **Simulação de classificador LLM**; `s39-wire-fixtures-v1`; nenhum modelo executado |
| LLM_EXPERIMENTAL / HISTORICAL_REPLAY | Reabre resultado GCP v2 compatível, sem chamar classify | Resultado, timestamp, duração/tokens e hash da tentativa anterior preservados |
| LLM_EXPERIMENTAL / LIVE_BLOCKED | Registra BLOCKED_AUTHORIZATION | LIVE_NOT_AUTHORIZED; nenhum transporte construído |
| LLM_EXPERIMENTAL / NOT_EXECUTED | Registra ausência explícita | Sem resultado, tempos ou consumo inventados |

Somente um método também é permitido. O método não selecionado não ganha resultado
fictício. Duplicatas, versões/configurações diferentes e métodos não registrados
são rejeitados. Method é frozen; descritores serializados são revalidados contra
o registry corrente. Alteração futura exige versão/âncora prospectiva própria.

LLM usa `s37-gcp-classifier-v2`, configuração derivada de Settings e prompt/parser
históricos. Configuração fixa: temperature=0, seed=37, max_tokens=1024, timeouts
5/180 s, input 4000 caracteres, resposta 128 KiB, stream=false,
reasoning_format=deepseek, reasoning_effort=low. Nenhum tuning ou retry.
Snapshots fora da allowlist v2 retornam bloqueio sem chegar ao transporte simulado.

SIMULATED exercita o adapter/parser reais com respostas artificiais; os tokens e
a identidade observada do modelo/runtime permanecem null. Os zeros internos da
interface Reply fake não são registrados como medições de rede. A duração publicada
é a duração local do teste do adapter, não latência de inferência.

HISTORICAL_REPLAY revalida plano original, inputs, configuração, prompt/parser,
hashes de software, requests, pesos/runtime esperados, direitos autorais sintéticos,
report/attempts e tempos. Não chama preparação/classificação, não repara respostas
e não reatribui a execução ao S39-P. Tokens/latência anteriores ficam no attempt
original; duração de geração nova é null. `model_runtime_observed` permanece null:
essa consulta não observa o guest nem importa sua atestação operacional, registrada
separadamente em S37-GCP.1. Os valores esperados não viram valores observados.

A CLI não oferece modo live. Um piloto futuro exige tarefa específica, autorização
das entradas, direitos, orçamento e infraestrutura, além de contrato prospectivo
compatível; a autorização anterior dos três probes não se estende a novas entradas.

## Falhas e reabertura

- relevant/irrelevant são labels de um resultado SUCCEEDED validado.
- Abstenção é SUCCEEDED + decision=abstained + label=null; não é erro nem negativo.
- INVALID_RESPONSE conserva ausência de resultado e código de schema/parser.
- OPERATIONAL_ERROR conserva falha esperada, como timeout; nenhum retry automático.
- NOT_EXECUTED e BLOCKED_AUTHORIZATION têm estados próprios.
- Erro esperado de um método preserva o outro; COMPLETE descreve integridade do
  envelope, não sucesso de ambos, autorização live ou validade científica.
- Referência/política divergente em um resultado, corrupção, revogação, mudança de
  software/plano ou erro inesperado invalidam o lote. Attempts já escritos permanecem;
  sem recibo completo, consultas normais não exibem comparação.

`run` exige o hash retornado por `plan`, revalida antes de cada método e no final.
Consulta verifica schemas, membership/ordem, hashes, direitos atuais, software,
identidade/intervalos e tempos, sem executar componentes analíticos. Negação,
incerteza e instruções citadas continuam texto; nem fixture nem estrutura válida
comprovam entendimento semântico ou resistência geral a prompt injection.

Comparação retorna AGREE/DISAGREE somente para dois resultados válidos sobre a
mesma referência; compara label ou estado de abstenção. Não exige evidências ou
motivos iguais. Outros casos são NOT_COMPARABLE. Não existe referência humana,
accuracy, precision, recall, F1 ou seleção científica de vencedor.

A projeção lógica preserva entradas exatas, configuração/modo, estado, política,
software, direitos e result_sha256. Exclui UUID/pasta e tempos da nova execução,
sem modificar recibos; replays históricos incluem o hash integral da tentativa
original. Reexecutar fixtures determinísticas pode reproduzir essa projeção;
não se promete determinismo de futura inferência LLM.

## Armazenamento e segurança

Saídas sob `data/` do diretório de trabalho, ignorado pelo Git, novos diretórios
0700 e arquivos 0600 com criação exclusiva. Paths com traversal/symlinks são
rejeitados; outputs devem ser independentes da admissão, plano e origem histórica.
Direitos são revalidados antes de executar/consultar; revogação bloqueia consulta,
sem apagar recibos históricos. Nenhum dado real é autorizado por esta camada.

Hashes detectam mudança e vinculam arquivos; não constituem assinatura nem autenticam operador
ou protegem contra um administrador que reescreva coordenadamente todas as âncoras.
Não há ACL institucional, concorrência multiusuário ou serviço público. O erro
sanitizado não persiste texto de exceção/payload/segredo. CLI imprime somente status,
hash do plano ou resumo agregado; detalhe exige export privado explícito.

## Operação reproduzível offline

Na raiz do repositório, com venv existente. Use nomes novos para cada execução.

```sh
PYTHONPATH=src:experimental:extensions .venv/bin/python -m s39_p admit-synthetic data/s39-example-inputs
PYTHONPATH=src:experimental:extensions .venv/bin/python -m s39_p plan data/s39-example-inputs data/s39-example-plan --baseline --llm-mode SIMULATED
# Copie o hash retornado pelo comando anterior para ARIES_PLAN_SHA.
PYTHONPATH=src:experimental:extensions .venv/bin/python -m s39_p run data/s39-example-plan data/s39-example-run --plan-sha256 "$ARIES_PLAN_SHA"
PYTHONPATH=src:experimental:extensions .venv/bin/python -m s39_p inspect data/s39-example-run --private-json data/s39-example-comparison.json
```

`admit-synthetic --include-extra` inclui a quarta fixture, permitida somente à
baseline. `--scenario disagree|invalid|timeout|unexpected` no plano escolhe cenários
simulados explícitos. `--baseline` sem `--llm-mode` executa somente baseline.
LIVE_BLOCKED/NOT_EXECUTED exercitam indisponibilidade sem tentar rede.

Para reabrir os três resultados anteriores, somente onde os arquivos privados
originais já existem e a compatibilidade passa:

```sh
PYTHONPATH=src:experimental:extensions .venv/bin/python -m s39_p plan data/s39-example-inputs data/s39-history-plan --baseline --llm-mode HISTORICAL_REPLAY --historical data/s37-gcp1-live-v1
# Use o hash próprio desse novo plano em outra pasta de resultado.
```

A configuração/modelo/runtime esperados são fixos; não há CLI de credencial,
endpoint, permissões arbitrárias ou novos textos. Inspeção programática:
`workflow.inspect(Path(...))`; retorna proveniência e os dois métodos validados.

## Qualidade e continuidade

[Testes dedicados](../tests/test_s39_p.py) usam fixtures, spies e transporte sem
rede. Cobrem registro/configuração, plano/hash esperado, direitos, falhas parciais,
entrada/saída adulterada, tempos, software, dados privados, replay e ausência de
análise na consulta. Recibos GCP fabricados em testes são explicitamente fixtures,
nunca evidência live. Checks canônicos em development; extensão tem mypy explícito:

```sh
MYPYPATH=src:extensions:experimental .venv/bin/mypy extensions/s39_p
.venv/bin/python -m pytest -q tests/test_s39_p.py
```

Piloto LLM com novos dados, comparação em corpus permitido/anotado, contratos de
extração/sumarização LLM e avaliação pelos protocolos existentes são trabalhos
posteriores, sujeitos a autorização e decisões pertinentes do orientador.
S19 UNRESOLVED; S24 PENDING/Ready=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente; OQ-009 aberta;
P4 parcial; P5 científico NOT STARTED.
