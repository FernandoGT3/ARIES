# S47 — integração funcional offline

Contrato prospectivo `s47-offline-v1`. Implementação em
[`extensions/s47`](../extensions/s47/), testes em
[`tests/test_s47.py`](../tests/test_s47.py). Reutiliza o StateGraph S42 e os nós
S44, com baseline real determinística; não usa um LLM nem transporte simulado.
Não cria segundo grafo, índice, banco, coletor ou classificador.

## Auditoria e matriz de integração

Baseline local: `main`, `ecac8108abc3246b33ddb78280b47baa5292beca`, igual à
referência local `origin/main`; índice e working tree inicialmente limpos.
Nenhuma consulta remota. A auditoria S46 foi entregue na conversa; não se presume
um arquivo S46 inexistente. TCC I fornece a sequência conceitual dos agentes,
não comprova implementação, qualidade ou direitos sobre entradas.

| Capacidade      | Existente/contrato                                    | Evidência anterior           | Lacuna/mudança                                          | Risco e aceite                                                 |
| --------------- | ----------------------------------------------------- | ---------------------------- | ------------------------------------------------------- | -------------------------------------------------------------- |
| Admissão        | RawDocument, RightsRecord/S15; seleção S37            | Testes de contratos/direitos | Caminho prospectivo por artefato, finalidade e validade | Não contornar allowlist S42; recusar direitos/hash divergentes |
| Preparação      | S11, PreparedDocument/Reference                       | Testes core/S44              | Reutilização no nó S42                                  | Preservar original, NFC, identidade e fonte                    |
| Classificação   | S12 e injeção S44                                     | Regressões S44               | Proveniência RULE_BASELINE restrita ao tipo exato       | Não confundir baseline com SIMULATED/LIVE                      |
| Extração/resumo | S32/S33                                               | Regressões S44               | Reutilização integral                                   | Falha não vira label; dependentes SKIPPED                      |
| A07             | Aliases S32; sem agente dedicado                      | Contrato ExtractionResult    | Nó opt-in após extração, resultado complementar         | Spans e qualificadores intactos; falha A07 é PARTIAL           |
| A09             | S34 conservador                                       | Regressões S34/S44           | Projeção/encaminhamento prospectivo                     | Experimental sem score, sem alerta                             |
| Persistência    | Envelopes S39 e exclusividade S37; S44/S45 sintéticos | Regressões S44/S45           | Envelope S47 para baseline/admissão                     | Reabertura sem agentes, incompletos rejeitados                 |
| Consulta        | S38 lê bundles S35/S37                                | Testes S38 existentes        | CLI S47 com mesma análise de domínio                    | Não reinterpretar bundle antigo nem alterar frontend           |

Não há nova decisão de plataforma ou política científica: aplica-se a arquitetura
existente. Não foi criada ADR por detalhes de composição. Extensões do construtor
e da proveniência são prospectivas; consumidores históricos mantêm os defaults.
Fingerprints de software mudam legitimamente: resultados antigos exigem seus
verificadores originais, sem regravar recibos.

## Admissão e execução

`admission(raw, rights, authorization=..., valid_until=...)` vincula o RightsRecord
ao `raw_fingerprint` de **todos** os campos RawDocument. Exige permissão de
armazenamento/exibição interna, evidência, autorização não vazia, finalidade
`S47_OFFLINE_LOCAL` e vencimento UTC futuro. A autorização é uma referência do
operador, não assinatura digital nem comprovação automática de consentimento.
Direitos reais devem ser auditados antes de fornecer essa referência. Revogação
exige bloqueio externo do uso; esta implementação não consulta um registry remoto.
Nenhuma licença ou autorização PubMed/ECDC é inferida do acesso público.

`run(admission, output, normalization=True)` valida antes de executar e ao reabrir.
`normalization=False` demonstra a entrega mínima independentemente de A07.
Configuração e software são registrados no plano, incluindo versões instaladas
LangGraph/LangChain/FAISS. Não se aceita transporte ou classificador configurável
nesta API; o único método é RULE_BASELINE. A persistência S44 continua restrita
ao transporte sintético; não houve remoção de sua proteção.

