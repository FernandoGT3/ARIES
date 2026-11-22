# TCC II — E2: Briefing ARIES integrado

**Status:** IMPLEMENTADO E VERIFICADO OFFLINE E NO NAVEGADOR em 19/11/2026 (E2) e 20/11/2026
(E2-F1). **Publicado** em `origin/main` em 22/11/2026: `2d0aa4c` (E1/E2), `d15c465` (E2-F1),
`41e1029` e `0823349` (direitos nas três rotas). Evolução analítica no
[E3-A](tcc2-e3-analytic-evidence-and-pilot-v1.md), local.
Sem LLM, GCP, coleta externa ou alteração de registros selados. Base: catálogo
[E1](tcc2-e1-acervo-catalog-v1.md). O registro gerado fica em `data/` (fora do Git).

## 1. O que o Briefing reúne

| Fonte | Como entra | Estatuto |
| --- | --- | --- |
| Reportes e achados do ChatGPT | catálogo E1 | material externo do responsável: **não** é evidência primária, gold nem resultado dos agentes |
| Fontes citadas | catálogo E1 | referência com verificação `VERIFIED`, `PENDING` ou `FAILED`; link não comprova a fonte |
| Documentos E23 | catálogo E1 + vistas do portal | seleção histórica S51-A, não coleta dos agentes |
| Resultados ARIES | leitores existentes do portal (C0, C1-v2, C1-v3, fila A09), sem alteração | estados, contagens e identidades de consulta; títulos e datas seguem o estado de exibição |

Nenhuma síntese global é gerada: o Briefing agrupa, conta e liga registros existentes.

## 2. E2a — registro selado `aries-briefing-v1`

Código em [`demo/briefing/`](../demo/briefing/) (`build.py`, `record.py`, `presentation.py`,
`__main__.py`), fora das assinaturas da A09-P2. Partes de escrita única, cada uma abaixo de
1 MiB, e recibo com os hashes:

| Parte | Conteúdo |
| --- | --- |
| `overview.json` | estatísticas, períodos (sem texto), 23 documentos E23 com resultados ARIES e menções no acervo, validade e limitações |
| `periods.json` | um período por reporte: proveniência, completude, geração com sua base, recuperação, limitações registradas, texto original e achados com fontes |
| `archive.json` | achados fora dos reportes semanais |
| `sources.json` | fontes com verificação, link seguro, vínculo E23/S51-A, períodos e achados |
| `receipt.json` | hashes das partes, entradas (importação do catálogo, resultados C0, manifesto C1-v2, fechamento C1-v3, manifesto A09) e data de geração |

A reabertura confere recibo, hashes, entradas e `alert_authorized = false`.

```sh
python -m demo.briefing generate --config CONFIG.json --output data/DIR
python -m demo.briefing reopen --output data/DIR
```

**Geração real:** `data/aries-briefing-20261119/v4` (E2-F1), com configuração privada
`config.json`; uma geração independente (`v5`) produziu partes idênticas. `v1`–`v3` são
anteriores (formato sem cobertura e dimensões de Saúde Única) e ficam preservadas sem uso.

