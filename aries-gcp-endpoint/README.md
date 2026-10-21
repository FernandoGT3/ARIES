# ARIES — endpoint privado gpt-oss-20b na GCP (Compute Engine / CPU)

**Escopo:** implantação manual de desenvolvimento; NÃO é um incremento S31 e NÃO executa A/B nem classifica os 60 documentos. O modelo open-weight escolhido no S29 é preservado. Estes scripts versionados descrevem infraestrutura experimental reproduzível, não um ambiente de produção. Execute a partir do seu computador Linux/WSL com `gcloud` autenticado.

## Arquivos

- `.env.example`: configuração explícita (copiar como `.env`).
- `gcp.sh`: CLI de provisionamento, túnel, bloqueio de rede e desligamento.
- `guest/setup_vm.sh`: instala/builda `llama.cpp` no commit do S29/S30, cria serviço systemd com chave de API e timer de desligamento.
- `guest/download_model.sh`: adquire GGUF por revisão fixa e valida SHA-256/tamanho.
- `guest/systemd/aries-session-stop.*`: proteção prospectiva S43 de 55 minutos;
  ainda não instalada no guest.
- `guest/install_s43_safety.sh`: instalador futuro das duas unidades S43; requer
  janela autorizada e `terminationTime`/STOP já confirmado.
- `client_test.py`: requisição HTTP compatível com OpenAI, **apenas texto artificial**;
  importá-lo não lê chave nem executa HTTP, e a chamada ocorre somente via CLI.

## Antes de começar

1. GCP: projeto EXISTENTE com faturamento Free Trial ativo. Ative orçamento e alertas pelo console ou `gcloud billing budgets create` com permissões apropriadas. **Alertas não impõem teto automático.**
2. Google Cloud CLI instalada e autenticada (`gcloud auth login`). Instalar `python3` local para o cliente.
3. Você deve poder criar Compute Engine, VPC/subnet, firewall e usar IAP/OS Login. Em projetos com IAM restrito, conceda à sua identidade `roles/iap.tunnelResourceAccessor`, `roles/compute.osAdminLogin` e permissões administrativas do Compute Engine (ou peça ao administrador); permissões de criação de VPC/firewall também são necessárias. Não adicione papel `Editor` a uma conta de serviço.
4. Consulte as cotas da **zona escolhida** e o saldo de créditos. No Free Trial, não tente GPU, Marketplace ou aumento de cota.
5. O runtime é CPU-only e a configuração inicial é E2 standard 8: 8 vCPU, 32 GiB RAM. Se a carga 32k exceder a memória, aumente para 64 GiB com VM DESLIGADA e reexecute preflight — sem alterar retrospectivamente o S29/S30.

## Passos de criação

```bash
cp .env.example .env
# Edite .env e coloque seu PROJECT_ID REAL (não inclua credenciais no arquivo)
./gcp.sh precheck
./gcp.sh create
./gcp.sh upload
./gcp.sh install
./gcp.sh download
./gcp.sh get-key
./gcp.sh lockdown
./gcp.sh enable-server
```

`install` compila um commit fixado do `llama.cpp`; `download` pode transferir ~12,1 GB e ter duração significativa. São duas fases separadas para facilitar diagnóstico e retomada. Você paga computação enquanto a VM está ligada, mesmo durante download/instalação.

As fontes são GitHub e Hugging Face acessadas diretamente da VM. **A VM tem um endereço IPv4 público EFÊMERO para saída de rede; isso NÃO significa que o endpoint fique público.** A VPC é dedicada, por padrão não aceita conexões ingressantes, exceto SSH pela origem do IAP `35.235.240.0/20`, e a API escuta somente em `127.0.0.1` dentro da VM. Nenhuma regra abre 8080. Para zero IP externo seria necessário configurar NAT ou outra estratégia de egress/cópia de artefatos, com mais custo/complexidade.

## Exemplo de consumo do endpoint (autenticado)

Abra o túnel na **primeira janela**:

```bash
./gcp.sh tunnel
```

Na **segunda janela**, neste diretório:

```bash
python3 client_test.py
```

Endpoint local: `http://127.0.0.1:8080/v1/chat/completions`. O IAP controla quem pode estabelecer o túnel SSH; o `llama-server` exige adicionalmente um segredo Bearer de 32 bytes gerado no guest e salvo em `.secrets/aries_api_key` pela operação `get-key` (permissões locais restritas). Nenhuma chave é colocada na linha de comando do serviço ou no Git. Integração futura com ARIES pode usar a mesma base URL e a chave local — não conectar diretamente `localhost` da GCP a outros servidores sem túnel/autenticação próprios.

**Nota de compatibilidade:** o commit do runtime, embora seja o mesmo código-fonte planejado no S29/S30, terá novo hash binário após compilação no guest. Suporte a Harmony, JSON e contexto 32k precisa ser validado no ambiente real. Este teste simples não comprova equivalência com o renderer/contrato S29 nem autorização para Machine Pass A/B.

