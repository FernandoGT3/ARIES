# S43-P — Evidência manual sanitizada de recuperação SSH/IAP

2026-10-20. Este registro preserva o diagnóstico manual posterior ao ensaio
operacional abortado do S43-P. Ele é um checkpoint documental independente dos
commits de preparação (`9e05d1d`) e da correção offline (`bb6e517`). Não é uma
autorização de sessão, plano LIVE, recibo S41, nem evidência de inferência.

## Escopo e proveniência

O material bruto permanece privado em `aries_s43_recuperacao/aries_s43a_*` e não
integra o Git. A síntese abaixo foi produzida a partir do resumo administrativo
sanitizado e da confirmação manual do operador. Ela não inclui contas, caminhos
locais, chaves, tokens, payloads, logs de guest, políticas IAM completas ou
respostas do modelo.

Os scripts auxiliares versionados são [pré-flight administrativo](../aries_s43_recuperacao/01_preflight_readonly.sh)
e [inspeção do guest](../aries_s43_recuperacao/02_guest_health_readonly.sh).
Suas instruções e limites estão em [LEIA-ME](../aries_s43_recuperacao/LEIA-ME.txt).
São somente leitura e não substituem SessionControl, watchdog, plano/hash ou
autorização específica. Saídas geradas continuam privadas por allowlist local.

## Fatos observados

| Observação | Estado preservado | Limite |
| --- | --- | --- |
| Pré-flight administrativo | Identidade histórica da VM conferida; estado observado como `TERMINATED`; OS Login habilitado e regra IAP/SSH registrada | Consulta administrativa não demonstra boot ou SSH pronto |
| SSH/IAP posterior | Conectividade validada manualmente | Não mede uma sessão S43-P supervisionada |
| Serviço SSH | `ssh.service` ativo no guest durante a inspeção manual | Não prova o instante em que ficou disponível após boot |
| Serviço do modelo | `aries-llm.service` disponível durante a inspeção manual | Não valida nova identidade do runtime/peso para S41 |
| Endpoint | `/health` respondeu HTTP 200; `/v1/models` autenticado identificou `gpt-oss-20b` | Nenhum endpoint de geração foi chamado |
| Inferência S43-P | Não executada | Não há resultado, token, classificação ou avaliação científica |
| Encerramento | O ensaio S43-P anterior preserva confirmação administrativa de `TERMINATED` | O diagnóstico manual não reescreve recibos anteriores |

## Interpretação limitada

O ensaio supervisionado anterior observou `RUNNING` seguido de falha SSH/IAP antes
de guest ou geração. A disponibilidade posterior dos serviços é consistente com a
hipótese de prontidão tardia de SSH durante boot. Não prova, isoladamente, que toda
falha 255 teve essa causa nem elimina possíveis falhas futuras de IAP, autenticação
ou rede.

A correção documentada em [controle operacional S42-P](gcp-operational-control-v1.md)
passou a compartilhar o orçamento de boot entre estado da VM, SSH/IAP e health,
sem retries de geração. Ela foi verificada offline; a revalidação operacional exige
novo plano, hash, aprovação e ensaio autorizado.

## Preservação e continuidade

Este registro mantém as distinções:

- S37-GCP.1 contém inferências reais históricas, já encerradas.
- O ensaio S43-P anterior foi abortado antes de geração.
- O diagnóstico manual validou conectividade e serviços posteriormente.
- A correção de prontidão é offline e não promove o piloto LIVE.

Consulte [development](development.md#correção-offline-de-prontidão-sshiap--s43-p)
para os checks e [roadmap](14-roadmap.md) para o estado do incremento.
