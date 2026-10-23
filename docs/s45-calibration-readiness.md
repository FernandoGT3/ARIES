# S45-C — Preparação da calibração e integração explícita

**CALIBRATION_PREPARED / AWAITING_HUMAN_CHECKPOINT.** Anotação humana NOT PERFORMED,
agreement NOT CALCULATED, adjudicação NOT PERFORMED, corpus humano NOT CREATED,
guia NOT FROZEN e avaliação científica NOT PERFORMED.

## Auditoria efetiva

A reabertura offline percorreu `load_source` S25 → S24 → S23 → S22 → seleção S21
com verificadores históricos e fontes/configurações conferidas, sem gerar outra
seleção. Foram reabertos 60 snapshots acessíveis, 60 componentes, 36 PubMed/24 ECDC
e margens 21/18/15/6. Pacotes A/B preservam membership e conteúdo, com ordens
distintas. Direitos internos registrados e referências exatas foram revalidados;
nenhuma consulta externa renovou as permissões. Uma revogação posterior não
registrada localmente não é detectável por hashes: deve ser reconciliada antes da
liberação. S24 continua PENDING; S25 não atesta participação humana realizada.

O corpus é de calibração/desenvolvimento, não holdout. Grupos transitivos conhecidos
são preservados; relações entre eventos ainda desconhecidas requerem curadoria
humana antes de qualquer split. Não se afirma cegamento absoluto: atribuição e
texto podem revelar contexto editorial.

## Ponte prospectiva

[calibration.py](../extensions/s45/calibration.py) reutiliza `Source` e verificadores
S24, `CandidateExample`, `CandidateManifest`, `PreparedReference`, `HumanAnnotation`,
`EvidenceSpan` e `validate_annotations`. A ponte S23 v1 permanece inalterada e
não recebe um checkpoint v2 disfarçado de v1.

`prepare(source)` cria um **novo** CandidateManifest v1 como recipiente contratual,
explicitamente ligado à seleção marginal S21 e aos hashes S24 no plano suplementar.
Não afirma que o sampler legado foi executado. Não reescreve o mapping S22.
A identidade do grupo é `g` + base32 do digest completo do componente S21, sem
truncamento. Dados originais e seleção permanecem intactos. Novas respostas devem
referenciar este novo manifesto; nenhuma resposta histórica é convertida.

`authorize(source, supplied)` valida uma decisão humana fornecida, vinculada ao
hash da preparação, com responsável, instante, rationale e todas as confirmações:
v1 aceito, revisores disponíveis, primeira passagem independente, orientação comum,
liberação institucional aplicável, segregação privada e direitos reconferidos.
Não autentica a pessoa ou verifica sua competência; o operador preserva a evidência
original. Nenhuma decisão APPROVED foi produzida na execução real S45.

`reviewer_package` retorna apenas o pacote do slot solicitado, no envelope novo
que explicita o manifesto de respostas. Não inclui mapping, predictions ou
respostas alheias. A entrega/ACL continua responsabilidade operacional humana;
a função não envia mensagens nem cria um portal.

`receive` recebe HumanAnnotation já fornecida, não gera IDs/labels/rationales.
Valida referência, direitos, revisor, versão, offsets literais, rodada e aprovação
anterior; impede IDs/pares repetidos no histórico informado. Retorna diagnóstico
parcial: missing_annotation, needs_review, single_annotation, agreement ou
disagreement pelos contratos existentes. Histórico completo deve ser fornecido;
não há descoberta de respostas fora do repositório privado.

## Fechamento futuro

1. Persistir aprovação, pacote entregue e respostas em arquivos privados exclusivos
   com `aries.annotation.workflow.write_artifact`, nunca substituir arquivos.
2. Receber ambos os passes; usar `close_round` e `agreement` S15 sobre o novo
   manifesto e documentos exatos. Ausentes/drafts impedem fechamento.
3. Usar Adjudication/ConsensusAdjudication somente com decisões humanas recebidas;
   nenhuma concordância gera aceitação humana automaticamente.
4. Preservar originais, closure, relatório e justificativas. Correções requerem nova
   rodada/versão governada, nunca apagar o histórico para aceitar uma duplicação.
5. Reutilizar Corpus/evaluator v2 somente após referência e gates apropriados.

**Limite explícito:** o gate legado de aprovação de calibração reconhece os
manifestos v2/v3 históricos, não esta ponte v1. As estatísticas pré-consenso são
calculáveis pelos contratos, mas o resultado não deve ser promovido automaticamente
a `PASSED`. A aceitação do principal continua exigindo checkpoint humano e decisão
prospectiva sobre essa compatibilidade; nenhuma alteração de limiar foi feita.

Os testes sintéticos exercitam preparação, bloqueios de autorização, separação de
slots, respostas pendentes, histórico, fechamento e agreement de engenharia.
A infraestrutura está preparada para revisão; não há autorização de entrega.

## Esclarecimento de compatibilidade — auditoria S45-F

A restrição v2/v3 está em `agreement().calibration_gate`, não em `close_round`.
Portanto, não impede receber os dois passes nem fechar operacionalmente A/B com
respostas completas e válidas, após liberação humana. Impede promover essa ponte
a `PASSED`, mesmo quando os limiares forem atingidos. `needs_review` permite
fechamento da submissão, mas continua sem referência resolvida; não autoriza freeze.

O menor ajuste futuro, caso se deseje promover a calibração, é uma decisão
prospectiva explícita e um gate específico que verifique o vínculo S21/S24/S45 e
mantenha os limiares existentes. Não renomear este manifesto como v2/v3 nem alterar
o gate histórico. Essa decisão não é necessária para publicar a infraestrutura
ou revisar o guia, mas deve preceder qualquer alegação de calibração aprovada.
