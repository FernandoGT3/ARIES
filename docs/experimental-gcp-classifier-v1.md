# S37-GCP — adaptador experimental de classificação

**V1 IMPLEMENTED / VERIFIED OFFLINE; LIVE CONTRACT VALIDATION FAILED.**
Fechamento offline original: LIVE PENDING; execução posterior de 2026-10-13
teve três respostas rejeitadas por contrato, preservadas em recibos privados.
Correção prospectiva em [S37-GCP.1/v2](experimental-gcp-classifier-v2.md), sem
alterar este protocolo ou reinterpretar resultados v1. Classificação técnica com entradas
sintéticas, sem avaliação científica, corpus reservado ou uso dos oito S31–S35.
Relaciona FR-003/A05, NFR-001/002/004/005/006/007/008/009/010 e AO-04/AO-05.
[ADR-040](15-decisions.md#adr-040--adaptador-classifier-experimental-em-vm-privada),
[registro de execução](development.md#adaptador-experimental-gcp--s37-gcp).

## Arquitetura e compatibilidade

`experimental/s37_gcp/` implementa o port `Classifier` existente, sem alterar
`PreparedDocument`, `PreparedReference`, `ClassificationResult` ou serviço S12.
`classify(document)` retorna o contrato validado ou lança `ClassificationError`
especializado com código sanitizado. Não aciona baseline, pipeline S35 ou UI S36.
S12 continua baseline de engenharia; o adaptador é outra implementação do mesmo
port, sem substituição automática ou comparação com labels da baseline.

| Arquivo | Responsabilidade |
| --- | --- |
| [config.py](../experimental/s37_gcp/config.py) | Limites, identidade esperada e erros |
| [transport.py](../experimental/s37_gcp/transport.py) | HTTP local autenticado e readiness |
| [protocol.py](../experimental/s37_gcp/protocol.py) | Prompt, envelope e parser estrito |
| [adapter.py](../experimental/s37_gcp/adapter.py) | Port e autorização dos snapshots |
| [synthetic.py](../experimental/s37_gcp/synthetic.py) | Três entradas artificiais prospectivas |
| [smoke.py](../experimental/s37_gcp/smoke.py) | CLI, plano e recibos privados novos |

S35 calcula fingerprints recursivos de arquivos .py em `src/aries`, com caminhos
absolutos. Nenhum arquivo nesse universo muda; o novo pacote fica em `experimental/`
pela definição original do verificador. Não rehash/reescrita de bundles S31–S36.
Somente Python stdlib, sem SDK, dependência, novo banco ou configuração de CI.

## Protocolo e direitos

`s37-relevance-prompt-v1` aplica a fronteira `relevance-guide-v1` decidida em S15:
AMR substantiva pode existir sem keyword; One Health genérico não basta; negação
de um achado não elimina pertinência temática. Conteúdo insuficiente/ambíguo pode
produzir `abstained`/label null. Não cria confiança, eventos, diagnósticos ou alertas.

Entrada autorizada v1 é **somente** um dos três snapshots exatos de synthetic.py,
incluindo fingerprint completo da preparação. O nome sintético sozinho não basta.
São textos autorais artificiais em inglês, preparados com S11 e instante fixo;
sem leitura dos bancos/corpus. A referência preparada conserva identidade,
versão, política e hash do bruto. O plano registra as três referências e a base
de autorização `PROJECT_AUTHORED_SYNTHETIC_INPUTS_ONLY`. Documentos reais exigem
nova revisão explícita de direitos para processamento IaaS, não apenas exibição
local ou licença de metadados. Não há CLI para importar documentos arbitrários.

Instruções ficam em mensagem system; título/corpo são dados JSON em mensagem user.
Sem ferramentas, execução de comandos ou URLs obtidas do documento. Isso limita
efeitos operacionais de prompt injection; não prova imunidade semântica do modelo.

O parser `s37-final-json-v1` aceita somente o objeto final, com campos exatos:
prepared_id, snapshot_sha256, decision, label, reason_code, evidence. Valida
identidade, enumerações, coerência entre motivo/label/decisão, até três spans
únicos, inteiros estritos, limites Unicode e igualdade do literal `quote` ao texto.
`classified` exige evidência; `abstained` pode ter evidência vazia. Motivos:
TOPIC_AMR/relevant, OUT_OF_SCOPE/irrelevant, INSUFFICIENT_EVIDENCE/abstained.
O literal demonstra suporte textual, não prova adequação científica do rótulo.

JSON duplicado, não finito, markdown ou conteúdo adicional é recusado. Não há
reparo nem fallback. `finish_reason` diferente de stop, modelo divergente, tool
call, conteúdo vazio ou contrato inválido são **erros sem ClassificationResult**.
O campo reasoning_content é descartado; nenhum raciocínio interno é persistido.

## Configuração HTTP

Defaults versionados: gpt-oss-20b, endpoint explícito `http://127.0.0.1:8080`,
conexão 5 s, I/O após conexão 180 s, max_tokens 1024, entrada 4000 caracteres,
resposta 128 KiB, temperature 0, seed 37, stream=false. Alterar parâmetros muda
configuration_version derivada de hash, assim como prompt/parser e identidade
esperada de modelo/runtime. A seed não promete determinismo generativo.

Endereço exige IP literal loopback e porta; sem proxy, redirect ou fallback remoto.
Os timeouts são de conexão e operações de I/O, não um deadline total de sessão.
401/403, 429, 500/503, timeout, falha de rede, resposta vazia/oversized e JSON
inválido têm códigos distintos e não revelam bodies/credenciais. **Zero retries de
geração**, inclusive após timeout: não é possível provar que o servidor não gerou.
GET readiness pode ser repetido manualmente e com limite pelo operador.

Suporte de `/health`, `/v1/models`, `/v1/chat/completions`, response_format
json_object e reasoning separado foi conferido na [documentação do commit fixado
do llama.cpp](https://github.com/ggml-org/llama.cpp/blob/d81235049384534c167caea52b85a694f6103d14/tools/server/README.md).
O cliente envia reasoning_format=deepseek e reasoning_effort=low; só usa content
final. Suporte documentado não comprova execução correta com o GGUF na VM.
Não se usa schema/grammar nativo opcional; a validação estrita é local.

A chave é lida de arquivo regular, sem symlink final, do usuário atual e sem
permissões de grupo/outros; formato hexadecimal de 64 caracteres. Nunca entra no
plano, prompt, resultado, hash de configuração ou saída de CLI.

## Uso e operação da VM

Plano offline, sem ler chave ou contactar servidor:

```sh
PYTHONPATH=src:experimental .venv/bin/python -m s37_gcp.smoke
```

A pasta local `aries-gcp-endpoint/` preexiste, não é repositório Git independente
e não integra os novos arquivos versionáveis S37. Seus scripts foram inspecionados
e preservados. Reutilizar `gcp.sh tunnel`: SSH sobre IAP com encaminhamento
`-L 127.0.0.1:8080:127.0.0.1:8080`, não IAP TCP direto para 8080. Não expor servidor.

Procedimento live, **somente após autorização explícita para esta execução**:

1. Confirmar conta/projeto, permissões start/stop/SSH, orçamento e margem de gasto.
   Orçamento e alertas não são teto nem prova de saldo/créditos disponíveis.
2. Ligar somente a VM existente, registrar início; não reprovisionar. Confirmar
   commit d81235049384534c167caea52b85a694f6103d14, digest do binário recompilado,
   GGUF SHA-256 27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901
   e 12109566624 bytes. Confirmar chave local/servidor sem imprimi-la, bind local,
   egress bloqueado, timer de quatro horas e memória disponível/serviço.
3. Estabelecer túnel, aguardar health com polling limitado antes das gerações.
   `readiness()` confirma status ok e alias esperado em `/v1/models`; HTTP sozinho
   **não atesta** o hash do GGUF, runtime nem configuração da VM.
4. Executar uma única sessão abaixo, no máximo três POSTs sintéticos, sem retries.
   Não executar também client_test.py: consumiria requisição fora do plano fixado.
5. Registrar privadamente tempos, memória e estado. **Em finally**, inclusive após
   falha/cancelamento, fechar túnel, parar a VM e verificar TERMINATED. Não depender
   apenas do timer. O cliente Python não administra infraestrutura.

```sh
PYTHONPATH=src:experimental .venv/bin/python -m s37_gcp.smoke \
  --live --key-file "$ARIES_API_KEY_FILE" \
  --output data/s37-gcp-live-v1
```

Esse comando consome um túnel já aberto; não inicia VM. Saída exige diretório novo
sob data/, pai existente, privado 700, arquivos 600. Não sobrescreve experimentos.
Plano antecede chamadas; cada tentativa produz arquivo próprio com UUID, referências,
resultado válido ou erro, duração, conexão/resposta, tokens quando informados e hash.
Falha de autenticação/transporte/limite/servidor aborta os próximos inputs. Falha de
parsing não é ocultada. stdout contém apenas contadores/código sanitizado.

O mesmo result_id S12 identifica documento+método/configuração, não uma tentativa
generativa: arquivos por execução/tentativa impedem sobrescrever saídas divergentes.
Hash do resultado e identidade de configuração são distintos de estabilidade da
saída. Latência HTTP inclui espera e geração, não é medição pura de inferência.
Tempo de carregamento, memória, binário observado e custo dependem de coleta
operacional externa; ausências ficam null/NOT_OBSERVED, nunca zero inventado.

## Verificação e limites

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q tests/test_s37_gcp.py
.venv/bin/mypy src experimental/s37_gcp demo/s36/server.py
.venv/bin/ruff check src tests scripts demo experimental
.venv/bin/ruff format --check src tests scripts demo experimental
.venv/bin/python -m compileall -q src tests scripts demo/s36 experimental/s37_gcp
.venv/bin/python scripts/check_links.py
git diff --check
```

Também executar suíte histórica completa com bloqueio de conexões externas mantido.
Casos sintéticos incluem contratos, abstenção, falhas, Unicode, adulteração, limites,
segredos, injeção, readiness, recibos e separação dos fingerprints. Não constituem
benchmark científico, teste independente de qualidade ou liberação de uso operacional.

S19 UNRESOLVED; S24 PENDING/Ready=NO; guia NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente; OQ-009 aberta;
P4 parcial; P5 científico NOT STARTED. Nenhuma anotação humana, agreement, evaluator,
Wilson, gold/splits/freeze, RAG ou alerta. O sucesso de um probe GCP não promove gates.
