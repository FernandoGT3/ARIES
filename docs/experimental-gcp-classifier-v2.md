# S37-GCP.1 — protocolo prospectivo de citações literais

**IMPLEMENTED / VERIFIED OFFLINE; LIVE EXECUTED / CONTRACT VALIDATION PASSED.**
Sessão de 2026-10-14: três casos sintéticos originais aceitos e reabertos, sem
alterar o protocolo abaixo; VM TERMINATED. [Resultados e limites](development.md#revalidação-live-controlada-v2--s37-gcp1).
O fechamento offline de 2026-10-13 era LIVE REVALIDATION PENDING; não é avaliação
científica nem autorização para dados reais ou nova sessão. Evolução técnica
de [ADR-040/v1](experimental-gcp-classifier-v1.md), FR-003/A05,
NFR-002/004/005/006/007/008/009 e AO-04/AO-05. Sem nova decisão arquitetural:
mesmo port S12, modelo, runtime, transporte e fronteiras científicas. Não integra
S35/S36 nem inicia S37-P. [Evidência](development.md#correção-prospectiva-do-protocolo--s37-gcp1).

## Diagnóstico e opções

A sessão v1 recebeu três HTTP 200, JSON completo e finish_reason=stop. Todos os
objetos de evidência omitiram field e usaram prepared_text como chave; o caso 2
também retornou [0,71) para citação de 76 caracteres. Identidades estavam corretas;
o parser rejeitou corretamente. Não houve falha de transporte ou bug demonstrado
no contrato. Instruções textuais sem exemplos e JSON genérico não garantiram
aderência ao schema; isso é diagnóstico de limitação observada, não prova causal
de que um único ajuste resolverá o comportamento do modelo.

| Opção avaliada | Decisão |
| --- | --- |
| Reforçar nomes/tipos de campos | Adotado: chaves exatas, proibição explícita de offsets e exemplos completos |
| Exemplos sintéticos completos | Adotado: relevant com negação, irrelevant pelo título e abstained; distintos dos três inputs live |
| Schema/constrained decoding | Não adotado nesta versão: suporte documentado no runtime, combinação concreta com modelo/reasoning não exercitada nesta sessão |
| Separar citação de offsets | Adotado: modelo escolhe field/quote; código exige ocorrência literal única e deriva EvidenceSpan |

O [README do commit fixado do llama.cpp](https://github.com/ggml-org/llama.cpp/blob/d81235049384534c167caea52b85a694f6103d14/tools/server/README.md)
documenta JSON estruturado por schema. Mantemos response_format=json_object já
exercitado, sem supor que o schema local seja aplicado pelo servidor. A mudança
prospectiva minimiza mecanismos novos e não assegura sucesso generativo.

## Contrato v2

Pacote próprio [experimental/s37_gcp_v2](../experimental/s37_gcp_v2/__init__.py),
preservando byte a byte os sete módulos v1. Versões:
s37-gcp-classifier-v2, s37-relevance-prompt-v2, s37-final-quotes-v2 e
exact-unique-field-codepoints-v1. Settings/identidade de pesos/runtime continuam
v1; o hash de configuração completo incorpora as versões novas e o prompt.

O JSON final mantém prepared_id, snapshot_sha256, decision, label, reason_code e
evidence. Cada evidência contém **exatamente field e quote**. field é a string
prepared_text ou normalized_title. quote é uma citação não vazia daquele campo.
Não há start/end no formato recebido; enviá-los, mesmo corretos, é erro de schema.
Chave field ausente não é inferida. Respostas v1 não são migradas automaticamente.

O [localizador](../experimental/s37_gcp_v2/protocol.py) exige uma única ocorrência
literal, sensível a caixa, espaços e Unicode, no campo declarado. Nenhum trim,
normalização extra, fuzzy matching, substituição de campo ou escolha da primeira
ocorrência. Busca uma segunda ocorrência a partir de start+1, cobrindo sobreposição.
Mesma citação nos dois campos é permitida se field desambiguar e a ocorrência for
única naquele campo; repetição dentro dele é rejeitada. Contexto mais longo deve
ser escolhido pelo modelo antes da resposta, nunca reparado pelo adaptador.

Offsets são codepoints Python, intervalo semiaberto [start,start+len(quote)).
Depois dessa transformação explícita, o validador v1 é reutilizado para todas as
regras de identidade, labels/motivos, cardinalidade e duplicidade de spans; a
proveniência do resultado recebe versões v2. ClassificationResult, EvidenceSpan,
PreparedDocument e contratos científicos permanecem intactos. Não aceitar saída
malformada é comportamento deliberado, inclusive quando o literal parece plausível.

Erros adicionais: INVALID_EVIDENCE_SCHEMA, EVIDENCE_NOT_FOUND, EVIDENCE_AMBIGUOUS.
Continuam ClassificationError, nunca abstenção nem label negativo. Abstenção
estrutural usa abstained/null/INSUFFICIENT_EVIDENCE; o parser não consegue provar
sua adequação semântica. Literal correto também não prova interpretação científica,
preservação semântica de toda negação ou resistência a prompt injection.

## Plano e procedimento de sessão, com autorização específica

Procedimento preparado antes dos resultados, aplicado na revalidação autorizada
de 2026-10-14. O plano privado já existente foi conferido e reutilizado sem mudança;
os comandos de criação abaixo registram sua preparação original, não instruem
sobrescrever ou regenerar o plano atual. Nova sessão exige nova autorização.

O [runner v2](../experimental/s37_gcp_v2/smoke.py) mantém as três referências de
synthetic.py v1, a ordem, direitos autorais sintéticos, limites e parâmetros:
seed 37, temperature 0, max_tokens 1024, timeouts 5/180 s, input 4000 caracteres,
resposta 128 KiB, stream=false, reasoning_format=deepseek, reasoning_effort=low.
Somente o prompt muda no request. Exemplos são instruções autorais de formato,
não novos casos live, labels de corpus ou alteração dos três textos originais.

Criar plano offline em diretório privado novo, sem chave/rede/VM:

```sh
umask 077
mkdir -m 700 data/s37-gcp1-plan-v1
PYTHONPATH=src:experimental .venv/bin/python -m s37_gcp_v2.smoke > data/s37-gcp1-plan-v1/plan.json
```

Plano registra configuração, hashes dos prompts/requests, localizador, direitos,
inputs e software dos dois pacotes. predecessor_plan_sha256 identifica o plano v1
com os mesmos parâmetros; no fechamento local foi comparado ao plano live anterior.
O runner exige --expected-plan e compara o hash canônico integral antes de I/O.
Mudança posterior de código/configuração exige novo plano prospectivo, nunca
reescrever um plano que já tenha resultados associados.

**No incremento offline original não houve execução live.** Procedimento autorizado
separadamente para a revalidação, sem alterar os parâmetros:

1. Revalidar permissões, faturamento/margem, identidade do guest, serviço, segurança
   e readiness conforme v1; manter orçamento. Iniciar somente a VM existente.
2. Estabelecer deadline global incluindo boot e encerramento, guarda independente
   e finally para túnel/VM. Se já estiver ligada, contar desde o início observado.
   Respeitar o limite autorizado; timer de quatro horas não basta.
3. Abrir túnel privado existente e executar uma única vez, sem tuning/retries:

```sh
PYTHONPATH=src:experimental .venv/bin/python -m s37_gcp_v2.smoke \
  --live --expected-plan data/s37-gcp1-plan-v1/plan.json \
  --key-file "$ARIES_API_KEY_FILE" --output data/s37-gcp1-live-v1
```

4. Reabrir hashes/contratos/referências e comparar por snapshot, não por UUID,
   com o bundle v1 privado. Comparar sucesso de parsing, erros, latência e tokens,
   sem recalcular labels antigos, exigir determinismo generativo ou alegar qualidade.
5. Encerrar túnel e confirmar TERMINATED mesmo em falha/timeout. Recibos operacionais
   ficam separados dos resultados. O runner não liga/desliga infraestrutura.

Diretório de resultados deve ser novo, sob data/, privado 0700; arquivos 0600,
sem overwrite. Zero retries; erros de transporte/autenticação abortam casos
restantes. Não persistir reasoning ou chave. Autorização da sessão anterior não
autoriza a revalidação v2. Nenhum documento real admitido.

## Validação e limites

[Testes v2](../tests/test_s37_gcp_v2.py) complementam os 73 históricos. Cobrem
schema estrito, identidade, campos e citações, Unicode/overlap, offsets indevidos,
abstenção, erros, allowlist, limites, injection como dados, recibos e plano adulterado.
Suíte completa e checks registrados em development. Não é avaliação científica.
S30 READY_FOR_MACHINE_PASSES=NO, S24 PENDING/Ready=NO, P4 parcial/P5 científico
NOT STARTED e S19 UNRESOLVED permanecem válidos; nenhuma promoção automática.
