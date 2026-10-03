# Configuração local

JSON local: caminho e --database opcional. PubMed: comando `ingest pubmed`, query e
banco obrigatórios, limites/timeout/retries via opções e NCBI_EMAIL/NCBI_TOOL/NCBI_API_KEY
via ambiente. `.env` não é carregado; [.env.example](../.env.example) só contém nomes.
Sem banco padrão, pai deve existir. Credenciais não entram em fixtures, logs ou Git.

Parâmetros, limites e códigos estão centralizados em [development.md](../docs/development.md).
Condições oficiais em [fontes](../docs/04-data-sources.md#verificação-oficial-de-acesso-pubmed--s9).
Recorte e metas do estudo foram decididos em S15; configuração de modelos continua pendente; aquisição histórica limitada foi implementada em S16. Nenhuma tecnologia-alvo é ativada.


RSS: `ingest rss` exige --source-id próprio, --feed-url HTTPS público verificado e
--database; --source-name e limites são opcionais. Não há URL default, autenticação
RSS, query científica implícita ou .env autoload. Ver [comandos/limites](../docs/development.md#rss-manual--p2-02).

[calibration-selection-v1.json](calibration-selection-v1.json): plano prospectivo S15,
seed, idioma/janela e quotas fonte×estrato para 60. CLI `annotations select --plan`
consome explicitamente o arquivo junto a pool/raw/prepared locais. Não coleta nem
infere labels/direitos. Mudanças exigem registro/versionamento compatível; não é
configuração de classifier. [Algoritmo e limites](../docs/classification-annotation-protocol-v1.md#universo-e-amostragem--oq-007-closed).

[historical-acquisition-v1.json](historical-acquisition-v1.json): queries por estrato,
20 partições mensais, frames/limites/seed e feed oficial para `historical acquire`.
Não altera quotas de calibration-selection-v1.json. Limite v1: 90 tentativas PubMed;
2 requests/s, 20s timeout, até 3 tentativas por chamada nos clientes existentes.
Sem paginação histórica RSS presumida. `--permissions` aponta lista JSON privada
ContentPermission por hash observado, não política uniforme por fonte. Omissão
significa todos desconhecidos/reference_only; nunca usar arquivo de grants fictícios
para adquirir elegibilidade. [Comandos](../docs/development.md#aquisição-histórica--s16).


S17: `python -m aries.reaudit` aceita `--base`, `--output` e, no report offline,
`--audits`/`--plan`; aquisição exige `--allow-network`. PubMed consome NCBI_EMAIL
do ambiente. O plano S15 continua inalterado: a reauditoria verifica publicação
`[dp]/pdat` com recibos por item, sem substituir datas do raw nem criar N=60.
A vista S17 ainda não é entrada do sampler histórico v1; a integração pertence ao
checkpoint futuro de seleção. Limites operacionais e comandos efetivos em
[development.md](../docs/development.md#reauditoria-de-elegibilidade--s17).

S18: `historical-expansion-v1.json` fixa prefixo 10 (antes 3) e budget 60; só frames
PubMed deficitários já descobertos. `python -m aries.expansion plan|pubmed|report`
usa `--base`, `--audits`, `--output`; aquisição requer plano salvo + `--allow-network`
e NCBI_EMAIL no ambiente. Sem comando de seleção. [Método](../docs/governed-expansion-v1.md)
e [execução](../docs/development.md#expansão-governada--s18). Configuração S15 intacta.

S19: [ecdc-capacity-v1.json](ecdc-capacity-v1.json) fixa orçamento de tentativas,
intervalo, páginas por query, versão do parser e hash do plano S15. Sem credenciais.
[Validação e comandos](../docs/development.md#capacidade-histórica-ecdc--s19).

S20: [calibration-design-v2.json](calibration-design-v2.json) fixa N=60, margens 36/24
e 21/18/15/6, versões e vínculo SHA-256 ao plano histórico. Não contém quotas por
célula nem dados reais; consumidores `python -m aries.calibration_capacity` (S20)
e `python -m aries.calibration_selection` (S21).
calibration-selection-v1 permanece necessário ao replay/lineage S15–S19; não alterá-lo
para satisfazer v2. Seletor antigo não aceita o novo desenho.
[Reprodução offline](../docs/development.md#viabilidade-marginal-da-calibração--s20).

S21 não cria configuração de quotas nova. select exige --confirm-human-checkpoint,
--capacity-proof e diretório --output novo; diagnose escreve só contagens e verify
reabre o bundle. Mesmos --base/--audits/--run/--design/--historical-plan; sem rede ou
credenciais. [Comandos](../docs/development.md#seleção-determinística-da-calibração--s21).
