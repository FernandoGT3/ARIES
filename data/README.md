# Dados

Nenhum corpus foi coletado ou incluído. Conteúdo operacional desta pasta é ignorado pelo `.gitignore`, preservando este README. Referências e evidências do TCC estão documentadas, mas PDFs/artigos originais não foram copiados para o pacote.

Organização futura possível: bruto permitido, versões preparadas, derivados, índices e resultados de avaliação, com manifesto de procedência. Diretórios/formato são TBD. Registrar fonte, consulta, período, versão, acesso/uso e transformações; não substituir originais por resumos.

Corpus privado, dados pessoais, credenciais, embeddings de conteúdo não autorizado e modelos pesados não devem entrar no Git. Fixtures pequenas autorizadas devem ser mantidas em `tests/fixtures/`, com origem e finalidade. Conteúdo sintético precisa ser identificado.

Retenção, remoção, compartilhamento, backup e tratamento de licenças: OQ-021. Não presumir autorização de redistribuição por uma fonte ser pública.

## Banco local da Foundation (S8)

A opção `--database data/aries.sqlite3` persiste a fixture sintética/documento local
no adapter SQLite LOCAL/DEV. Esse banco e sidecars são ignorados pelo Git. Não há
corpus coletado, banco PostgreSQL ou índice FAISS. Não promover o arquivo local a
banco definitivo: [contratos e limites](../docs/development.md).