## Bloquear saída de rede após instalar

Depois de baixar o modelo e recuperar a chave, o roteiro **obriga** a negar egress iniciado pela VM antes de permitir o início do servidor:

```bash
./gcp.sh lockdown
# Verifique IAP/SSH; o comando enable-server recusa iniciar sem esta regra.
# Se precisar atualizar pacotes, primeiro pare o serviço e libere egress:
./gcp.sh connect
# (dentro da VM) sudo systemctl stop aries-llm
# (volte ao computador) ./gcp.sh unlock-egress
# Após atualizar, use ./gcp.sh lockdown e ./gcp.sh enable-server novamente.
```

O firewall de saída é **adicional** ao binding loopback e à autenticação. Bloqueá-lo impede downloads e atualizações; mantenha somente durante o período operacional. As respostas do SSH/IAP usam conexão estabelecida no firewall stateful; teste conforme seu ambiente e desfaça o bloqueio se necessário. **Não transfira materiais reais do estudo** antes das autorizações de direitos, região, retenção, controles de terceiros e gates do ARIES.

## Economia, desligamento e remoção

```bash
./gcp.sh status
./gcp.sh stop
./gcp.sh start
# Quando não precisar mais da VM nem dos pesos nela:
./gcp.sh delete
./gcp.sh delete-network
```

- O serviço `aries-llm` inicia automaticamente após a VM voltar a ligar, se tiver o modelo válido.
- Existe um timer histórico para **desligamento 4 horas após o boot**. Não o trate
  como proteção suficiente nem o desabilite numa sessão S43. O timer prospectivo
  de 55 minutos permanece NOT DEPLOYED; sua futura instalação deve ocorrer sob o
  prazo administrativo aprovado e ser seguida por atestação e stop confirmado.
- `stop` para custo de vCPU/memória; disco persistente, snapshots e eventuais IPs estáticos seguem cobrados. O IP usado aqui é efêmero; a cobrança de IP externo enquanto atribuído deve ser considerada.
- `delete` APAGA O DISCO de boot e os pesos locais, sem backup. A documentação/artefatos experimentais autorizados devem ser exportados antes; **não publique resultados privados no Git**.
- Para aumentar RAM: `./gcp.sh stop && ./gcp.sh resize e2-highmem-8 && ./gcp.sh start` (verifique custo/cotas antes).
- Custo computacional de referência de `e2-standard-8` em `us-central1`: ~US$0,268/h + armazenamento/rede/IP e outros serviços. Preços, cotas e custos podem variar por região/conta/tempo.
- Configure alertas de orçamento, preferencialmente limiares de 50%, 80%, 100%. Alertas comuns não suspendem recursos automaticamente.

## Diagnóstico

```bash
./gcp.sh connect
# Na VM:
sudo systemctl status --no-pager aries-llm
sudo systemctl list-timers aries-auto-stop.timer
free -h
sudo sha256sum /opt/aries/models/gpt-oss-20b-MXFP4.gguf
# Modelos não devem gravar prompts/analysis no journal: StandardOutput/Error=null.
# `systemctl status` dá estado/códigos básicos, não o texto das requisições.
```

Se o `llama-server` não carregar com 32k, não diminua o contexto dos 60 silenciosamente. Faça testes artificiais menores explicitamente identificados como exploratórios. Se a VM for redimensionada, registre host, consumo e resultado no dossiê técnico em novo binding prospectivo.

## Proveniência

- Modelo: `ggml-org/gpt-oss-20b-GGUF`, revisão `ef9b12f2ff56c69cf32153a02784e7a3c88bf524`, arquivo `gpt-oss-20b-MXFP4.gguf` de 12.109.566.624 bytes, SHA-256 `27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901` (S29/S30).
- Runtime fonte: `llama.cpp`, commit `d81235049384534c167caea52b85a694f6103d14` do S29/S30; binário recompilado deve ser identificado pelo próprio digest.
- GGUF é conversão da `ggml-org`, não publicação GGUF original da OpenAI; esta limitação de proveniência permanece.
- Política científica: S24 `PENDING`, guia `NOT FROZEN`, nenhum A/B, nenhuma anotação humana ou avaliação científica liberada neste pacote.

## Referências oficiais

- [Free Trial GCP](https://docs.cloud.google.com/free/docs/free-cloud-features)
- [IAP TCP forwarding](https://docs.cloud.google.com/iap/docs/using-tcp-forwarding)
- [Cloud Run GPU](https://docs.cloud.google.com/run/docs/configuring/services/gpu)
- [Preço E2](https://cloud.google.com/products/compute/pricing/general-purpose)
- [llama.cpp servidor](https://github.com/ggml-org/llama.cpp/tree/master/tools/server)
- [Modelo GGUF](https://huggingface.co/ggml-org/gpt-oss-20b-GGUF)