Fluxo efetivo: admissão → preparação → recuperação lexical → classificação →
extração → A07 opcional → resumo → S34 → validação → persistência → consulta.
O fluxo relevante percorre todas as etapas. O roteamento para outros resultados é:

| Contrato              | Relevant           | Irrelevant                                  | Abstained                                                    |
| --------------------- | ------------------ | ------------------------------------------- | ------------------------------------------------------------ |
| S42 histórico/default | Prossegue          | Prossegue                                   | Prossegue                                                    |
| S44 preexistente      | `FORWARD_RELEVANT` | `STOP_IRRELEVANT`                           | `STOP_ABSTAINED`                                             |
| S47 sobre S44         | Prossegue          | Etapas downstream `SKIPPED`; `NOT_RELEVANT` | Etapas downstream `SKIPPED`; `ABSTAINED` e revisão semântica |

S47 não mudou as arestas/defaults S42. O hook A07 é opt-in. S47 reutiliza a
política técnica S44 já documentada, com rotas diferentes para irrelevância e
abstenção. Abstenção representa incerteza, nunca evidência negativa; a persistência
S44 a encaminha como `SEMANTIC_REVIEW/PENDING`. Extrair e resumir conteúdo abstido
no ramo S44/S47 exigiria nova decisão metodológica e não foi aprovado implicitamente.
Falhas preservam predecessores válidos. A recuperação continua não consumida pela
baseline: `retrieval_consumed=false`. Não há benefício RAG demonstrado.

## A07 limitado

`s47-lexical-v1` possui cinco identidades **locais**, sem alegação de identificador
biomédico externo: Escherichia coli (inclui E. coli), Staphylococcus aureus,
colistin, blaKPC e blaNDM. Equivalências vêm do léxico S32 existente; o escopo é
microorganism/antimicrobial/resistance. Não introduz doenças ou novas categorias.

Correspondência NFC + casefold exata, sem fuzzy matching ou remoção de acentos.
SA/EC/AB ficam AMBIGUOUS, sem identidade inferida. Categorias fora do vocabulário
ficam INCOMPATIBLE; termos ausentes UNKNOWN; uma correspondência NORMALIZED.
O resultado contém menções originais completas, IDs, offsets e eventos com seus
qualificadores. IDs canônicos apontam ao vocabulário versionado no código e seu
hash. Unknown não significa ausência de entidade. A08/S34 não consomem A07.
Falha do normalizador é explícita e produz PARTIAL, preservando S32/S33/S34.
Reabertura valida referências e decisões por tabelas, sem chamar `normalize()`.
A demonstração integrada final observou 2 NORMALIZED, 2 UNKNOWN, 2 INCOMPATIBLE e
0 AMBIGUOUS. AMBIGUOUS é coberto por regressão direcionada; as entradas históricas
não foram modificadas para fabricar cobertura na demonstração.

## A09 prospectivo

`priority.route()` revalida classificação, extração, resumo e vínculos. A baseline
compatível usa S34 intacto, incluindo sua gramática e qualificadores; a projeção
do runner reutiliza a avaliação já produzida pelo nó, sem chamar novamente o
prioritizador. Não se troca `method/version` para contornar a política.

Extração experimental estruturalmente válida produz NEEDS_HUMAN_REVIEW /
EXTRACTION_POLICY_NOT_VALIDATED, preserva o resultado original e mantém
`score=null`, `alert_authorized=false`. Ausência é INCOMPLETE; falhas upstream e
da priorização, irrelevância e abstenção têm estados próprios. Isto é um adaptador
de encaminhamento testado offline, não execução experimental no runner baseline,
nova escala ordinal, revisão humana realizada ou política epidemiológica.
Hashes detectam corrupção e vínculos indevidos, não autenticam um produtor malicioso
capaz de reescrever todos os artefatos. Dados experimentais não devem declarar a
identidade do extrator baseline.

## Persistência e consulta

Diretório exclusivo sob `data/`, 0700, arquivos 0600, sem symlinks. `plan.json`
precede execução; `result.json` contém estado, evidências e projeção; `receipt.json`
é o último marcador de conclusão com hashes de arquivos. Interrupção antes do
recibo é incompleta e não admite reexecução no mesmo diretório. Repetir a mesma
entrada/configuração reabre; outra configuração falha. Concorrência local usa
criação exclusiva; não se alega exactly-once distribuído, assinatura ou fsync
transacional de todos os arquivos.