| Indicador | Valor |
| --- | --- |
| Períodos | 11 (1 execução automática comprovada, 3 reconstruções de 14/11, 4 reportes sem evidência de execução, 3 sem texto) |
| Achados | 97 nos reportes, 161 no acervo complementar |
| Fontes | 157: 7 verificadas, 149 pendentes, 1 com acesso falho; 23 com documento analisado pelo ARIES |
| Fontes citadas nos reportes (regra única do [E1](tcc2-e1-acervo-catalog-v1.md#31-regra-única-de-cobertura-e2-f1)) | 35; 2 processadas pelo ARIES; 33 não processadas (1 ligada só a candidato S51-A) |
| Documentos E23 | 23, todos com menção no acervo; 2 citados em reportes semanais (09/10 e 23/10) |

## 3. E2b — portal

- **Servidor:** `demo/s38/server.py` acrescenta `--briefing-output` e três rotas somente leitura:
  `/api/briefing/overview`, `/api/briefing/period?period=AAAA-MM-DD|archive` e
  `/api/briefing/sources`. Período inválido → 400, inexistente → 404, sem configuração → 503.
  A visão geral nunca traz o texto original dos reportes.
- **Proxy de desenvolvimento:** `frontend/dev/security.ts` libera só essas três rotas `GET`.
- **Frontend:** página `/briefing` (item "Briefing" na navegação) com:
  - panorama e limitações;
  - abas "Reportes semanais", "Documentos E23" e "Acervo complementar";
  - filtros por proveniência do reporte, verificação da fonte e processamento ARIES;
  - detalhe do reporte com proveniência, datas e texto original rotulado como síntese externa;
  - links externos em nova aba (`noopener noreferrer`);
  - "Analisado pelo ARIES" abre o detalhe S51 existente (painel reutilizado da fila A09).
- **Contrato** `aries-briefing-presentation-v1` validado por zod: recusa alerta, gold, link
  inseguro, processamento incoerente, cobertura incoerente e período de outro registro.

### 3.1 E2-F1 — refinamentos

- **Direitos revalidados na leitura.** O registro é um retrato; antes, um documento cujo
  direito de exibição mudasse depois da geração continuaria com título, data, rótulos e
  justificativas expostos por `/api/briefing/overview`. Agora, a cada consulta, o estado de
  exibição de cada documento é revalidado pela vista C0 do S51 (mesmo mecanismo do detalhe
  S51). Documento não exibível, ou vista ausente (falha fechada), sai redigido: sem título,
  data, rótulos, contagens por etapa, score ou motivo A09; ficam estados, encaminhamento e
  menções no acervo. Teste de regressão: direito revogado depois da geração.
- **Vínculos nas três rotas (auditoria de 20/11).** A política do portal S51
  ([integração, seção 7](s51-portal-integration-v1.md)) nunca projeta URL, DOI ou PMID do E23 e
  só mostra título e fonte de documento exibível; identidade técnica e estados das etapas são
  sempre exibidos. Ligar a URL pública de uma fonte a "analisado pelo ARIES" revelaria a
  identidade bibliográfica de um documento não exibível. Por isso, para documento não exibível
  agora: a fonte pública ligada a ele sai **indistinguível** de uma fonte sem documento ARIES
  (`aries_processed = false`, sem `e23`, base de identidade e candidato S51-A, sem marcador
  próprio); o documento sai dos achados; as menções do documento saem da visão geral; e as
  contagens públicas (por fonte, por período, acervo complementar e cobertura) são recalculadas
  na leitura só com vínculos exibíveis, para que nada seja deduzido por subtração. A interface
  diz "sem documento ARIES exibível", verdadeiro nos dois casos. A referência externa (título e
  URL registrados pelo ChatGPT) continua exibível, e o registro selado guarda a cobertura real.
  Com todos os documentos exibíveis, as contagens públicas são iguais às seladas (teste).
  Teste de regressão nas três rotas.
- **Referências internas** da exportação (`report_reference`, `briefing_id`) não saem pela API.
- **Regra única de cobertura** (catálogo e Briefing usam a mesma função).
- **AMR × Saúde Única, descritivo.** No caso Shamonda, C0 (`NO_RULE_MATCH`) e C1-v2
  (`OUT_OF_SCOPE`) classificaram o documento como irrelevante para AMR, e a A09 o encaminhou como
  não relevante; o reporte do ChatGPT o acompanha como evento zoonótico (dimensões humana e
  animal) e registra que não há relação demonstrada com AMR. O A05 avalia pertinência para
  resistência antimicrobiana, não Saúde Única: é diferença de escopo, não erro de classificação.
  A interface mostra a pertinência AMR atribuída pelo A05 e as dimensões de Saúde Única
  registradas pela exportação, sem criar rótulo nem alterar decisões.
- **Legibilidade.** Componente `SafeText` (sem biblioteca): parágrafos, listas, ênfase, código
  e links em elementos React com texto escapado; nenhum HTML é interpretado; links só para
  http(s) sem credenciais, em nova aba. Avisos explícitos para texto parcial, só síntese e só
  menção.

## 4. Verificação

| Verificação | Resultado |
| --- | --- |
| Python: `tests/test_briefing.py` | 13 casos: determinismo, reabertura, proveniência, junção com ARIES, título oculto sem direito de exibição, fontes, adulteração recusada, rotas do servidor, fora da assinatura A09-P2, direito revogado após a geração, falha fechada sem vista, regra única e ausência de referências internas |
| Python: `tests/test_briefing_catalog.py` | 17 casos, incluindo a regra de cobertura |
| Python: suítes afetadas (Briefing, catálogo, S51 link, A09-P3, S38, compat A09-P2, D4, D4-S) | 145 aprovados |
| Frontend | 375 testes (15 do Briefing, 1 do proxy), lint, Prettier, `tsc`, build e checagem de layout (204 combinações) |
| Navegador (dados reais, `v4`) | panorama com 33 de 35, reporte de 23/10 com Markdown renderizado com segurança, nota de escopo AMR × Saúde Única no caso Shamonda, abertura do documento E23, visão móvel 375 px sem rolagem horizontal, console sem erros; API real sem referências internas e com `display_revalidated` |
| Integridade | sem diferença em `demo/s51`, `demo/a09`, A09-P2, S42-M, C1, D4 e D4-S; E23 byte a byte inalterado; systemd intacto |

## 5. Limitações

- O registro selado guarda o retrato da geração; a API redige o E23 conforme o direito vigente
  (E2-F1), mas o arquivo privado em `data/` continua com o retrato completo.
- O renderizador cobre um subconjunto de Markdown; tabelas e marcações raras aparecem como texto.
- O vínculo fonte–documento é identidade bibliográfica; não verifica conteúdo.
- O E23 serve a desenvolvimento, demonstração e regressão, não a validação independente.

## 6. E3 — proposta enxuta (não iniciada)

Somente apresentação e diagnóstico, com os registros selados existentes; sem LLM, GCP ou novo
experimento. Distinção obrigatória: apresentação mais informativa não é agente melhor.

| Item | O que mostrar | Origem (sem recálculo) |
| --- | --- | --- |
| A06 | menções e eventos candidatos do documento ligado, com trecho literal, categoria, negação e incerteza | detalhe S51 (C0/C1-v2) e eventos de suporte A09 |
| A08 | trechos de resumo com estado de validade por condição (C0 extrativo; C1-v2 válido/inválido; C1-v3 por variante, sem vencedora) | vistas C0, C1-v2 e C1-v3 |
| A09 | justificativa consultiva (motivo, etapa, indicação de revisão não realizada), sem alerta nem risco | fila A09-P3 |
| AMR × Saúde Única | pertinência AMR do A05 lado a lado com as dimensões de Saúde Única registradas pelo ChatGPT | já disponível (E2-F1); E3 só agrega por período |
| Diagnóstico | lista de casos que justificariam mexer em algoritmos | ver abaixo |

**Problemas que realmente justificariam mudar algoritmos** (a confirmar no E3, com o E23 só
como conjunto de desenvolvimento):

1. **Cobertura:** 33 de 35 fontes citadas nos reportes não foram processadas. É a maior lacuna,
   e não se resolve no A06/A08: exige coleta real autorizada (decisão de direitos) pelo caminho
   D4.
2. **A06 sem eventos:** a gramática da C0 gerou zero eventos no E23; avaliar se a ausência é do
   texto ou da gramática, examinando as menções exibidas.
3. **A08 inválido na C1-v2/C1-v3:** quantificar, por documento, trechos inválidos versus
   ausência de frase adequada, já registrados nas vistas.
4. **Escopo do A05:** decidir se Saúde Única sem AMR deve continuar fora do escopo
   (guia S15) — decisão de protocolo, não de algoritmo.

Novas condições com LLM só com pré-registro próprio.
