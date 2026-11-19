# TCC II — E2: Briefing ARIES integrado

**Status:** IMPLEMENTADO E VERIFICADO OFFLINE E NO NAVEGADOR em 19/11/2026; **não commitado**.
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

**Geração real:** `data/aries-briefing-20261119/v2`, com configuração privada `config.json`.
Uma geração independente (`v3`) produziu partes idênticas. `v1` é anterior à correção da
identidade das vistas e não é usada.

| Indicador | Valor |
| --- | --- |
| Períodos | 11 (1 execução automática comprovada, 3 reconstruções de 14/11, 4 reportes sem evidência de execução, 3 sem texto) |
| Achados | 97 nos reportes, 161 no acervo complementar |
| Fontes | 157: 7 verificadas, 149 pendentes, 1 com acesso falho; 23 com documento analisado pelo ARIES |
| Fontes citadas nos reportes e não processadas pelos agentes | 33 |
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
  inseguro, processamento incoerente e período de outro registro.

## 4. Verificação

| Verificação | Resultado |
| --- | --- |
| Python: `tests/test_briefing.py` | 10 casos: determinismo, reabertura, proveniência, junção com ARIES, título oculto sem direito de exibição, fontes, adulteração recusada, rotas do servidor, fora da assinatura A09-P2 |
| Python: suítes afetadas (Briefing, catálogo, S51 link, A09-P3, S38, compat A09-P2) | 79 aprovados |
| Frontend | 369 testes (9 do Briefing, 1 do proxy), lint, Prettier, `tsc`, build e checagem de layout (204 combinações) |
| Navegador (dados reais) | panorama, lista de 11 reportes, reporte de 23/10, abertura do documento E23 a partir da fonte citada, aba de documentos, visão móvel 375 px sem rolagem horizontal, console sem erros |
| Integridade | sem diferença em `demo/s51`, `demo/a09`, A09-P2, S42-M, C1, D4 e D4-S; E23 byte a byte inalterado; systemd intacto |

## 5. Limitações

- O Briefing é um retrato do momento da geração: títulos E23 seguem o direito de exibição
  daquele instante; o detalhe aberto no portal revalida os direitos na hora.
- Descrições de achados vêm com marcação Markdown da exportação, exibida como texto.
- O vínculo fonte–documento é identidade bibliográfica; não verifica conteúdo.
- O E23 serve a desenvolvimento, demonstração e regressão, não a validação independente.

## 6. E3 — avaliação dirigida pelas limitações observadas

| Classe | Proposta | Justificativa observada |
| --- | --- | --- |
| Apresentação (não melhora agentes) | renderizar Markdown seguro nas descrições; mostrar no cartão as menções A06 e trechos A08 do documento ligado; sinalizar divergência entre destaque do ChatGPT e decisão ARIES | ex.: o caso Shamonda foi destacado no reporte de 23/10 e classificado irrelevante pela C0 |
| Cobertura (maior lacuna) | levar as 33 fontes citadas e não processadas ao pipeline D4 | exige decisão de direitos para coleta real; o caminho D4 atual só aceita a fixture autoral |
| Algoritmos | revisar a gramática de eventos A06 (zero eventos na C0) e a seleção extrativa A08 | tratar o E23 como conjunto de desenvolvimento, sem alegar validação |
| Novos experimentos com LLM | só com pré-registro próprio | a C1-v3 terminou sem condição elegível |

Uma apresentação mais informativa não torna um agente cientificamente melhor; as três classes
são independentes.
