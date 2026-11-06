# Demonstração local S50-A/A09

Procedimento sanitizado para bundles autorais privados compatíveis. Nenhum bundle
é distribuído neste documento. Dependências Python/frontend devem estar instaladas
conforme [desenvolvimento](development.md). Executar os comandos na raiz do repo.

## Seleção e reabertura

Escolher quatro resultados autorais previamente persistidos e verificáveis com
o software produtor correto. Diretórios canônicos sob `<repo>/data`, sem symlinks.
Não copiar um bundle selado de `/tmp` presumindo que referências internas continuarão
válidas. Se não houver resultado compatível, usar os construtores/testes existentes
em procedimento TEST_ONLY autorizado separadamente; não editar hashes ou recibos.

```sh
export ARIES_S35_OUTPUT="$PWD/data/PRIVATE_DEMO/s35/bundle"
export ARIES_S37_OUTPUT="$PWD/data/PRIVATE_DEMO/s37/result"
export ARIES_FUNCTIONAL_BATCH_OUTPUT="$PWD/data/PRIVATE_DEMO/functional/batch"
export ARIES_PROSPECTIVE_BATCH_OUTPUT="$PWD/data/PRIVATE_DEMO/prospective/execution"
export PYTHONPATH="$PWD/src:$PWD/extensions:$PWD/experimental:$PWD"
```

`PRIVATE_DEMO` é placeholder, não um diretório que será criado automaticamente.
Confirmar que cada diretório existe e corresponde à sua origem. O servidor reabre
S35/S37 pelos adaptadores históricos e os lotes por `Presentation`, que chama
`functional_batch.workflow.reopen()` e `prospective_batch.workflow.reopen()`.
Uma falha de software produtor requer o produtor correto ou uma nova fixture
isolada autorizada; não enfraquecer o validador histórico.

Reabertura explícita sem agentes (imprime apenas PASS, sem conteúdo documental):

```sh
.venv/bin/python - <<'PY'
import os
from pathlib import Path
from demo.s38.presentation import Presentation as Historical
from demo.s50.presentation import Presentation as Batch
for cls, kind, variable in (
    (Historical, "HISTORICAL_S35", "ARIES_S35_OUTPUT"),
    (Historical, "PROSPECTIVE_S37", "ARIES_S37_OUTPUT"),
    (Batch, "FUNCTIONAL_BATCH", "ARIES_FUNCTIONAL_BATCH_OUTPUT"),
    (Batch, "PROSPECTIVE_BATCH", "ARIES_PROSPECTIVE_BATCH_OUTPUT"),
):
    cls(kind, Path(os.environ[variable])).overview()
    print(kind, "CANONICAL_REOPEN_PASS")
PY
```

## Servidores e consultas

```sh
.venv/bin/python -m demo.s38.server \
  --historical-bundle "$ARIES_S35_OUTPUT" \
  --prospective-bundle "$ARIES_S37_OUTPUT" \
  --s50-functional-batch "$ARIES_FUNCTIONAL_BATCH_OUTPUT" \
  --s50-prospective-batch "$ARIES_PROSPECTIVE_BATCH_OUTPUT" \
  --host 127.0.0.1 --port 8766
```

Em outro terminal, na raiz:

```sh
cd frontend
export ARIES_API_TARGET=http://127.0.0.1:8766
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Testar ambas as origens, diretamente e pelo proxy:

```sh
curl --fail --silent --show-error --output /dev/null --write-out '%{http_code}\n' \
  'http://127.0.0.1:8766/api/s50/overview?source=FUNCTIONAL_BATCH'
curl --fail --silent --show-error --output /dev/null --write-out '%{http_code}\n' \
  'http://127.0.0.1:5173/api/s50/overview?source=FUNCTIONAL_BATCH'
curl --fail --silent --show-error --output /dev/null --write-out '%{http_code}\n' \
  'http://127.0.0.1:8766/api/s50/overview?source=PROSPECTIVE_BATCH'
curl --fail --silent --show-error --output /dev/null --write-out '%{http_code}\n' \
  'http://127.0.0.1:5173/api/s50/overview?source=PROSPECTIVE_BATCH'
```

Selecionar `query_identity` retornado pelo overview da mesma origem e usar
`/api/s50/document?source=FUNCTIONAL_BATCH&id=<query_identity>` nos dois servidores.
Exigir 200 e comparar identidades/versionamento com uma verificação local que não
registre o corpo nem conteúdo documental. Para S35/S37 consultar
`/api/overview?kind=HISTORICAL_S35` e `?kind=PROSPECTIVE_S37`, mantendo os contratos
distintos. Não registrar PASS somente porque a página React carregou.

## Inspeção e diagnóstico

Abrir `http://127.0.0.1:5173/s50`. Conferir documento e versão, proveniência,
A05/A06/A08, spans, negação/incerteza, referências RAG, explicação A09 e limitações.
Fixture experimental deve manter score nulo e alerta false. Não mostrar texto
irrestrito de chunks nem promover evento textual a confirmação epidemiológica.
Encerrar servidores com Ctrl+C ao concluir.

HTTP 403: conferir Host/Origin exatos, porta, método e allowlist; não liberar
`/api/*`. HTTP 409: conferir variáveis, diretórios, software produtor, schemas,
hashes e direitos. `PRIVATE_DATA_PATH_REQUIRED` exige caminhos sob `data/`;
o runbook não autoriza editar os bundles para remover a rejeição. Erros não devem
expor caminhos privados ou recibos. Guardar diagnóstico detalhado privadamente.

TEST_ONLY é finalidade de fixture, SIMULATED é proveniência da execução anterior,
LIVE implica inferência real e autorização independente. Consultar um resultado
não executa agentes, modelo, embeddings ou recuperação. A demonstração não prova
avaliação científica nem participação humana especializada.

Detalhe redigido, troca visual de origem, mobile, teclado/acessibilidade e inspeção
S34 0/1/2 permanecem `DEFERRED / NOT_VERIFIED` no backlog UI/UX. O desktop já
demonstrado não constitui aceite visual integral. Ver [fechamento](s50-a09-technical-closure.md).
