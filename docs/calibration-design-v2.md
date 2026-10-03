# S20 — Margens de calibração e viabilidade exata

Decisão prospectiva [ADR-028](15-decisions.md#adr-028--margens-de-calibração-e-prova-exata-de-viabilidade),
antes de qualquer anotação humana, gold, agreement, avaliação ou resultado de modelo.
Continuação P4-01B: FR-003, RR-003/007, NFR-002/004/005/007; AO-03/AO-05.
S15–S19 conservam seus contratos e resultados; S19 continua **ECDC_CAPACITY_UNRESOLVED**.
Esta etapa pergunta se o pool atual suporta o desenho marginal, não se a fonte
ECDC foi exaustivamente enumerada ou possui capacidade histórica suficiente.

## Desenho autorizado

`calibration-design-v2` preserva N=60, inglês, fontes PubMed/ECDC, publicação inclusiva
2025-01-01–2026-08-31, sem filtro geográfico. Exige simultaneamente:

| Margem | Contagem |
| --- | ---: |
| pubmed | 36 |
| ecdc_news | 24 |
| amr_enriched | 21 |
| hard_negative | 18 |
| random_source | 15 |
| boundary | 6 |

As oito células source × acquisition_stratum são diagnóstico, sem quotas individuais.
Uma matriz que prove existência não é um novo plano de quotas. Estratos são origens
de aquisição, nunca labels; não é necessário reproduzir a mesma proporção em cada
fonte. A limitação do mecanismo de descoberta ECDC S19 não pode ser convertida em
ausência de informação temática. Precedência permanece amr_enriched → hard_negative
→ random_source → boundary; sobreposições podem absorver boundary nas outras células.

Preservar direitos/temporalidade S17/S18, reviewers A/B, consenso, guia e metas,
evaluator v2 e relevance-ci-v1. O plano S15 e sua seed/ranking permanecem imutáveis
e reproduzíveis. A nova configuração referencia seu hash canônico; não é aceita
pelo seletor antigo nem modifica sua interpretação. Seleção v2 é tarefa posterior.

## Método exato

1. Reconstituir a vista pelo adapter S19, incluindo overlay de origens, recibos,
   integridade, snapshots, permissões e temporalidade. Reutilizar analyze_pool:
   componentes por identidade, ID externo por fonte, corpo exato não vazio e group_id,
   incluindo relações transitivas através de inelegíveis. Não inferir grupos semânticos.
2. Contrair cada componente com elegíveis para o conjunto de células que ele permite.
   Escolher uma célula desse conjunto equivale à existência de um representante,
   mas não se escolhe nem se persiste uma identidade. Componentes de uma única célula
   fornecem capacidades inteiras independentes; duplicatas internas não aumentam capacidade.
3. Enumerar exatamente, para componentes com múltiplas células, a escolha de uma
   célula ou de nenhuma. Ordem versionada: número de opções, máscara binária das
   células na ordem SOURCES/STRATA; ramos por célula nessa ordem, omissão por último.
   Estados residuais repetidos são memorizados. Limites marginais e uma relaxação
   otimista podem podar estados impossíveis, nunca uma solução factível.
4. Resolver as capacidades restantes por intervalos inteiros. Para cada estrato j,
   com demanda t_j e capacidades P_j/E_j, a contagem PubMed x_j deve estar em
   [max(0,t_j−E_j), min(t_j,P_j)]. Existe preenchimento se todos os intervalos são
   não vazios e a margem PubMed residual está entre a soma dos limites inferiores
   e a soma dos superiores; a margem ECDC decorre da soma total. Partir dos mínimos
   e distribuir o residual pela ordem STRATA produz um testemunho agregado exato.

Cada ramo respeita um representante por componente, e todos os ramos possíveis
são cobertos; a etapa de intervalos é necessária e suficiente para os componentes
restantes de uma célula. Logo, esgotar a busca prova INFEASIBLE, diferentemente do
greedy histórico. Complexidade de pior caso exponencial no número de componentes
multicélula; a instância atual será medida, sem presumir suficiência dos totais.
Não há timeout convertido em inviabilidade nem solver externo. Falha de execução
ou artefato impede conclusão e deve permanecer incomplete.

Seed `aries-calibration-v1` e ranking SHA-256 canônico [seed, referência] de S15
continuam exigidos para a futura seleção e intactos no runtime histórico. Esta
prova opera sobre possibilidades por componente, não ordena documentos selecionados;
sua ordenação categórica própria não substitui o ranking científico. Nenhum label,
score, baseline prediction ou julgamento de relevância é entrada do solver. O hash
do corpo serve somente ao grouping existente, não à classificação.

## Relatório e limites

O diagnóstico registra versão/hash do desenho e plano histórico, target_n, margens,
versões de grouping/precedência/vista/algoritmo, hash da vista auditada, contagens
elegíveis por célula/margem, componentes conhecidos, viabilidade e razões estruturadas.
Quando factível, registra somente a composição 2×4 e margens do testemunho, sem IDs.

`CALIBRATION_CAPACITY_FEASIBLE` → READY_TO_SELECT_N60=YES **somente capacidade**.
`CALIBRATION_CAPACITY_INFEASIBLE` → NO, com obstáculos marginais/de componentes.
Erro de evidência → incomplete, feasible=null, prontidão indeterminada. Em todos
os casos, Calibration Sample=NOT_CREATED e selected_count=0; nenhuma autorização
automática de seleção, pacotes, anotação ou freeze. Novo checkpoint humano obrigatório.

Viabilidade não demonstra representatividade, cobertura histórica, independência
semântica desconhecida ou qualidade científica. A prova é condicionada aos artefatos,
direitos e agrupamentos conhecidos da vista; mudanças exigem nova prova e hash.
Comandos, resultados e limites factuais estão registrados em
[development.md](development.md#viabilidade-marginal-da-calibração--s20).

## Continuidade S21 — checkpoint e seleção separados

A tarefa humana S21 autorizou a seleção real sob este desenho, sem mudar este
contrato ou a prova S20. [Método/ADR-029](calibration-selection-v2.md): ranking S15
com look-ahead exato, resultado próprio privado e verificação independente.
A prova acima continua selected_count=0 como artefato histórico; o novo resultado
S21 registra selected_count=60. Não autoriza pacotes, anotação ou avaliação.
