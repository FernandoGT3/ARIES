# S24 — Apresentação por reviewer e governança humana

[ADR-032](15-decisions.md#adr-032--ordens-de-apresentação-independentes-por-reviewer-e-governança-humana),
P4-01B: FR-003, RR-002/007, NFR-002/004/005/006/007; AO-02/AO-05. Engenharia e
artefatos privados, sem entrega, julgamento humano ou avaliação. RR-003 permanece
ciência futura. [Execução/contagens/checks](development.md#apresentação-e-governança-humana--s24).

## Evolução temporal e decisão humana

S22 produziu pacotes v1 na mesma ordem canônica S21. S23 registrou PENDING e dossiê
com pistas contextuais; na revisão S24 desse checkpoint a ordem estruturada comum
foi considerada inadequada para liberação humana. S24 decidiu prospectivamente
permutar apresentações antes de qualquer uso humano. Não é bug histórico, não
invalida hashes antigos e não reabre seleção ou semântica dos labels.

A rejeição autorizada pela tarefa é exclusivamente da liberação humana da configuração
S22. A API `aries.annotation.checkpoint.decide` S23 registra REJECTED em arquivo
novo, com binding/pending hash exatos, instante real e rationale canônica integral
fornecida pela tarefa (constante RATIONALE no módulo). `reviewer-A` é o código já
atribuído ao autor em S15 e é reutilizado para decided_by; não autentica identidade,
não constitui assinatura, certificação ou homologação institucional. O PENDING S23
original não é sobrescrito. Validação independente usa validate_checkpoint/predecessor.

## Motivação e limites de evidência

Mathur, Baldwin e Cohn observaram efeitos de sequência em três datasets de anotação
por crowdsourcing: exemplos anteriores podem afetar julgamentos seguintes.
[Sequence Effects in Crowdsourced Annotations, EMNLP 2017, pp. 2860–2865](https://aclanthology.org/D17-1306/),
DOI 10.18653/v1/D17-1306. S24 usa esse risco como motivação, sem afirmar que a
permutação SHA-256 foi validada naquele artigo ou que elimina viés no ARIES.
Atribuição, texto, título e referência exata ainda podem revelar contexto editorial.
Não se promete cegamento absoluto, representatividade ou independência estatística.

## Contratos e algoritmo

Runtime novo: [reviewer_presentation](../src/aries/reviewer_presentation/__init__.py),
[workflow](../src/aries/reviewer_presentation/workflow.py),
[CLI](../src/aries/reviewer_presentation/__main__.py). Sem alterar fontes/configuração
históricas ou acrescentar dependências. HumanAnnotation e needs_review intactos.

| Artefato | Contrato |
| --- | --- |
| Pacotes A/B | calibration-annotation-package-v2: mesmos campos v1, nova promessa de ordem por slot; itens integralmente iguais aos S22 por example_id |
| Plano privado | reviewer-presentation-plan-v1: seleção/mapping, política/seed, hash do membership canônico S21, listas ordenadas A/B e hashes dos pacotes, plan_sha256 |
| Checkpoint novo | preannotation-human-checkpoint-v2: binding S22, seleção/mapping/plano/pacotes S24, predecessor com rationale REJECTED, governança; status=PENDING, decision=null, checkpoint_sha256 |
| Dossiê | reviewer-presentation-dossier-v1: fatos verificáveis, campos visíveis, pistas contextuais, pendências humanas |
| Readiness | reviewer-presentation-readiness-v1: igualdade de membership/conteúdo, ordens distintas, hashes, margens, direitos/lineage, estados humanos separados |
| Software/recibo | Envelopes genéricos S23 reutilizados, sem mudar schema: mapa src/config, commit-base/dirty, instante e hashes de bytes dos artefatos; recibo por último |

O mapping v1 S22 permanece origem canônica, não é copiado ao pacote nem convertido
em CandidateManifest. Hash de membership = fingerprint da lista de example_ids na
ordem canônica do mapping/S21, que permanece preservada. Ordem de apresentação é
função apenas de versão, seed pública, slot e example_id:

```text
key = fingerprint([
  "reviewer-presentation-sha256-v1",
  "aries-calibration-presentation-v1",
  "A" ou "B",
  example_id
])
order = ascendente por (key, example_id)
```

fingerprint é a serialização histórica JSON sort_keys=True, ensure_ascii=True,
separators=(",", ":"), UTF-8/SHA-256. Não há RNG, segredo, tempo, path, hostname,
fonte, estrato, ranking, posição ou texto no cálculo. Empate de hash desempata por
example_id. Ordens A=B fazem geração/verificação falhar, sem fallback.

Pacotes mantêm 60 itens, 60 componentes e identidade/conteúdo/direitos S21/S22;
36 PubMed/24 ECDC, margens 21/18/15/6. A/B preservam os mesmos pares
(example_id, projeção integral), mas ordens/hashes distintos. Não gerar annotation_id,
resposta ou draft. Metadados científicos/amostrais continuam fora da superfície.

## Verificação e persistência

load_s23 reabre S22/S21/S20 pelo mecanismo S23 existente. Confere o layout/recibo S23
com seu verificador original em cópia temporária dos src/config registrados e
conferidos byte a byte; adições S24 não alteram seu snapshot. Valida o dossiê e o
checkpoint históricos pelas funções S23 preservadas. Protocolos documentais S22
são recuperados do Git local e conferidos por hash. Não regenera dados ou seleção.

O verificador S24 não chama build nem presentation_order. Revalida S22 contra as
fontes; confere bijeção sobre os 60 IDs; calcula as chaves independentemente e exige
monotonicidade estrita de pares adjacentes. Compara cada projeção ao item S22 exato,
headers/reviewer/versões, hashes e plano. Rejeita schema/campos extras, troca A/B,
ordem errada mesmo rehasheada, conteúdo alterado, ausência/duplicação/inclusão,
aprovação implícita e qualquer divergência do checkpoint/dossiê/readiness.

I/O exclusivo: diretório 0700, arquivos regulares 0600, sem symlink/ancestrais symlink,
sem sobrescrita, layout exato. Arquivos reais somente sob data/ ignorado. CLI emite
estados/contagens/hashes agregados, nunca lista de IDs, texto ou rationale privada.
Falha → PRESENTATION_INCOMPLETE/Ready=NO, não aprovação ou label. Bundle parcial é
preservado como falha e nunca tratado como concluído.

Replay em pasta nova preserva bytes do plano, pacotes, checkpoint, dossiê, readiness
e software sob o mesmo código. Somente recibo/instante variam. Verificação de disco
exige o snapshot do runtime correspondente; não editar recibo histórico para passar.
Schemas v1 históricos permanecem verificáveis. A ponte de respostas S23 rejeita os
novos pacotes/checkpoint; integração futura deve ser explicitamente versionada,
sem convertê-los para v1. S24 não implementa aprovação ou importação v2.

## Política de governança humana

Slots Reviewer A/Reviewer B não identificam automaticamente participantes confirmados.
As designações históricas S15 são preservadas; não comprovam presença, treinamento
ou anuência operacional atual. Em S24 a confirmação de Reviewer B continua pendente.

- Primeira passagem separada; sem acesso às respostas do outro antes do fechamento
  individual e sem discussão dos 60 casos nessa passagem.
- Não usar LLM, classifier, baseline, predictions, sugestões automáticas ou respostas
  alheias. Consultar guia/protocolo é permitido.
- Mesma orientação para ambos, usando apenas guia/protocolo e exemplos sintéticos
  ou externos à amostra. Não usar os 60 S21 como treino antes da anotação.
- Compreensão de inglês técnico suficiente é necessária; familiaridade AMR/One Health,
  saúde pública ou literatura biomédica é desejável, sem score/certificação automática.
- Cada slot recebe somente seu pacote; mapping e plano coordinator-only. Respostas
  futuras separadas; ACL institucional não implementada. S24 não entrega nada.
- Confirmar condição de membro/colaborador da equipe quando verdadeira; não inferir
  somente da designação histórica. Se pessoa externa fornecer julgamentos como dados
  de pesquisa, manter PENDING até orientação/decisão institucional apropriada.

A [Resolução CNS 510/2016](https://bvsms.saude.gov.br/bvs/saudelegis/cns/2016/res0510_07_04_2016.html),
art. 2º XIII, define participante considerando pessoa que não integra a equipe;
art. 1º §1º distingue TCCs da exceção de atividades exclusivamente educativas.
Esses dispositivos fundamentam a cautela, não uma conclusão automática de que este
TCC requer ou dispensa CEP/CONEP. Orientador/instância competente devem orientar o
enquadramento aplicável. Não há aprovação, CAAE, consentimento ou dispensa inventados.
Referências consultadas em 2026-10-04; isso não adquiriu dados para a amostra.

## Gate e continuidade

Human Governance=PENDING HUMAN CONFIRMATION; checkpoint novo PENDING; Ready for
Human Annotation=NO, mesmo após todos os checks de engenharia. Pendem confirmação
de B, independência, orientação, privacidade operacional, enquadramento institucional
quando aplicável e decisão explícita posterior APPROVED/REJECTED sobre S24.

Guia READY FOR CALIBRATION / NOT FROZEN; semântica AMR/AMU/One Health inalterada;
One Health genérico não vira relevant automaticamente. needs_review não é label;
needs_expert_adjudication pertence ao consenso futuro. Primeiro uso humano válido
continua gatilho de imutabilidade; S24 não é primeiro uso. S19 UNRESOLVED não prova
insuficiência ou ausência One Health, nem a amostra prova cobertura/validade externa.
P4 parcial/P5 não iniciado; anotação, import, agreement, consenso, avaliação,
gold/splits/freeze ausentes. Sem commit/push/CI remoto S24.

## Continuidade prospectiva S25 — sem reescrever governança S24

[ADR-033](provisional-machine-labeling-v1.md) registra em novo artefato a confirmação
operacional de B pelo coordenador e a formalização institucional DEFERRED DURING
MACHINE-ONLY PROTOTYPE DEVELOPMENT. Não implica waiver/dispensa/aprovação, nem
assinatura/primeiro uso de B. Estado corrente: PENDING FINAL RELEASE / INSTITUTIONAL
FORMALIZATION DEFERRED; S24 permanece PENDING e Ready=NO. Exigências voltam antes
de entrega oficial, dados humanos ou uso externo/operacional conforme determinação
institucional aplicável. Políticas humanas preservadas; proibição de LLM durante
a rodada e de acesso prévio a labels provisórios. Pacotes/plano/hashes S24 intactos.
Os estados acima descrevem o fechamento S24, publicado depois em 52255a7/3184304;
S25 não altera retrospectivamente seus registros.
