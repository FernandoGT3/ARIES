# S49 pós-v16 — contrato A06 e preservação das evidências

## Resultado observado e limites

A sessão `s49-live-graph-20261028T230000Z-v16`, software publicado
`82abcb197f7d39d43f5401ec3cbeb61969f6f686`, encerrou
`ABORTED / GRAPH_INCOMPLETE / TERMINATED`. O verificador original reabriu o
recibo S41 e o grafo: houve duas respostas LIVE, sem retry/fallback.

| Etapa | Evidência efetivamente reaberta | Limite |
| --- | --- | --- |
| A05 | SUCCEEDED; checkpoint CONTRACT_VALIDATED; 2.897 tokens de entrada e 269 de saída; 115,417 s | Conformidade estrutural, sem ground truth |
| A06 | INVALID_RESPONSE/RESPONSE_REJECTED; resposta recebida; 2.169 tokens de entrada e 517 de saída; 110,494 s | Nenhum checkpoint válido |
| A08 | SKIPPED, sem tentativa | Nenhuma inferência demonstrada |
| Supervisor | Recibo final íntegro, duas chamadas, 519,189 s | Grafo incompleto não é sucesso integral |
| Observador | Recibo final SUPERVISOR_REPORTED_FINISH/TERMINATED | Não substitui readback administrativo |
| Shutdown | STOP 23:07:55,338; TERMINATED 23:10:18,041 UTC de 28/10 | Scheduling consumido permanece configurado |

Total observado: 5.066 tokens de entrada, 786 de saída. Tokens não são cobrança
por token nesta VM. A tarifa histórica de compute daria aproximadamente
US$ 0,0387 para a duração S41; não foi reconfirmada, não inclui necessariamente
todo o custo incremental e não comprova faturamento.

## Reprodução com software original

Antes da alteração foram inventariados 208 arquivos privados dos diretórios v16,
reabertos os recibos e preservada uma cópia do código original para verificação.
O parser recebeu a completion final persistida no attempt A06, o PreparedDocument
validado e o resultado A05 integral. O request reconstruído é exatamente igual ao
request registrado. O envelope enviado ao modelo omite `created_at` do upstream;
essa projeção não deve substituir o resultado A05 integral fornecido ao parser.

A primeira rejeição reproduzida é `INVALID_LITERAL_EVIDENCE`, causada por
`INVALID_EVIDENCE_SCHEMA` em `result.mentions[0].field`. O valor observado era o
nome literal do microrganismo, em vez de `prepared_text` ou `normalized_title`.
Todos os quatro mentions e o evento usaram termos/categorias em `field`. Os valores
originais e os traces permanecem no relatório privado; não são copiados ao Git.

Os identificadores canônicos estavam presentes como chaves de
`untrusted_document`; não eram aliases nem IDs ambíguos. Porém, o prompt A06
somente enumerava `{category,field,quote}`, sem definir explicitamente o domínio
de `field`. O modelo produziu uma saída incompatível; a omissão da instrução é
comprovada, mas não demonstra causalmente por que o modelo escolheu esses valores.
Não houve corrupção demonstrada da preparação nem defeito no localizador.

Em cópias de análise **não persistidas como resultados experimentais**, substituir
somente os cinco fields pelo campo original permitiu observar outra rejeição:
`extraction: qualificador inválido`, em `result.events[0].uncertainty=null`.
O contrato exige `explicit` ou `not_detected`, já enumerados no prompt histórico.
Uma segunda cópia, com os fields canônicos e `uncertainty=not_detected`, passou
no parser original. Esse contrafactual esclarece as incompatibilidades; não é
reparo autorizado da resposta, nova inferência ou resultado científico válido.

O journal histórico continua `ContractError / UNCLASSIFIED_ERROR`. A allowlist de
diagnósticos não incluía `INVALID_LITERAL_EVIDENCE` nem o texto fixo do validador
de qualificadores. A RCA atual não reescreve esse journal.

## Correção prospectiva mínima

Somente S49 passa a identificar o contrato de instrução
`s49-explicit-source-fields-v2`. O prompt explicita os dois nomes canônicos,
separa `field` de `quote`, exige ocorrência literal única no campo original,
proíbe evidência oriunda do contexto recuperado e exige os enums de qualificadores
sem null. Arrays vazios continuam possíveis quando a extração não é sustentada.
Não foi introduzida normalização, coerção, reparo ou novo parser.

O diagnóstico preserva códigos fixos para schema de evidência, citação ausente ou
ambígua, identidade, estrutura e qualificadores. Somente mensagens estáticas
conhecidas são mapeadas; texto arbitrário continua UNCLASSIFIED_ERROR. O estágio,
agente, tentativa e hash do plano já acompanham o journal privado. Não são
registrados valores ou completions nos códigos, nem inferido um caminho de campo
quando o validador não o fornece. O caminho preciso acima pertence à reprodução
forense, não ao journal histórico.

Não foi adotado constrained decoding: este incremento não demonstra suporte
congelado para novo schema no runtime e não altera o transporte validado.
Modelo, runtime, parâmetros, limites, topologia, grants e shutdown 300/240 s
permanecem iguais. Configuração/fingerprint prospectivos mudam; recibos antigos
continuam exigindo seu software original.

## Proveniência científica

`field/quote` se resolve pelo localizador S37-v2: correspondência literal única,
sem correção aproximada, offsets Unicode semiabertos no documento preparado.
Prepared ID e snapshot hash são obrigatórios. S32 valida relações de entidades e
eventos e os qualificadores; candidatos textuais não são eventos confirmados.
As duas referências contextuais A06 eram pares autorizados, mas não podem servir
como spans do documento. Enviar contexto ao endpoint não comprova benefício RAG.
A05 válido não demonstra qualidade clínica, acurácia ou promoção científica de A09.

## Administração e continuidade

Readback novo em **29/10/2026 às 01:20:35 UTC** confirmou a instância exata
`TERMINATED`, zero operações pendentes e firewall esperado. Scheduling residual:
`2026-10-28T23:36:00Z/STOP`. Nenhuma mutação, START, SSH ou geração foi realizada
neste incremento. Recovery Plan S43 independente foi preparado e reaberto
privadamente; autorização A permanece pendente.

A recuperação requer novo readback, aprovação específica e verificação da mesma
baseline/firewall antes da única mutação. Nenhuma autorização histórica é
reutilizável. Uma eventual v17 só poderá ser preparada após publicação/Quality da
correção, recuperação A quando necessária, baseline limpa e novos planos,
janela, quatro recibos e autorização B. Não foi preparada v17.

## Validação e integridade

Regressões dirigidas cobrem fields literais/inexistentes/ambíguos/adulterados,
citação vazia/ausente/repetida, identidade divergente, estrutura inválida,
qualificador null, diagnóstico sanitizado, A08 SKIPPED e reabertura fail-closed.
Os testes de checkpoints existentes reabrem A06 válido sem executar novamente os
agentes e mantêm NOT_PERFORMED/NOT_ATTESTED. Valores sintéticos aceitos não são
anotações humanas nem evidência científica.

Resultados completos e revisão de Git são registrados em
[development](development.md#s49--rca-do-contrato-a06-após-v16).
Os históricos v15/v16 são comparados byte a byte com os inventários anteriores;
nenhuma resposta, recibo, aprovação ou journal foi corrigido retrospectivamente.
