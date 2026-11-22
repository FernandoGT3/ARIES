# TCC II — E3: evidências analíticas no Briefing e preparação do piloto com documentos reais

**Status (22/11/2026):** E3-A **implementado e verificado localmente** (testes e navegador com
dados reais), **não commitado**. E3-B **somente levantamento e proposta**: nenhuma coleta,
chamada de rede, GCP, LLM ou processamento de documento novo foi executado. Base:
[E1](tcc2-e1-acervo-catalog-v1.md) e [E2](tcc2-e2-briefing-v1.md), publicados em `0823349`.

## 1. E3-A — evidências analíticas no Briefing

### 1.1 O que foi implementado

| Parte | Onde | O que faz |
| --- | --- | --- |
| Análise ARIES do documento | `frontend/src/features/BriefingAnalysis.tsx` | Abre, de um reporte ou da tabela E23, a análise de um documento: A06 (menções com categoria, termo e trecho literal; eventos candidatos com negação, incerteza e trecho, ou "nenhum evento candidato registrado"), A08 por condição (C0, C1-v2 e as seis variantes C1-v3) e A09 consultiva (encaminhamento, motivo, etapa, critérios, suporte, score S34 quando existe, revisão indicada e não realizada) |
| Temas por período | `demo/briefing/presentation.py` (`period_themes`) e painel "AMR × Saúde Única por período" | Três colunas que não se misturam: dimensões de Saúde Única registradas pelo ChatGPT; destaque editorial do reporte (tipos de achado); pertinência AMR atribuída pelo A05 (C0 e C1-v2) aos documentos ARIES exibíveis |
| Contrato | `frontend/src/services/briefing-contracts.ts` | Campo `themes` nos períodos |
| Legibilidade | `frontend/src/styles/theme.css` | Trechos literais destacados; quebra de termos longos do texto importado (corrige rolagem horizontal no celular) |

**Reuso, sem contrato novo de dados:** a análise consulta as rotas S51 e A09 já existentes
(`/api/s51/document`, `/api/a09/document`) com os mesmos vínculos e guardas do portal; nenhum
conteúdo do E23 é copiado para o registro do Briefing. Os rótulos e descrições vêm dos módulos
de apresentação S51 e A09 existentes.

**Estados explícitos.** A08 é agrupado, sem rótulo científico novo, em aceito, vazio, rejeitado,
incompleto (falha operacional ou bloqueio), abstenção e não executado; só trechos de resposta
aceita aparecem como resumo. Validade estrutural não é correção científica, e ausência de menção
ou evento não comprova ausência no texto. A A09 traz sempre o aviso de que não é risco
epidemiológico calibrado e de que a revisão indicada não foi realizada.

### 1.2 Direitos

- A análise só consulta conteúdo quando o documento está exibível no Briefing; documento não
  exibível mostra um aviso e **não dispara nenhuma consulta** S51 ou A09 (teste).
- As rotas S51 e A09 revalidam o direito a cada consulta, independentemente do Briefing.
- A pertinência A05 por período conta só documentos exibíveis agora; documento oculto sai da
  contagem, e as dimensões do ChatGPT (material externo) permanecem (teste).
- Nenhum vínculo restrito novo: a análise parte de um documento já listado no Briefing.

### 1.3 Verificação

| Verificação | Resultado |
| --- | --- |
| Python | `tests/test_briefing.py` com o teste de temas e direitos; 86 aprovados nas suítes afetadas |
| Frontend | 381 testes (21 do Briefing: análise a partir do reporte e da tabela, documento não exibível sem consultas, temas por período), lint, Prettier, `tsc`, build e checagem de layout |
| Navegador, dados reais | Painel de temas por período; análise de "Cross-sector AMR assessment in Albania" com A06 C0 (menção com trecho), C1-v2 vazio, C1-v3 vazio nas quatro variantes, A08 C0 e C1-v2 aceitos com trechos, C1-v3 rejeitado em quatro variantes e sem frase nas duas A08-iso, A09 C0 S34 1 com critérios e A09 C1-v2 incompleto; caminho reporte de 09/10 → achado → análise no celular (375 px, sem rolagem horizontal após a correção); console sem erros |

### 1.4 Limitações

- A análise mostra o que está selado; não há anotação humana nem métrica supervisionada.
- C1-v3 é exibida por variante, sem vencedora (encerramento `NONE_ELIGIBLE_AND_SATISFACTORY`).
- O E23 continua conjunto de desenvolvimento e demonstração, não validação independente.

## 2. E3-B — preparação do piloto com documentos reais (proposta)

### 2.1 Ponto de partida

Fontes citadas nos reportes semanais sem documento ARIES exibível (regra única do E1): **33**.
Por decisão do responsável (22/11/2026), **todas são consideradas elegíveis quanto a direitos**
de coleta, armazenamento, processamento e exibição. A elegibilidade técnica continua sendo
filtrada.

| Domínio | Fontes | Tipo provável | Identificador |
| --- | --- | --- | --- |
| who.int | 8 | comunicado oficial (DON, notícias) | URL |
| nature.com | 7 | artigo científico | DOI (7), PMID (2) |
| ecdc.europa.eu | 5 | comunicado oficial | URL |
| paho.org, iris.paho.org | 3 | comunicado oficial | URL |
| frontiersin.org | 2 | artigo científico | DOI |
| demais (bmj, cdc, springer, microbiologyresearch, pubmed, icars, gov.uk, apnews) | 8 | artigo, comunicado, notícia | DOI (2), PMID (1), URL |

Verificação declarada: 5 verificadas, 27 pendentes, 1 com acesso falho.

### 2.2 Reuso técnico