Uma segunda execução concorrente sobre o mesmo diretório falha fechada com
`ContractError`: se perder o `mkdir` exclusivo, `OUTPUT_MUST_BE_NEW_AND_INDEPENDENT`;
se encontrar o diretório antes de `receipt.json` estar completo (ausente ou
parcialmente gravado), `reopen()` retorna `ARTIFACT_MISSING_OR_TOO_LARGE` ou
`INVALID_S47_ARTIFACT`, nunca o erro interno do parser JSON. Nenhum arquivo é lido
como válido antes do recibo e a execução proprietária não é afetada; o chamador
pode reabrir depois que ela concluir.

`reopen()` verifica plano/resultado/proveniência, direitos vigentes, identidade,
contratos, software e hashes. Não coleta, prepara, chama grafo/agentes, recupera
contexto ou modifica arquivos. As validações determinísticas de contratos e
política S34 são reexecutadas, sem produção de novos resultados.

`audit()` é uma projeção histórica sanitizada e sem conteúdo. Confere os envelopes,
hashes, lineage, status e proveniência mesmo depois da expiração ou de uma revogação
declarada pelo operador. Não retorna RawDocument, PreparedDocument, menções, resumo
ou texto. Se o software atual divergir, registra `ORIGINAL_SOFTWARE_REQUIRED` em
vez de alegar revalidação contratual atual. Expiração ou `--revoked` bloqueiam
`query`; a auditoria informa `EXPIRED`/`REVOKED` sem reautorizar exibição. O sistema
não consulta um registry externo: o chamador continua responsável por fornecer a
revogação aplicável. Recibos e hashes não substituem política de retenção.

A CLI `query` retorna JSON versionado: origem/referência, PreparedDocument, estados
e falhas, classificação/justificativas, entidades/eventos/qualificadores,
sumário, evidências, A07 e prioridade. A saída contém texto privado: redirecionar
para armazenamento protegido, nunca logs públicos. Nenhuma tela ou API HTTP nova.

```sh
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s47.demo data/s47-demo-UNIQUE
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s47 query data/s47-demo-UNIQUE/run-1
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s47 audit data/s47-demo-UNIQUE/run-1 --revoked
# Para uma admissão autorizada previamente selada pelo operador:
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s47 run data/s47-run-UNIQUE --admission data/admission.json
```

O comando demo cria três textos autorais, sem fontes reais, labels de referência,
direitos retroativos ou dados históricos. Salva admissões e recibos privados e
reabre cada resultado em **outro processo**, bloqueando agentes por spies e
comparando hashes antes/depois. Cada invocação requer diretório novo. Direitos
da demonstração têm validade local explícita de 30 dias, sem redistribuição.

## Critérios, limites e continuidade

| Entrega           | Aceite verificável                                  | Limite                                           |
| ----------------- | --------------------------------------------------- | ------------------------------------------------ |
| Integração mínima | Teste sem A07 e demonstração no StateGraph          | Dados reais PENDING — RIGHTS/INPUTS NOT VERIFIED |
| A07               | Decisões lexicais, referências e falhas testadas    | Cobertura pequena, sem validação científica      |
| A09               | S34 preservado; experimental null/revisão           | Política ordinal experimental pendente           |
| Demonstração      | Três entradas autorais e outro processo sem agentes | Não é aquisição, inferência LLM ou avaliação     |

S48 poderá ampliar recuperação, mantendo consumo comprovado separado da mera
presença. S49 exige autorização própria para LIVE no grafo, jamais por esta API.
S50 pode adaptar a projeção consultiva ao portal sem reprocessamento. S51 depende
das entradas, direitos e governança do Protocolo A, autorizado metodologicamente
conforme instrução do responsável, mas não executado aqui. Protocolo B permanece
condicional; não é bloqueio para a engenharia offline.

Guia NOT FROZEN; HUMAN CALIBRATION PENDING; SCIENTIFIC EVALUATION NOT PERFORMED.
S19 UNRESOLVED, demais gates e resultados S41/S43/S45 preservados. Não se promove
A09 científico, RAG semântico, alertas operacionais ou calibração humana.
