# Seleção determinística da calibração — S21

Método prospectivo por [ADR-029](15-decisions.md#adr-029--seleção-determinística-v2-por-ranking-histórico-com-exact-feasibility-look-ahead),
antes da execução real. Desenho [v2](calibration-design-v2.md) e autorização humana
S21 permitem selecionar N=60 exclusivamente da vista S19 recomposta offline.
Não autorizam pacotes A/B ou uso humano.

## Ordem e conclusão exata

A ordem S15 é fonte, estrato e chave (fingerprint([seed, as_reference]), prepared_id).
SOURCES/STRATA fixos; seed aries-calibration-v1; ranking sha256-seed-reference-v1.
Fingerprint reutiliza JSON sort_keys=True, ensure_ascii=True, separators=(",", ":"),
UTF-8 e SHA-256. A referência contém fonte, identidade/versão raw e prepared_id.
Prepared IDs únicos eliminam empate total; o desempate existente é preservado.
Precedência de aquisição e ordem de preferência são registradas separadamente.

Para cada candidato ainda compatível com fonte/estrato/componente, descontar suas
margens, remover seu componente e consultar calibration-margin-feasibility-v1 sobre
as opções dos candidatos **posteriores**. Aceitar se factível; senão rejeitar apenas
o candidato. Nunca recuperar candidatos anteriores rejeitados. O prefixo mantém
pelo menos uma conclusão factível; a primeira diferença com qualquer alternativa
prova preferência lexicográfica. Testes usam enumeração independente de subconjuntos.
Não usar a matriz testemunha S20 como quota ou amostra.

Grupos vêm de analyze_pool, incluindo todos os inelegíveis como possíveis pontes.
Identidade estável do componente = fingerprint das referências de **todos** os seus
membros, ordenadas; o índice temporário do union-find não é identidade persistente.
Texto não participa do ranking: apenas o hash de corpo já usado no agrupamento
histórico. Não se inferem novas relações semânticas.

## Contrato e limites

calibration-selection-result-v2 é manifesto lógico privado, ligado à vista,
desenho, plano histórico, ranking, gates, direitos, componentes e lineage S19/S20.
Um recibo separado registra timestamp, software/runtime, checkpoint e seu hash.
Instante/pasta não mudam membership, ordem ou hash lógico. Manifestos v1/v2/v3 e
APIs de pacotes/reposição antigos não recebem conversão implícita; integração dos
pacotes marginais fica para tarefa própria.

Verificação independente reabre as entradas, confere 60 referências únicas/elegíveis,
36/24 por fonte, 21/18/15/6 globalmente, no máximo um por componente e a preferência
sequencial. Cada candidato anterior não escolhido e ainda admissível deve tornar
o residual inviável; não basta validar totais ou comparar um hash declarado.
Erros/corrupção → incomplete; impossibilidade provada → NOT_CREATED, zero selecionados.
Nenhum arquivo parcial constitui bundle válido sem recibo completo verificável.

Cobertura/direitos limitam representatividade. S19 permanece UNRESOLVED; zero ECDC
boundary pode decorrer de precedência, sem demonstrar ausência material One Health.
Seleção não é anotação, gold, avaliação, inferência populacional ou aprovação do guia.
Comandos, resultados e limites de reprodução privados em
[development.md](development.md).
