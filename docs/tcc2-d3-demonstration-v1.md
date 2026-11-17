# TCC II — D3: demonstração funcional reproduzível do ARIES (v1)

**Status:** verificada localmente em 17/11/2026, em navegador real, sobre resultados já
persistidos. Nenhuma inferência, experimento, operação GCP ou nova derivação foi
executada. A demonstração é **funcional**: não acrescenta evidência científica. Plano
geral em [roadmap](14-roadmap.md#tcc-ii--plano-de-conclusão-após-a-c1-v3-17112026).

## 1. Objetivo

Mostrar à banca o ARIES como protótipo de apoio ao monitoramento de AMR e Saúde Única:
um pesquisador consulta documentos reais, vê classificação (A05), entidades e eventos
(A06), resumo com evidências literais (A08), encaminhamento consultivo (A09), a
comparação entre condições e o resultado experimental encerrado da C1-v3.

## 2. O que é demonstrado e o que não é

| Etapa | Origem real do que aparece na tela |
| --- | --- |
| Fontes | Corpus E23 (23 documentos, 6 fontes), congelado na S51-A; seleção por referência, **sem evidência de aquisição pelos coletores** PubMed/RSS, que existem e são demonstrados à parte |
| Preparação | PreparedDocuments congelados no E23 |
| A05, A06, A08 | Pacotes selados C0 (regras, 07/11), C1-v2 (`gpt-oss-20b`, 11–13/11) e C1-v3 r1 (P13/P7) |
| A09 | Derivação consultiva **posterior** (A09-P2, 16/11) sobre C0 e C1-v2 selados; não faz parte das condições científicas |
| Persistência | Pacotes e registros privados de escrita única, reabertos a cada consulta |
| Portal | React/Vite local sobre o backend S38 somente leitura |

Não houve uma execução contínua da coleta até a priorização: as etapas foram executadas
em momentos distintos e são reabertas pelo portal. A orquestração LangGraph de ponta a
ponta foi demonstrada com fixtures autorais (S42-M, S47, S49), não sobre o E23.

## 3. Requisitos do ambiente

- Python 3.12 com `.venv` do projeto; Node e `frontend/node_modules` instalados.
- Diretórios privados sob `data/` (fora do Git): corpus E23, pacote C0, lote e ledger
  C1-v2, fechamento e decisões C1-v3, registro A09-P2 e pacotes S35/S37 de demonstração.
- Revelação Q-v2 da C1-v3 em diretório privado fora do repositório (`$ARIES_QV2_ROOT`).
- Somente `127.0.0.1`; sem rede externa, GCP ou credenciais.

Hashes de identidade usados na configuração:

| Artefato | SHA-256 |
| --- | --- |
| Corpus E23 | `67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89` |
| Manifesto C1-v2 | `5a56e871b3bab7bd7d901a9797ab744fcb35d30978c55fd458765427186048de` |
| Registro A09-P2 | `1bdbe09258d5e686be0da25bd68a61bfb7b7036a8756207ca55770f3283e3341` |
| Fechamento C1-v3 | `e0c6dc5cce6cedbcae33e72d8701da77523dcdd2009c5ddc11a73bd20c268260` |

## 4. Inicialização e encerramento

Na raiz do repositório, com as variáveis apontando para os diretórios privados:

```sh
export PYTHONPATH="$PWD/src:$PWD/extensions:$PWD/experimental:$PWD"
.venv/bin/python -m demo.s38.server \
  --historical-bundle "$ARIES_S35_OUTPUT" --prospective-bundle "$ARIES_S37_OUTPUT" \
  --s51-corpus "$ARIES_S51_E23_CORPUS" \
  --s51-corpus-sha256 67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89 \
  --s51-c0-results "$ARIES_S51_C0_OUTPUT" \
  --s51-c1v2-batch "$ARIES_S51_C1V2_BATCH" --s51-c1v2-ledger "$ARIES_S51_C1V2_LEDGER" \
  --s51-c1v2-manifest-sha256 5a56e871b3bab7bd7d901a9797ab744fcb35d30978c55fd458765427186048de \
  --a09-output "$ARIES_A09_P2_OUTPUT" \
  --a09-manifest-sha256 1bdbe09258d5e686be0da25bd68a61bfb7b7036a8756207ca55770f3283e3341 \
  --s51-c1v3-closure "$ARIES_S51_C1V3_CLOSURE" \
  --s51-c1v3-closure-sha256 e0c6dc5cce6cedbcae33e72d8701da77523dcdd2009c5ddc11a73bd20c268260 \
  --s51-c1v3-decisions "$ARIES_S51_C1V3_A06" "$ARIES_S51_C1V3_A08" "$ARIES_S51_C1V3_ISO" \
  --s51-c1v3-qv2-reveal "$ARIES_QV2_ROOT/reveal" \
  --host 127.0.0.1 --port 8766
```

Em outro terminal:

```sh
cd frontend
ARIES_API_TARGET=http://127.0.0.1:8766 npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Abrir `http://127.0.0.1:5173/experiments`. Encerrar com Ctrl+C nos dois terminais.
Os lotes S50 (`--s50-*`) são opcionais e ficam fora desta demonstração (seção 9).

## 5. Sequência de navegação para a banca

1. **Objetivo** — cabeçalho de Experimentos: consulta somente leitura; nada é reprocessado.
2. **Documento real** — condição C0, documento `s51v2-sci-006` (posição 2): fonte, data de
   publicação, coleta, direitos, licença e **link para a publicação original**.
3. **A05** — relevante, motivo `EXPLICIT_AMR_PHRASE`, "Ver trecho 1". Contrastes:
   `s51v2-sci-014` (abstenção) e `s51v2e-sci-013` (surto de *Salmonella* classificado como
   irrelevante: infecção não é AMR).
4. **A06** — 14 menções lexicais, "Ver no texto" marca o trecho; aviso de que zero eventos
   não comprova ausência epidemiológica.
5. **A08** — três trechos literais; limitações `EXTRACTIVE_NOT_SCIENTIFICALLY_VALIDATED`.
6. **A09** — fila C0: 11 avaliações S34 com score 1 (desempate pela identidade preparada);
   "Justificativa" de `s51v2-sci-006`; "Abrir resultados A05/A06/A08". Fila C1-v2:
   `s51v2-off-011` ("Apreciação", evidência "fluoroquinolones") e `s51v2-sci-006`
   (pendência técnica por erro operacional).
7. **Comparação C0 × C1-v2** — 16/17 decididos, κ 0,88 descrito como concordância, não
   acurácia; `s51v2-off-007` com A06 rejeitado (`INVALID_LITERAL_EVIDENCE`).
8. **C1-v3** — `NONE_ELIGIBLE_AND_SATISFACTORY`, `selected = null`, quadro H0/C1–C3;
   r6 (`s51v2-off-011`, "Sem frase" em todas as variantes) e r11 (V2 recupera o A08).
9. **Limitações** — seção 10.

## 6. Verificações realizadas (17/11/2026)

| Item | Resultado observado |
| --- | --- |
| Vistas C0, C1-v2, comparação, C1-v3 e A09 | Abrem com os números dos pacotes selados; sem erro no console |
| A05/A06/A08 | Válido, vazio, rejeitado, erro operacional e não encaminhado diferenciados; "válido" sempre qualificado como validade estrutural |
| A09 | C0: 11 `S34_COMPATIBLE` (score 1), 7 `NOT_RELEVANT`, 5 `ABSTAINED`; C1-v2: 9/7/6/1, sem score; 34 vínculos de evidência; `alert_authorized=false`; revisão indicada ≠ revisão realizada |
| C1-v3 | 13 documentos de P13, 4 variantes, nenhuma vencedora, r2 não executável, Q-v2 exploratório |
| Fila → documento → evidência → retorno | Funciona em 1366×900 e 375×812, com foco no título e retorno ao botão de origem |
| Troca de condição | Descarta o detalhe anterior |
| URL original (D3-F1) | Exibida em C0, C1-v2 e C1-v3 quando o detalhe é exibível; `target="_blank"`, `rel="noopener noreferrer"`; foco visível por teclado |
| Resumo A09 no mobile (D3-F2) | Cartões com rótulo em cada número |
| Overflow horizontal | Nenhum nas cinco vistas, em 1366×900 e 375×812; verificação de layout com 204 combinações |
| Foco | Visível (contorno de 2,9 px) em botões, selects, links e tabelas roláveis |
| Contraste | Mínimo de 5,14:1 medido no texto das cinco vistas (heurística, fundos opacos) |
| Erros HTTP | 400, 403, 404, 501 e 503 conforme o contrato S38; 409 é tratado pela interface como bloqueio do contrato |
| Backend indisponível | "Consulta indisponível… Nenhum snapshot anterior foi usado" |

Testes automatizados: `tests/test_s51_source_link.py` (8), regressões A09 e portal S51
(63), frontend (359) e layout (204 combinações).

## 7. Correções feitas na D3

- **D3-F1 — URL original.** `demo/s51/source_link.py` enriquece o detalhe S51 no servidor,
  fora das projeções assinadas pela A09-P2: só para detalhe exibível, reabre o corpus pelo
  validador canônico, confere o hash e a identidade preparada, reavalia o direito corrente
  e aceita só URL http(s) absoluta sem credenciais, devolvida exatamente como gravada. A
  interface valida de novo (`safeUrl`) e o contrato rejeita URL em detalhe redigido.
- **D3-F2 — rótulos no mobile.** `data-label` nas células da tabela-resumo A09.

## 8. Ressalvas para a banca

- Avaliação de qualidade automatizada (`EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD`); sem gold e
  sem revisão humana especializada (decisão H2).
- E23 é conjunto de desenvolvimento; nada se generaliza.
- A09 é encaminhamento consultivo de revisão, não risco epidemiológico; os 11 documentos C0
  pontuáveis têm o mesmo score 1, logo a fila não os diferencia.
- C1-v3: nenhuma configuração selecionada; não há configuração vencedora.
- Não há monitoramento contínuo nem notificações.

## 9. Pendências e limitações

| Item | Classe |
| --- | --- |
| Lotes S50 de demonstração (`functional`/`prospective`) não reabrem com o software atual | Fora da demonstração; exige produtor correto ou nova fixture autorizada |
| Condição selecionada não fica na URL | Ajuste visual adiado |
| Detalhe S51 sem atalho para a avaliação A09 derivada | Ajuste visual adiado |
| Detalhe redigido não observável com dados reais (nenhum documento do E23 redigido) | Coberto por testes automatizados |
| Leitor de tela (Orca) | `NOT_PERFORMED` |
| Abertura da página externa | Ativação verificada; o painel de testes bloqueia novas abas automáticas |
| Agendamento periódico (D4) | Pendente |
