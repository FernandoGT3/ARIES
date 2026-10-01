# Dados

Nenhum corpus científico anotado foi criado ou incluído no Git. Smokes técnicos e o pool parcial S16 foram coletados somente no ambiente local. Conteúdo operacional desta pasta é ignorado pelo `.gitignore`, preservando este README. Referências e evidências do TCC estão documentadas, mas PDFs/artigos originais não foram copiados para o pacote.

Organização futura possível: bruto permitido, versões preparadas, derivados, índices e resultados de avaliação, com manifesto de procedência. Diretórios/formato são TBD. Registrar fonte, consulta, período, versão, acesso/uso e transformações; não substituir originais por resumos.

Corpus privado, dados pessoais, credenciais, embeddings de conteúdo não autorizado e modelos pesados não devem entrar no Git. Fixtures pequenas autorizadas devem ser mantidas em `tests/fixtures/`, com origem e finalidade. Conteúdo sintético precisa ser identificado.

Retenção, remoção, compartilhamento, backup e tratamento de licenças: OQ-021. Não presumir autorização de redistribuição por uma fonte ser pública.

## Banco local da Foundation (S8)

A opção `--database data/aries.sqlite3` persiste a fixture sintética/documento local
no adapter SQLite LOCAL/DEV. Esse banco e sidecars são ignorados pelo Git. Neste estágio S8 não havia corpus coletado; PostgreSQL e FAISS continuam sem implementação. Não promover o arquivo local a
banco definitivo: [contratos e limites](../docs/development.md).

## Pool privado S16

`data/s16-pool-v1/`: pool de 250 referências, raw/prepared projetados, recibo de
execução, estratégia/software/hashes, coverage e agrupamentos conhecidos.
`data/s16-selection-v1/selection.json`: déficit real; nenhum candidato/pacote humano.
`data/s16-raw.sqlite3` e `data/s16-prepared.sqlite3`: snapshots separados ARIE/1 e
ARIP/1. Arquivos ignorados pelo Git; diretórios de artefatos 0700 e JSON 0600.
Permissões Unix não substituem governança/controle de acesso institucional.
Não há texto real copiado: direitos individuais desconhecidos resultaram em projeções
reference_only. Evidência agregada em [development.md](../docs/development.md#aquisição-histórica--s16).
