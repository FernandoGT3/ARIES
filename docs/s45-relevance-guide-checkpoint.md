# S45-B — Revisão governada do guia

**PROPOSED / AWAITING_HUMAN_CHECKPOINT; NOT FROZEN.** O guia vigente continua
[relevance-guide-v1](classification-task-v1.md), com o protocolo
[relevance-annotation-v1](classification-annotation-protocol-v1.md). Nenhuma
semântica, label, prompt ou baseline foi alterada. Exemplos abaixo são autorais
sintéticos para orientação; não são anotações dos 60 nem ground truth.

## Matriz para revisão humana

| Caso / exemplo sintético | Aplicação proposta do v1 | Justificativa / decisão pendente |
| --- | --- | --- |
| “Antibiotic resistance increased in isolates.” | relevant; citar frase | Resistência explícita substantiva; não confirma incidência populacional |
| “blaKPC detected in wastewater.” | relevant, sem inferir fenótipo/transmissão | Mecanismo implícito já contemplado em S15; confirmar entendimento comum |
| “One Health education connects animals and people.” | irrelevant se suficiente | One Health genérico não satisfaz ligação material AMR/AMU |
| “Influenza outbreak reported.” | irrelevant se suficiente | Infecção/surto não implica resistência |
| “Antifungal resistance investigated in Candida.” | Proposta de esclarecimento do recorte antimicrobiano | Responsável/orientador confirmam inclusão não exclusivamente bacteriana; se mudar decisões, criar v2 antes do uso |
| “No resistant isolates were detected.” | relevant; preservar negação | Pertinência temática não é positividade do achado |
| “Resistance may emerge under selection.” | relevant se discussão substantiva; incerteza preservada | Hipótese não é evento confirmado |
| “AMR was measured.” sem contexto | needs_review, label nulo e motivo | Não completar significado da sigla |
| Título positivo e corpo contraditório | needs_review, citar os dois campos | Não resolver contradição pelo prestígio da fonte |
| “Treatment failed.” sem mecanismo ou investigação | needs_review quando insuficiente; não inferir AMR | Distinguir insuficiência de conteúdo suficiente fora do recorte |
| Mesma notícia republicada | Decisão documental separada, grupo comum | Não somar notícias como eventos nem repartir grupo entre splits |
| “Unusual resistance suspected.” | relevant se AMR substantiva; revisão do sinal permanece pendente | Relevância não confirma surto nem autoriza alerta |

## Proposta congelável e controle de versão

A proposta principal é adotar **v1 sem mudança semântica**, acompanhada desta matriz
editorial, após revisão humana. A decisão sobre mecanismos não bacterianos e sobre
qualquer mudança de evidência mínima deve ser registrada explicitamente. Se a revisão
mudar inclusão/exclusão ou a fronteira de incerteza, produzir `relevance-guide-v2`
prospectivo, diff semântico e nova preparação antes de distribuir pacotes; não
editar v1 retroativamente nem trocar a versão em anotações.

O primeiro uso humano válido, inclusive draft/needs_review, torna a versão
semanticamente imutável. Isso não equivale à aprovação do estudo principal.
A calibração ainda precisa de dois passes independentes, fechamento pré-consenso,
agreement e consenso humano, segundo S15. OQ-008 não foi reaberta pelo software.

## Checkpoint objetivo

| Decisão | Responsável | Estado / consequência |
| --- | --- | --- |
| Aceitar v1 e os exemplos redundantes ou solicitar v2 | Responsável, orientador para alterações metodológicas | PENDING; nenhum freeze |
| Confirmar compreensão do recorte e insuficiência | A/B e orientador | PENDING; orientação comum sem os 60 |
| Confirmar disponibilidade, independência e acesso segregado | Coordenador e A/B | PENDING; designação S25 não comprova disponibilidade atual |
| Confirmar enquadramento/liberação institucional aplicável | Orientador/instância competente | PENDING; nenhuma dispensa inferida |
| Aprovar pacote/plano/hash e uso interno da rodada | Responsável | PENDING; engenharia não libera anotação |

As decisões devem ser recebidas, não preenchidas pelo agente. A ponte S45 aceita
somente confirmação explícita de v1; uma futura v2 exigirá preparação compatível.
[Calibração e limites](s45-calibration-readiness.md).
