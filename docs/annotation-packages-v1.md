# S22 — Pacotes internos e gate pré-anotação

[ADR-030](15-decisions.md#adr-030--pacotes-internos-ligados-à-seleção-s21-e-checkpoint-pré-anotação)
continua P4-01B: FR-003, RR-002/007, NFR-002/004/005/006/007; AO-02/AO-05.
Consome exclusivamente a seleção [S21](calibration-selection-v2.md) e sua vista
S19/S20. Não seleciona, adquire, classifica, anota, avalia ou substitui documentos.

## Fronteiras e contratos

`aries.annotation_packages` separa projeção/validação em memória de I/O privado.
O exportador legado `blind-annotation-package-v1` permanece intacto: exige
CandidateManifest e redistribuição para texto. O novo pacote é para consulta interna
autorizada, nunca export público. Não converte S21 em manifesto cartesiano.

| Artefato | Contrato e vínculo |
| --- | --- |
| reviewer-A.json / reviewer-B.json | calibration-annotation-package-v1: task/guide/protocol, annotator_id, annotation_round=1, scope privado, manifest_sha256 do mapping, items e package_sha256 próprio |
| mapping.json | calibration-annotation-mapping-v1: seleção/vista/origens/lineage, versões de identidade/ordem, hashes dos documentos canônicos, 60 vínculos example_id→registro S21→permissão/temporalidade/recibo→projeção |
| software.json | Snapshot existente: commit-base/dirty, mapa e hash de src/config |
| execution.json | annotation-package-execution-v1: status, instante com timezone, Python, autorização S22 e hashes de bytes dos outros cinco arquivos; escrito por último |
| readiness.json | preannotation-readiness-report-v1: verificações técnicas, hashes lógicos e estados científicos, sem inferir autorização humana |

Canonicalização SHA-256/JSON existente; equality canônica confere tipos, versões,
campos adicionais, ordem e valores em toda profundidade. Hashes são integridade e
identidade, não autenticação, assinatura, anonimização forte ou comprovação jurídica.
Tamanho máximo existente: 1 MiB por arquivo; erro deixa tentativa incompleta preservada.

## Projeção e identidade

Allowlist de items preservada do protocolo: example_id opaco existente do candidato,
PreparedReference exata, language, display_mode=internal_text, normalized_title,
prepared_text, attribution e governance_reference. Texto vem exclusivamente do
PreparedDocument auditado, sem transformação adicional, enriquecimento, tradução ou
fetch. Não expõe campos de fonte/data/URL adicionais aos já exigidos pelo protocolo;
atribuição/conteúdo podem revelar contexto editorial. Não remove referência exata.

O nome `annotation_id` permanece reservado à identidade única de uma resposta
HumanAnnotation futura. Não gerar IDs de resposta, rascunhos, sugestões ou novo
formulário. Reutilizar example_id mantém rastreabilidade sem criar identidade duplicada.
Mapping privado liga-o a todas as referências/hashes S21 e evidências de direitos.
APIs legadas de importação não aceitam implicitamente esse mapping: continuação
de integração de respostas deve ser explícita, preservando HumanAnnotation/governança.

A ordem é a lista S21 recebida, como no exportador legado; mesma ordem e conteúdo A/B.
Sem permutações específicas ou randomização nova. A ordem herdada pode permitir
inferências; fonte também pode ser inferida por atribuição/conteúdo/referências.
Não se afirma cegamento absoluto. Campos técnicos (estrato, ranking, quotas, motivos,
scores, predictions e labels) estão ausentes da superfície, mas presentes na linkage
privada quando necessários. O checkpoint humano deve revisar pistas contextuais.

## Reabertura e verificador independente

Recompõe vista e prova S20 dos arquivos auditados, reabre seleção e verifica permissões
de armazenamento/display/annotation_display por artefato, identidade/hash observado,
temporalidade, prepared/raw e atribuição. Nenhuma exigência de redistribuição pública
para uso interno. Unknown/false bloqueia a preparação, sem substituição automática.

O verificador original S21 exige mapa src/config exato. S22 copia **somente** os arquivos
registrados, conferindo cada hash contra a fonte local preservada, para diretório
temporário. Executa o `verify` S21 original nesse contexto com rede e select/choose
bloqueados; não modifica S21 nem ignora sua exigência de snapshot. A cópia temporária
contém código/configuração, nenhum documento ou pacote real. Os originais são lidos
nos caminhos privados. Arquivos novos S22 não entram nessa cópia histórica.

O verificador S22 reabre mapping, pacotes, recibo e readiness; reconstrói a projeção
a partir das fontes auditadas, sem chamar o gerador `build`. Confere 60 referências
únicas elegíveis, 60 componentes, margens/ranking pelo verificador S21, IDs, ordem,
projeção integral, linkage e igualdade A/B; não confia apenas nos hashes declarados.
Rejeita arquivos extras, parciais, campos desconhecidos, versões divergentes e
permissões de disco incorretas. Nenhuma chamada a annotation/agreement/evaluator.

S21 inválido/artefato corrupto → PACKAGE_PREPARATION_INCOMPLETE; permissão interna
ausente explicitamente identificada → PACKAGE_PREPARATION_BLOCKED. Corrupção da própria
evidência pode impedir determinar direitos e permanece incomplete, nunca READY.
Ambiguidade metodológica bloqueadora → PREANNOTATION_PROTOCOL_BLOCKED, a decidir
humanamente; não é uma escolha automática de formulário pelo runtime.

## Privacidade, determinismo e prontidão

Diretório novo 0700, arquivos regulares 0600, criação exclusiva; symlinks no destino
ou ancestrais recusados. Tudo real fica em data/ ignorado pelo Git. Não há ACL de
reviewers implementada; somente o coordenador possui os arquivos locais. Nenhuma
entrega é feita por este comando; o mapping jamais acompanha a superfície do revisor.

Replay em pasta distinta mantém bytes de mapping, pacotes e readiness; software igual
sob mesmo checkout. Recibo/instante podem diferir, sem mudar hashes lógicos. Reabertura
futura exige fontes/configuração e snapshots de guia/protocolo correspondentes à execução.

Sucesso significa PACKAGES_READY_FOR_HUMAN_CHECKPOINT e Pre-Annotation Engineering
Readiness=YES; Ready for Human Annotation=NO — HUMAN CHECKPOINT REQUIRED. Criação
não é primeiro uso humano, freeze, anotação, agreement ou avaliação. Escopo do diagnóstico
é o bundle e esta execução, não busca global por anotações externas desconhecidas.
Primeira anotação humana válida futura continua tornando a versão semanticamente
imutável. Guia READY FOR CALIBRATION/NOT FROZEN; P4 parcial/P5 não iniciado.
S19 ECDC_CAPACITY_UNRESOLVED continua válido; não demonstra ausência material One Health.

Comandos, execução factual, checks e hashes em [development.md](development.md).

## Continuação explícita — S23

A lacuna de integração registrada no fechamento S22 é tratada prospectivamente por
[ADR-031/checkpoint e respostas](preannotation-checkpoint-and-response-integration-v1.md). Mapping não se torna CandidateManifest;
HumanAnnotation permanece intacto. Inspeção S23 reabre o verificador histórico e
registra PENDING; decisão humana/import futuro são opt-in separados. Este avanço
não autoriza entrega/anotação e não modifica os pacotes ou snapshots S22.

## Evolução prospectiva S24 — contrato v1 preservado

[ADR-032](reviewer-presentation-and-human-governance-v1.md) não redefine este contrato: S22 continua verificável com
mesma ordem canônica. Nova geração usa pacote v2 e plano de apresentação privado,
mesmos itens/projeções e ordens por slot. Rejeição do checkpoint S23 refere-se
apenas à liberação humana da configuração, não à integridade histórica.
