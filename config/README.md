# Configuração local

JSON local: caminho e --database opcional. PubMed: comando `ingest pubmed`, query e
banco obrigatórios, limites/timeout/retries via opções e NCBI_EMAIL/NCBI_TOOL/NCBI_API_KEY
via ambiente. `.env` não é carregado; [.env.example](../.env.example) só contém nomes.
Sem banco padrão, pai deve existir. Credenciais não entram em fixtures, logs ou Git.

Parâmetros, limites e códigos estão centralizados em [development.md](../docs/development.md).
Condições oficiais em [fontes](../docs/04-data-sources.md#verificação-oficial-de-acesso-pubmed--s9).
Recorte e metas do estudo foram decididos em S15; configuração de modelos e aquisição histórica continuam pendentes. Nenhuma tecnologia-alvo é ativada.


RSS: `ingest rss` exige --source-id próprio, --feed-url HTTPS público verificado e
--database; --source-name e limites são opcionais. Não há URL default, autenticação
RSS, query científica implícita ou .env autoload. Ver [comandos/limites](../docs/development.md#rss-manual--p2-02).

[calibration-selection-v1.json](calibration-selection-v1.json): plano prospectivo S15,
seed, idioma/janela e quotas fonte×estrato para 60. CLI `annotations select --plan`
consome explicitamente o arquivo junto a pool/raw/prepared locais. Não coleta nem
infere labels/direitos. Mudanças exigem registro/versionamento compatível; não é
configuração de classifier. [Algoritmo e limites](../docs/classification-annotation-protocol-v1.md#universo-e-amostragem--oq-007-closed).