| Componente | Situação | Uso no piloto |
| --- | --- | --- |
| A02 — coletor PubMed (`aries.collection.pubmed`) | consulta por termo (`CollectionRequest.query`), aceita `PMID[uid]` e `DOI[doi]`; devolve RawDocument com resumo | **caminho principal**: artigos com PMID ou DOI indexado |
| A01/A03 — coletor RSS | só itens presentes num feed; itens de out./nov. podem já ter saído dos feeds | secundário: comunicados ECDC/WHO, se ainda no feed |
| Páginas HTML (WHO DON, PAHO, gov.uk) | não há coletor HTML; o caminho existente é o trecho editorial revisado (`prospective_batch`, `reviewed-editorial-ranges-v2`), que exige revisão humana de faixas | fora do piloto v1 |
| A04 — preparação, ingestão ARIE/1 | reutilizável | sem mudança |
| Grafo S42-M (A05 regra, A06 regra, A08 extrativo, S34) | o mesmo da D4 e da C0 | sem mudança; sem LLM |
| D4 / D4-S | D4 só coleta RSS; D4-S só aceita replay da fixture autoral e recusa `LIVE_COLLECT` | **não usados**; a restrição da D4-S permanece |
| Catálogo E1 e Briefing E2 | ligam fontes a documentos por identidade exata | estendidos para uma terceira população "piloto" |

### 2.3 Seleção preliminar (4 documentos + 2 reservas)

Critérios: identidade verificável (DOI ou PMID), relevância para AMR ou Saúde Única, diversidade
de dimensão e de editora, disponibilidade pelo coletor existente (resumo PubMed), ausência de
duplicação com o E23 e com o inventário S51-A.

| # | Identificador | Editora | Dimensão | Por que |
| --- | --- | --- | --- | --- |
| 1 | DOI `10.1038/s41467-026-78346-7`, PMID 42901977 | Nature Communications | alimentar (Salmonella MDR) | verificada; PMID registrado |
| 2 | DOI `10.1038/s41467-026-78836-8`, PMID 42957714 | Nature Communications | ambiental (esgoto hospitalar) | PMID registrado; AMR direto |
| 3 | DOI `10.1186/s12866-026-05603-6` | BMC Microbiology (Springer) | humana (TB-MDR) | verificada; resistência humana |
| 4 | DOI `10.1038/s41467-026-78855-5` | Nature Communications | animal (viroma e resistoma de rebanhos) | verificada; Saúde Única |
| R1 | PMID 42844352 | (a confirmar) | a confirmar | só PMID; relevância a conferir no preflight |
| R2 | DOI `10.3389/fvets.2026.1935777` | Frontiers in Veterinary Science | animal | diversidade de editora |

Os DOIs sem PMID dependem de indexação no PubMed; se não estiverem indexados no preflight, a
reserva entra no lugar. Comunicados oficiais (WHO, ECDC, PAHO) ficam para uma fase 2, por exigirem
RSS ainda vigente ou trecho editorial revisado.

### 2.4 Modificações mínimas propostas (não implementadas)

1. **Pacote novo** `extensions/e3_pilot/`, separado de D4/D4-S (identidades preservadas):
   perfil com lista fechada de identificadores e limites; coleta PubMed pelo coletor existente
   (`PubMedHttpClient`, identificação NCBI no ambiente) **uma única vez**, guardando cada resposta
   bruta com SHA-256 para reabertura por replay; ingestão num ARIE/1 dedicado; análise pelo
   grafo S42-M por documento (mesmos passos do nó `analyze` da D4); registro selado de escrita
   única e reabertura.
2. **Catálogo E1:** população `PILOT_DOCUMENT` com vínculo `SAME_DOCUMENT` às fontes ChatGPT pela
   mesma regra de identidade exata.
3. **Briefing:** documentos do piloto como população própria ("processado no piloto E3-B, regra
   determinística"), com análise lida do registro do piloto; direitos revalidados na leitura.
4. Nenhuma mudança em C0/C1/C1-v3/Q-v2/A09-P2, D4 ou D4-S.

### 2.5 Protocolo proposto

| Item | Proposta |
| --- | --- |
| Fontes | lista fechada da seção 2.3 (4 + 2 reservas), só PubMed |
| Versões elegíveis | registro PubMed na data da coleta; versão registrada por hash |
| Limites | no máximo 5 documentos; no máximo 2 consultas E-utilities por documento; execução de poucos minutos; sem retry além do coletor |
| Aquisição | `LIVE` só no PubMed, uma vez, supervisionada; depois só replay |
| Deduplicação | identidade exata (PMID, DOI) contra E23, inventário S51-A e o próprio ARIE/1 |
| Interrupção | falha de rede ou contrato encerra sem análise parcial confirmada; nada é reenviado automaticamente |
| Resultados esperados | por documento: RawDocument, preparação, A05, A06 (menções e eventos), A08 extrativo, S34; registro selado e vínculo com a fonte ChatGPT |
| Avaliação funcional | coleta e reabertura íntegras; vínculo correto com a fonte; análise visível no Briefing com estados explícitos; zero alertas |
| Reabertura e auditoria | replay da resposta bruta com hash; reabertura do registro; teste de adulteração |
| Custo | sem LLM e sem GCP (grafo determinístico); só consultas públicas ao NCBI |

**Natureza:** demonstração funcional sobre documentos reais, **não** validação científica dos
agentes; sem métrica supervisionada nem referência.

### 2.6 Riscos

- DOIs recentes ainda não indexados no PubMed (mitigado pelas reservas).
- Resumo PubMed é escopo menor que o texto integral; resultados do A06/A08 refletem só o resumo.
- Política de uso do NCBI (identificação e limite de taxa) precisa estar configurada.
- Rótulo A05 em artigo de Saúde Única sem AMR explícito pode sair irrelevante (escopo do guia).
