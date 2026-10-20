# S40-P — Plano prospectivo do piloto LLM controlado

Atualização prospectiva S43-P, 2026-10-20: o responsável aceitou até 60 minutos
acumulados de VM ligada e elevou o teto da operação para US$ 5. O dossiê propõe
20 minutos para ensaio sem geração e 40 para piloto, com reserva de shutdown
incluída em cada fase, três gerações totais e zero retries/fallback.
Esses limites substituem a proposta de vinte minutos apenas para a nova operação;
não alteram sessões históricas. Os dossiês foram posteriormente aprovados:
retomada com 13 minutos reservados para sessão externa, 20 de ensaio e 27 de piloto.
Ensaio abortou em SSH/IAP antes de geração; desligamento confirmado. LIVE PENDING;
nova execução exige plano e autorização próprios, não reaproveitamento do consumido.
[Evidências atuais](development.md#preparação-operacional--s43-p).
As seções seguintes preservam o planejamento original S40.

Versão documental 1, 2026-10-17. **Plano IMPLEMENTED / VERIFIED LOCALLY;
execução PLANNED / LIVE NOT AUTHORIZED.** Não é plano executável congelado,
autorização financeira, implantação nem avaliação científica.

## 1. Objetivo e escopo

Preparar uma futura comparação técnica entre a baseline e o adaptador v2 sobre
snapshots sintéticos integrais idênticos, com direitos, identidade, limites e
encerramento verificáveis. Sucesso significa compatibilidade técnica observada,
não superioridade do LLM. Esta entrega apenas audita código/documentação e define
condições; não cria admissões, planos privados, resultados ou infraestrutura.
FR-003/010, NFR-001/002/004/005/006/007/008/009/010, RR-002/006, AO-04/AO-05.

## 2. Baseline técnica e predecessores

Auditoria local: branch `main`, HEAD e referência local `origin/main`
`28b0948d7397132c9c7cd692f3cbf2ce2038d17e`, índice e working tree inicialmente
limpos, divergência local 0/0. Remoto configurado: FernandoGT3/ARIES no GitHub.
Não houve fetch, consulta ao CI, acesso administrativo GCP ou reabertura de corpus.
O histórico local contém a publicação documental `28b0948` e S39-P `d1c7e9b`;
o registro anterior de Quality não constitui nova verificação remota nesta sessão.

Fontes de verdade: [AGENTS](../AGENTS.md), [arquitetura](../ARCHITECTURE.md),
[README](../README.md), [ADRs](15-decisions.md), [roadmap](14-roadmap.md),
[avaliação](10-evaluation.md), [desenvolvimento](development.md),
[rastreabilidade](traceability.md), [estratégia LLM](07-llm-strategy.md),
[tarefa](classification-task-v1.md), [protocolo humano](classification-annotation-protocol-v1.md),
[preparação científica](scientific-classification-preparation-v1.md),
[modelo de dados](09-data-model.md), [segurança](11-security-privacy.md) e
[governança](reviewer-presentation-and-human-governance-v1.md).
Estados gerais antigos OPEN/TBD não reabrem decisões posteriores S15/S17/S29.

| Predecessor | Evidência documental existente | Limite |
| --- | --- | --- |
| [S37-GCP v1](experimental-gcp-classifier-v1.md) | Três HTTP 200; zero contratos aceitos | Evidências sem field; caso 2 também com offset incompatível; não revalidar retroativamente |
| [S37-GCP.1 v2](experimental-gcp-classifier-v2.md) | Três resultados sintéticos aceitos/reabertos, zero retries; sessão 14/10/2026 encerrada | Não demonstra qualidade científica nem estado atual do guest |
| [S39-P](experimental-classifier-comparison-v1.md) / ADR-043 | Baseline real, SIMULATED, HISTORICAL_REPLAY, plano/hash, direitos e consulta independente | Registro fechado sem executor LIVE |

Reutilizáveis: Preprocessor S11, RawDocument/PreparedDocument/PreparedReference,
Classifier/ClassificationResult/EvidenceSpan S12, RuleBaselineClassifier,
RightsRecord S15, hashing/I/O privado S39, adapter/parser v2 e transporte SSH/IAP.
Não recriar essas camadas. Não há nova ADR nesta entrega: a integração futura
necessita especificação/versionamento compatível e revisão própria; não se altera
ADR-043 nem se apresenta `LIVE` como valor já aceito pelo registry.

## 3. Inventário de prontidão

“Histórico” abaixo significa evidência registrada em
[development](development.md#revalidação-live-controlada-v2--s37-gcp1), não observação
atual da VM. “Alteração” distingue software de confirmação/configuração futura.

| Componente | Estado verificado | Lacuna | Necessita alteração? | Bloqueia live? |
| --- | --- | --- | --- | --- |
| Modelo/pesos | GGUF integral observado historicamente | Reconfirmar tamanho/hash no guest | Não nos pesos; novo atestado | Sim |
| Runtime | Build/binário histórico identificado | Revalidar executável carregado e parâmetros efetivos | Não se idêntico | Sim |
| Adapter v2 | Código com parser literal e três referências exatas | Compatibilidade do snapshot/Python e transporte futuro | Não no parser; integração pendente | Sim |
| S39-P | Registry fechado; LIVE_BLOCKED não constrói transporte | Executor/proveniência LIVE, autorização e supervisão não implementados | Sim, tarefa separada versionada | Sim |
| Preparação S11 | Serviço e snapshots integrais existentes | Reabrir admissão autorizada e verificar lineage | Não no serviço; novo dossiê | Sim |
| Direitos S15/S39 | RightsRecord por raw/prepared; notas S39 proíbem live | Nova evidência específica de processamento IaaS | Novo registro, sem apagar anterior | Sim |
| Infraestrutura GCP | Sessão histórica terminada; receita existente | Estado atual, permissões, segurança, memória e stop não consultados | Revalidação; sem provisionamento | Sim |
| Deadline/shutdown | Guarda privada exercida historicamente; timer 4h | Supervisão reutilizável/verificável não garantida por S39 | Integração/testes offline em tarefa própria | Sim |
| Orçamento | Método abaixo; taxa atual/total não verificados | Teto USD, margem e custos acessórios aprovados | Preencher/aprovar | Sim |
| Autorização | Somente planejamento autorizado | Aprovação vinculada ao plano final e entradas | Registro humano específico | Sim |

## 4. Entradas elegíveis

| Categoria | Candidatura | Condições e exclusões |
| --- | --- | --- |
| A — fixtures autorais novas | Condicional; fora da primeira proposta mínima | Autoria, ausência de dados pessoais, raw/prepared/direitos/autorização; novas fixtures não passam automaticamente nas allowlists atuais |
| B — três snapshots históricos S37-GCP.1 | Candidatos preferenciais, nenhum aprovado aqui | Reabrir exatamente as três referências, mesma ordem; verificar admissão S39 e novo direito live; replay anterior não autoriza nova geração |
| C — documentos reais públicos | Excluídos desta primeira proposta | Exigiriam tarefa própria, licença por artefato, conteúdo sensível, transmissão IaaS, finalidade/região/retenção e eventual protocolo científico |
| D — oito funcionais e 60 reservados | Bloqueados | Os oito são demonstração funcional; os 60 são calibração/desenvolvimento, não gold/holdout; nenhum uso por proximidade em disco |

Proposta mínima: somente os três B, uma chamada por snapshot, sem quarto caso
S39 (céu azul), sem exemplos C01–C20 da preparação científica, sem casos extras de
readiness generativa. A autorização S37 anterior terminou com aquela sessão.

## 5. Direitos e exclusões

Antes de admitir cada input, exigir RawDocument verificável, versão única,
PreparedDocument persistido, PreparedReference integral, hashes raw/prepared,
origem/finalidade explícitas, ausência de corrupção/exclusão e elegibilidade atual.
O snapshot inclui created_at, transformações, Unicode e runtime; não basta mesmo
texto. Reabertura sob Python incompatível bloqueia, sem editar o snapshot antigo.

[inputs.py](../extensions/s39_p/inputs.py) usa dois RightsRecord por item e declara
`No live inference, scientific or human study use.` Esses registros não autorizam
o piloto. Produzir futuramente nova evidência/autorização explícita para os mesmos
artefatos, com histórico/predecessor preservado; não editar silenciosamente os
rights antigos para remover a restrição. A compatibilidade do novo dossiê será
parte do incremento de integração, não uma migração implícita de S39.

[RightsRecord](../src/aries/annotation/rights.py) não contém campo de expiração nem
permissão cloud específica. Não inventar flags existentes: registrar finalidade,
IaaS/região e limites na evidência e na autorização externa vinculada ao plano.
Revalidar vigência, revogação e condições dos termos imediatamente antes de cada
método e da consulta. Permissões desconhecidas/negadas, restrição textual conflitante
ou prazo aplicável vencido bloqueiam. `internal_allowed` sozinho não libera live.
Redistribuição continua separada e não concedida pela proposta. Contrato validado
não autentica declarante nem substitui julgamento competente sobre os direitos.

## 6. Métodos e proveniências

| Método planejado | Entrada e saída | Implementação atual |
| --- | --- | --- |
| RULE_BASELINE / EXECUTE | Snapshot integral; resultado próprio, rule-baseline-v1 / rules-pt-en-v1 | Existente; executar offline antes do boot em futura sessão autorizada |
| LLM_EXPERIMENTAL / LIVE | Mesmo snapshot; adapter v2; resultado S12 ou falha própria | Proposta sem executor/valor LIVE no registry S39 atual |
| SIMULATED | Adapter/parser reais com transporte artificial | Regressão offline, nunca consumo/resultado live |
| HISTORICAL_REPLAY | Resultado anterior e tempos originais | Não gera nova inferência nem comprova estado atual do modelo |

[methods.py](../extensions/s39_p/methods.py) revalida descritores por igualdade exata.
Não passar LIVE na CLI atual, injetar transporte para contornar LIVE_BLOCKED ou
reclassificar um recibo simulado como live. A tarefa futura deve manter leitura de
recibos antigos e diferenciar proveniência nova com testes, sem alterar o método
científico ou a baseline. Falhas de um método não viram resultados do outro.
Não truncar, traduzir, preparar novamente ou completar texto entre os métodos.

## 7. Configuração candidata

Todos os valores históricos a seguir provêm do registro S37-GCP.1 e do código
versionado, não de consulta nova ao guest. Reutilização é candidata; configuração
**autorizada/congelada: PENDING**. Não instalar/recompilar/redimensionar para
corrigir divergência durante a sessão futura.

| Campo | Histórico / candidato principal | Confirmação pendente |
| --- | --- | --- |
| Modelo/alias | gpt-oss-20b; GGUF MXFP4 da ggml-org | Alias HTTP não comprova pesos |
| Revisão de origem esperada | ef9b12f2ff56c69cf32153a02784e7a3c88bf524 | Referência da conversão, não GGUF original da OpenAI |
| GGUF tamanho/SHA-256 | 12109566624 bytes; `27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901` | Medir novamente |
| Runtime | llama.cpp 0.6.0-dev, build 11429; commit `d81235049384534c167caea52b85a694f6103d14` | Disco e executável carregado |
| SHA-256 binário guest | `8b78022d1ac134110e707d87dc9b5087425e32585607ee60474b717759c43cb4` | Recompilação não herda esse digest |
| Serviço | Contexto 32768; threads 8; GPU layers 0; parallel 1 | Flags efetivas/memória/contexto antes de gerar |
| VM | aries-llm / us-central1-a / aries-llm-dev; e2-standard-8, CPU 8 vCPU/32 GiB | Identidade, região us-central1 e estado atuais |
| Disco | Receita: boot pd-balanced 80 GB com modelo persistente | Tipo/tamanho realmente anexados e tarifa não reobservados |
| RAM histórica | Total 33646981120 bytes; disponível antes 21745885184; MemoryPeak 23379800064 | Peak inclui cache/cgroup; não é mínimo garantido nem RSS |
| Transporte | Loopback local/guest porta 8080, SSH/IAP, Bearer em arquivo privado | Disponibilidade da porta e chave sem exposição; sem trocar endpoint silenciosamente |
| Adapter/parser/localizador | s37-gcp-classifier-v2 / s37-final-quotes-v2 / exact-unique-field-codepoints-v1 | Fingerprints de software prospectivos |
| Prompt | s37-relevance-prompt-v2; SHA histórico `b0eceb0500cd5b496be97561fedb994bf64562b6d725c7aa0ad34f550b8f9df3` | Recalcular sob runtime aprovado; exemplos incluem identidade preparada |
| Configuration ID histórico | `bb01084f95b4756f823e56ef5ea50bc1f7ce723cfd18daf06fbc15591cd64864` | Recalcular; novo plano/software tem âncora própria |
| Request | temperature=0, seed=37, max_tokens=1024; stream=false | Candidato sem tuning |
| Formato | json_object; reasoning_format=deepseek; reasoning_effort=low | Não equivale a constrained JSON schema |
| Top-p/top-k/stop sequences | Não enviados pelo cliente | Defaults efetivos do runtime não documentados aqui; registrar antes do freeze sem inventar valores |
| Finalização | Parser exige finish_reason=stop | length/truncamento é falha, sem continuação |
| Limites cliente | Connect 5 s; read 180 s; título+corpo ≤4000 caracteres; resposta ≤131072 bytes | Read timeout é de I/O, não deadline global |

O código canônico de configuração v2 importa Settings de
[s37_gcp/config.py](../experimental/s37_gcp/config.py); não há config.py próprio v2.
[protocol.py](../experimental/s37_gcp_v2/protocol.py) liga prompt, versões, settings,
pesos/runtime esperados ao configuration_id. Consultar também a
[receita GCP](../aries-gcp-endpoint/README.md), sem executar comandos de criação,
instalação, download, resize, unlock-egress ou remoção descritos nela.

## 8. Plano, manifesto e hashes prospectivos

Template conceitual **não consumível pela CLI atual**, sem dados reais; null ou
lista vazia em requisito obrigatório significa NO-GO. Não é novo schema aprovado.

```json
{
  "specification": "s40-p-documentary-draft-v1",
  "state": "PLANNED / LIVE NOT AUTHORIZED",
  "pilot_id": null,
  "authorization_reference": null,
  "authorized_by": null,
  "authorized_at": null,
  "inputs": [],
  "method_registry_version": null,
  "methods": ["RULE_BASELINE", "LLM_EXPERIMENTAL"],
  "llm_provenance_proposed": "LIVE",
  "protocol_version": "s37-relevance-prompt-v2",
  "configuration_sha256": null,
  "software_fingerprints": null,
  "budget_max_usd_approved": null,
  "safety_margin_usd_approved": null,
  "limits_approved": null,
  "deadline_utc": null,
  "watchdog_evidence": null,
  "shutdown_owner": null,
  "plan_sha256_expected": null
}
```

Cada item de inputs deverá conter: snapshot_id/version, RawDocument e
PreparedReference exatos por referência privada, raw_sha256, prepared_sha256,
source, rights_reference/hash, eligibility, inclusion_reason, authorization_reference,
method, protocol_version e ordem. Nenhuma seleção por glob/diretório. Manifesto
privado guarda vínculo ao plan_sha256; não colocar esse hash dentro do payload que
é usado para calculá-lo, evitando autorreferência circular.

Sequência futura: materializar entradas/direitos autorizados → fixar software,
configuração efetiva, ordem, políticas e limites → serializar payload canônico
usando fingerprint existente → calcular SHA-256 → aprovação externa vinculada ao
hash esperado → executar somente se aprovação/hash/artefatos concordarem. IDs da
aprovação podem ser reservados no payload; assinatura/decisão final fica separada.
Recibos ligam plano, aprovação, inputs, direitos, requests finais, resultados e
hashes dos arquivos. Alteração material exige novo plano/hash/aprovação antes de
novas respostas, nunca reescrita de plano associado a resultados.

Hash lógico segue a separação S39: inclui snapshot integral, métodos/versões,
configuração, direitos, estados e hashes dos resultados; exclui somente pasta,
UUID/tempos da nova execução conforme contrato futuro explicitamente testado.
O recibo completo conserva esses tempos. Não retirar created_at do snapshot nem
prometer determinismo de geração por temperature=0/seed fixa. Hash não é assinatura
nem autorização. Runner futuro rejeita incompatibilidade antes de construir transporte.

## 9. Orçamento prospectivo

**Estimativa total INCOMPLETE; orçamento máximo autorizado PENDING.** Nenhuma
consulta ao Billing, preços atuais ou créditos nesta auditoria local. O registro
histórico de 14/10/2026 cita US$0,26804568/h para e2-standard-8 em Iowa, com
[tabela oficial](https://cloud.google.com/products/compute/pricing/general-purpose).
É referência histórica, não tarifa verificada para a nova sessão nem estimativa
atual garantida. Não utilizar esse número isolado para liberar GO.

```text
compute = billed_compute_hours × applicable_hourly_rate
session_total = compute + incremental_storage + network_ip + other_applicable_charges
conservative_bound + approved_safety_margin <= approved_max_usd
```

| Parcela | Método / evidência futura | Estado |
| --- | --- | --- |
| Compute | Tarifa USD por região/tipo/modalidade, fonte e data; tempo faturável incluindo boot, carga, geração e stop | Tarifa atual pendente |
| Disco | Identidade, capacidade e tarifa mensal rateada; separar custo já recorrente de acréscimo causado pela sessão | Sem provisionamento adicional; cobrança persistente não é zero por VM desligada |
| IP/rede | Tipo de IP, tempo atribuído, tráfego e tarifas aplicáveis | Limite financeiro conservador pendente |
| Outros | Tributos/câmbio quando aplicáveis e encargos identificados | Não presumir isenção |
| Créditos/descontos | Evidência atual ou declaração explícita registrada distintamente | Não herdar declaração financeira da sessão anterior |
| Gasto efetivo | Export/relatório administrativo posterior autorizado, período e atraso de faturamento | Não observado; não igualar à estimativa |

Responsável financeiro aprova teto em USD e margem numérica antes do boot. Sem
consulta de gasto em tempo real, só proceder com limite conservador completo,
pré-aprovado, controlado por duração/recursos fixos; se não for possível limitá-lo,
NO-GO. Se durante a sessão o limite se tornar incerto, interromper e desligar.
Orçamento GCP histórico de R$100/mês e alertas não são saldo ou corte automático;
não serão alterados. Tokens medem consumo do modelo, não preço de API por token.

## 10. Limites de inferência a aprovar

| Campo obrigatório | Proposta conservadora | Aprovação |
| --- | --- | --- |
| Orçamento máximo USD / margem USD | Valores null até custos acessórios/tarifas serem apurados | PENDING |
| Tempo global / VM ligada | Até 1200 s desde pedido inicial de start até confirmação TERMINATED | PENDING |
| Reserva de encerramento | 300 s; disparar stop até t0+900 s | PENDING; latência de stop não garantida |
| Inputs / gerações | Até 3 B / até 3 POST de geração totais | PENDING |
| Concorrência / ordem | Serial, ordem original dos três snapshots; baseline offline antes do boot | PENDING |
| Contexto / saída por chamada | 32768 / 1024 tokens | PENDING |
| Teto de prompt proposto | Até 31744 tokens por chamada, incluindo template/system/examples; além do limite 4000 caracteres | PENDING; tokenização real sem geração antes da chamada |
| Teto agregado proposto | Até 95232 tokens de entrada + 3072 saída = 98304; orçamento planejado concreto deve registrar soma exata de prompts + 3072 | PENDING; não é previsão de uso |
| Timeout de transporte | Connect 5 s / read 180 s | PENDING |
| Limite absoluto por tentativa | Proposta 185 s, imposto por supervisor independente do timeout de socket | PENDING; integração/teste ausentes |
| Deadline absoluto | UTC null, calculado e aprovado na abertura; relógio monotônico para duração | PENDING |
| Retries / fallback / reparos | 0 / 0 / 0 | PENDING de incorporação ao plano final |
| HTTP de readiness | Proposta até três GET: rejeição sem chave, health e models autenticados; nenhum probe de geração adicional | PENDING |
| Shutdown | Sucesso, falha fatal ou limite; stop antecipado e confirmação administrativa | PENDING de prova operacional |

Tokens históricos 1436/1440/1450 de entrada não substituem contagem futura.
Se não for possível verificar token fit do request completo sem geração, bloquear;
não truncar para caber. Antes de cada POST exigir tempo restante para 185 s,
validação e reserva de shutdown; o cutoff real pode ser anterior a t0+900.
Latência, tokens e custos só serão observados futuramente; null não significa zero.

## 11. Critérios de interrupção

Política proposta: fail-closed. Não iniciar se faltar autorização, direito vigente,
configuração/identidade aprovada, orçamento, deadline, plano/hash, supervisor,
permissão de stop ou garantia operacional razoável de encerramento. VM esperada
TERMINATED; RUNNING externo exige esclarecer titularidade/tempo de start antes de
assumir, nunca reiniciar a contagem de uma sessão já ligada.

| Ocorrência | Ação proposta |
| --- | --- |
| JSON/schema/field/quote inválido, evidência ausente/ambígua, finish_reason inadequado | Registrar INVALID_RESPONSE, sem resultado; somente continuar ao próximo input se política de falha isolada foi aprovada antes; proposta permite essa continuidade dentro dos limites |
| Abstenção válida | Resultado técnico válido, label null; não retry nem negativo |
| Timeout, transporte, HTTP inesperado, 401/403/429/5xx, endpoint/runtime indisponível | Falha operacional; encerrar sessão, sem retry/fallback |
| Hash/identidade divergente, direitos revogados, erro inesperado de software | Invalidar lote, interromper imediatamente; preservar tentativas anteriores sem recibo de sucesso |
| Deadline, chamadas/tokens excedidos, orçamento em risco | Cancelar novas chamadas e a corrente, solicitar stop |
| Pressão de memória/OOM, swap inesperado, serviço reiniciado ou perda de supervisão | Interromper; não redimensionar, reiniciar ou reduzir contexto |
| Vazamento de conteúdo/chave, bind público, egress divergente | Incidente; cessar tráfego, desligar; logs sanitizados, sem apagar evidências |
| Stop falhou / TERMINATED não confirmado | Incidente operacional aberto; escalonar ao responsável, continuar confirmação administrativa limitada sem novas gerações |

Limiares de memória e intervalo de observação devem ser numéricos no plano final,
aprovados após capacidade local/documental e preflight; ausência bloqueia GO.
Fechar socket não prova cancelamento no servidor. Supervisor precisa encerrar a
requisição local e solicitar parada da VM/serviço conforme autorização, sem depender
de o processo gerador cooperar. Nenhuma falha autoriza outra geração do mesmo caso.

## 12. Segurança, privacidade e proveniência

Endpoint só loopback; SSH/IAP e OS Login, autenticação Bearer obrigatória. Conferir
binding real, firewall sem porta do modelo pública, egress bloqueado, privilégio
mínimo, chave local regular/privada e chave guest protegida, sem imprimir conteúdo.
Nenhum segredo em argumentos versionáveis, nenhum texto privado no Git/journal,
nenhum download durante inferência ou envio a SaaS alternativo. Conteúdo de entrada
é dado não confiável, sem ferramentas/comandos ou URLs executáveis pelo modelo.

Versionáveis: este plano, referências públicas de software/modelo e relatório
sanitizado agregado. Privados: manifesto, autorização identificada, direitos,
requests/respostas finais, resultados, hashes por input, recibos e logs operacionais.
Usar diretório novo sob data ignorado pelo Git, 0700/0600, criação exclusiva,
sem symlinks/traversal; nenhuma cópia para frontend. Raciocínio interno não será
persistido. Tempo de retenção/acesso aos recibos deve constar da autorização;
não criar política universal de descarte ou apagar históricos.

## 13. Preflight futuro

Conferir working tree/índice, revisão aprovada e fingerprints de software; tirar
inventário dos artefatos protegidos sem expor textos. Reabrir inputs/direitos e
plano exatos, contagem/ordem, critérios de exclusão e compatibilidade Python.
Conferir orçamento/limites/assinatura ou referência de autorização pelo responsável.

Em consulta administrativa então autorizada: projeto/zona/VM existentes, estado
TERMINATED, faturamento ativo sem bloqueio, permissões get/start/stop/OS Login/IAP,
recursos/tarifas e ausência de sessão concorrente. Validar scripts existentes e
credencial sem exibir segredo; preparar supervisor independente, stop em finally,
watchdog e canal de incidente antes do boot. Não usar `client_test.py`: geraria
chamada adicional fora do manifesto. Esta seção não autoriza executar o preflight
cloud nem os scripts agora.

## 14. Procedimento de execução futura

| Fase | Ações futuras | Evidência de saída / bloqueio |
| --- | --- | --- |
| 0 — aprovação | Resolver integração, entradas, direitos, custos, limites e autorização específica | Plano/hash e decisão humana; qualquer pendência = NO-GO |
| 1 — preflight | Aplicar seção 13; executar baseline autorizada offline sobre snapshots exatos | Resultado independente; hashes e supervisão pronta |
| 2 — inicialização | Start somente existente, timestamp t0; guest/modelo/binário/memória/firewall/timer; túnel privado e readiness autenticado | Atestação observada versus esperada; divergência encerra |
| 3 — inferência | Uma chamada serial por item autorizado; registrar tentativa própria; revalidar direitos/hash/tempo antes de cada uma | Máximo três tentativas, zero retry; classificação S12 ou falha |
| 4 — encerramento | Aplicar seção 15 mesmo diante de exceção, timeout ou interrupção | TERMINATED confirmado ou incidente explícito |
| 5 — revalidação offline | Reabrir resultados sem modelo; hashes/lineage/contratos/spans, comparação descritiva e preservação | Relatório verificável; nunca reparo retroativo |

Nenhum comando de boot executável é fornecido neste plano. A receita existente
não representa permissão para executar todos os seus subcomandos. A inicialização
não deve ser disparada por importar módulo, ler plano ou consultar resultado.

## 15. Shutdown e verificação

1. Bloquear novas chamadas ao concluir ou atingir condição de interrupção.
2. Cancelar chamada corrente quando necessário; registrar estado/motivo e tempos.
3. Fechar túneis pertencentes à sessão e solicitar stop via controle administrativo
   independente do túnel; execução em finally e guarda externa ao runner.
4. Consultar operação e VM até TERMINATED, dentro da reserva. STOPPING não é sucesso.
5. Registrar UTC e duração monotônica conservadora desde pedido inicial de start,
   não somente desde readiness; registrar stop solicitado, finalizado e confirmado.
6. Conferir portas/túneis locais fechados e recursos remanescentes (disco/IP), sem
   apagar ou reprovisionar recursos. Preservar recibos privados, inclusive falhas.
7. Se a confirmação ultrapassar limite ou falhar, reportar imediatamente incidente,
   responsável e estado desconhecido; não declarar custo cessado nem sessão aprovada.

Manter aries-auto-stop de quatro horas como defesa adicional, nunca como controle
suficiente dos 20 minutos. Guarda local independente deve disparar stop antecipado
(t0+900 s proposto), sobreviver à falha do runner e ter credenciais/permissões
válidas. Testes offline de exceção/timeout/interrupção e verificação do watchdog
precedem GO. Nenhum software pode garantir resposta do provedor em prazo fixo;
reserva, escalonamento e incidente tornam essa limitação explícita.

## 16. Critérios técnicos de aceitação

Para cada tentativa, verificar transporte autenticado/HTTP 200, envelope JSON sem
chaves duplicadas, conteúdo final, identidade exata, versões/configuração e contrato
ClassificationResult. No v2 cada evidência contém field/quote; ocorrência literal
única no campo declarado gera offsets Unicode semiabertos. Citação ambígua/ausente,
offset enviado pelo modelo ou campo ausente não serão reparados. Validar hashes,
labels/motivos e integridade do resultado com referência preparada integral.

Registrar separadamente: sucesso técnico classificado, abstenção válida,
INVALID_RESPONSE, timeout, autenticação, transporte, infraestrutura e bloqueio por
autorização. Campos de causa detalham estados existentes sem inventar enums aceitos
pelo S39. Denominador inclui três previstos, tentativas feitas e não executadas.

Fechamento técnico bem-sucedido exige três tentativas autorizadas, três resultados
válidos (abstenções permitidas e separadas), reabertura independente, proveniência
LIVE compatível, comparabilidade exata, históricos preservados, limites cumpridos
e TERMINATED confirmado. Falhas preservadas podem demonstrar comportamento de erro,
mas não satisfazem esse sucesso completo. Erro de um método não apaga o outro;
sem dois resultados válidos, NOT_COMPARABLE. Concordância não equivale a acerto.

## 17. Checklist GO / NO-GO

Papéis abaixo são responsáveis propostos pela confirmação; não pessoas aprovadas
nem assinaturas já recebidas. Todos os itens são obrigatórios para a futura sessão.

| Nível / critério | Evidência exigida | Responsável | Estado atual | Impacto se ausente |
| --- | --- | --- | --- | --- |
| A — integração LIVE versionada | Registry/executor/verificador compatíveis e testes offline, históricos legíveis | Engenharia | BLOCKED, ausente | Não construir transporte |
| A — identidades/configuração | Hashes software/prompt/modelo/runtime, defaults efetivos e token fit | Engenharia/operador | PENDING revalidação | Não inferir |
| A — integridade/isolamento | Raw/prepared exatos, baseline original, leitura independente, fingerprints protegidos | Engenharia | PENDING por sessão | Não executar métodos |
| B — orçamento | Tarifa atual, estimativa completa, teto USD e margem aprovados, faturamento ativo | Responsável financeiro | PENDING | Não ligar VM |
| B — operação limitada | Deadline, timeouts, tokens/calls, observação de recursos, watchdog, finally/stop testados | Operador GCP | PENDING | Não ligar VM |
| B — infraestrutura segura | Estado/identidade/permissões, chave, bind/firewall, memória e encerramento | Operador GCP | Somente histórico | Não iniciar/continuar |
| C — elegibilidade/direitos | Três referências exatas, direitos atuais por artefato, autorização IaaS e exclusões | Responsável pelos dados | PENDING; direitos S39 proíbem live | Não transmitir |
| C — privacidade/retenção | Destino privado, controle de acesso e período aplicável definidos | Responsável pelos dados | PENDING | Não criar resultados reais |
| D — sessão específica | Aprovação explícita vinculada ao hash, entradas, limites e validade temporal | Responsável pelo projeto | NOT AUTHORIZED | Não executar live |

GO é conjunção A+B+C+D; a confirmação pós-boot da identidade do guest é um gate
adicional antes do primeiro POST. Valores do guest não observáveis com VM desligada
são expectativas congeladas com regra de abortar ao divergir, não observações
antecipadas. Estado corrente: **PLANNED / LIVE NOT AUTHORIZED**.

## 18. Decisões pendentes

- Tarefa de evolução prospectiva da integração S39, sem flexibilizar contratos
  históricos; definir schema/registry LIVE, evidência observada e supervisor testado.
- Referências B concretas e compatibilidade Python, novo dossiê de direitos/autorização.
- Valores efetivos não enviados de sampling/stop, tokenização e fingerprints finais.
- Tarifas/custos acessórios, teto/margem USD, autoridade financeira e faturamento atual.
- Limites finais, deadline, thresholds de recursos, retenção e responsável por incidentes.
- Aprovação experimental específica após plano final; nenhuma aprovação científica inferida.

## 19. Evidências esperadas

Dossiê futuro privado: plano/hash esperado/aprovação; manifesto e direitos atuais;
inventário pre/post; identidade esperada e atestação observada do guest/runtime/GGUF;
parâmetros efetivos; baseline e tentativas LIVE separadas; JSON final e códigos de
erro sanitizados; request hash; ClassificationResult/hash ou null; timestamps,
latência, tokens quando reportados e método de medição de recursos; recibo ligando
ordem/membership/arquivos; shutdown e confirmação TERMINATED; custo estimado versus
faturado ou desconhecido; verificação offline independente e incidentes.
Não registrar chain-of-thought, secrets ou payloads em logs públicos. Falhas parciais
continuam preservadas, sem fabricar recibo completo; arquivos históricos imutáveis.

## 20. Restrições científicas

Não calcular accuracy, precision, recall, F1, sensibilidade epidemiológica,
superioridade, qualidade clínica ou robustez geral contra prompt injection.
Não executar evaluator, humanos, agreement, Wilson, gold/splits/freeze, alertas,
RAG ou novos agentes. Avaliação depende de referência independente, corpus permitido,
guia/governança e [protocolo científico](scientific-classification-preparation-v1.md).
Fixtures de engenharia já expostas não são holdout independente.

Preservar: S19 UNRESOLVED; S24 PENDING/Ready=NO; Label Guide NOT FROZEN;
S28 NO_ELIGIBLE_WINNER; S29 modelo inicial decidido; S30 READY_FOR_MACHINE_PASSES=NO;
A07 pendente; OQ-009 aberta; P4 parcial; P5 científico NOT STARTED.

## 21. Continuidade

Revisar este plano localmente. Em tarefa separada, implementar/testar somente a
lacuna técnica prospectiva de LIVE/supervisão e reabertura, preservando v1 e
allowlist, sem ligar VM. Depois completar dossiê privado, orçamento/limites e
aprovação específica vinculada ao hash. Só então autorizar sessão controlada,
com preflight, evidências e shutdown. Publicação documental é tarefa separada.
Nenhuma autorização anterior se estende automaticamente a esse piloto.
