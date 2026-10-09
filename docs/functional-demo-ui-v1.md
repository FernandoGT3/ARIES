# Interface local de demonstração — S36-P

Apresentação consultiva dos resultados experimentais existentes, associada à fatia
de visualização de FR-009, NFR-001/002/004/005/006/007 e AO-04/AO-05. Não implementa
notificações, liberação de alertas ou validação humana. [Resultados da demonstração](development.md#interface-local-de-demonstração--s36-p).

## Arquitetura e compatibilidade

Navegador local → HTTP stdlib em `demo/s36/server.py` → `inspect`/`show` S35-P →
bundles e referências privadas validados pelo S35. HTML/CSS/JavaScript nativo em
`demo/s36/static/`, sem CDN, dependências novas, subprocessos de consulta ou bancos.

O fingerprint S35 está definido em `functional_pipeline.workflow.software()`:
todos os arquivos `*.py` sob **src/aries**, recursivamente, com caminhos absolutos
e hashes. `demo/s36/` fica fora desse universo por sua definição original. Nenhum
arquivo em src/aries, manifest, recibo ou verificador histórico foi alterado.
Testes e documentação também não pertencem ao fingerprint. O bundle real S35
continua compatível no checkout original. Mover o checkout/referências pode exigir
reabertura sob o ambiente histórico compatível; a interface não remapeia recibos.

O servidor não lê JSON privados diretamente. A visão geral usa inspect e show
para enriquecer cada item com data e descrição já autorizadas. Oito documentos
permitem essa solução simples sem cache ou índice adicional. Respostas completas
só são enviadas após as consultas terminarem; falha não libera resultados parciais.
S35 é a autoridade para direitos, exclusões, hashes, contratos e proveniência.

## Inicialização e navegação

Na raiz do repositório, com o venv existente e a variável apontando para o bundle
privado S35 compatível:

```sh
PYTHONPATH=src .venv/bin/python demo/s36/server.py \
  --bundle "$ARIES_S35_OUTPUT" --host 127.0.0.1 --port 8765
```

Abra `http://127.0.0.1:8765`. A porta é configurável (0 escolhe uma livre, impressa
no terminal); host diferente de 127.0.0.1 é recusado. O recibo S35 já contém as
referências necessárias: nenhuma origem privada é adivinhada pela interface.
Bundle indisponível permite abrir a estrutura da página, mas bloqueia a consulta
com mensagem visível. Encerre com **Ctrl+C**; o servidor fecha o socket e aguarda
o término das requisições em andamento. Conexões têm timeout de 10 segundos.

- **Visão geral:** indicadores reais, fontes, classificações, extrações, resumos,
  scores, eventos, falhas, candidatos e estado de autorização dos alertas.
- **Documentos:** filtros de fonte, label e score; IDs DOC-01 etc. são aliases de
  apresentação na ordem da listagem S35, nunca novas identidades de domínio.
  A descrição é um trecho limitado do resumo autorizado; não inventa título.
  Publicação original é exibida quando disponível, senão coleta explicitamente
  identificada. Datas são preservadas como recebidas, sem reinterpretar precisão.
- **Explorar:** proveniência, estado de cada etapa, método/versão, justificativas,
  menções/aliases lexicais, eventos/qualificadores, resumo e prioridade. Referências
  e hashes ficam em blocos expansíveis. Falha e etapa pulada não viram label/score 0.
- **Ver evidência:** escolhe uma evidência existente por etapa/índice. Mostra campo,
  literal, offsets, categoria/regra quando disponíveis, preparado e vínculo com a
  decisão. Quando uma sentença S33 contém o span, destaca nele o trecho. Sem esse
  contexto, apresenta apenas o literal autorizado. Não reconstrói o corpo completo.
- **Fila experimental:** ordem S34, score, motivo, referências de menções/eventos e
  botão de exploração. Não oferece aprovação, rejeição, anotação ou envio.

Offsets são pontos de código Unicode no campo preparado, intervalo [start,end).
O servidor recorta o contexto com os intervalos canônicos em Python, evitando
confundir Unicode com índices UTF-16 do navegador. Não recalcula offsets a partir
do DOM. `not_detected` continua limitado à gramática S32, sem afirmar certeza.

## HTTP somente leitura e privacidade

| Rota GET/HEAD | Consulta S35 |
| --- | --- |
| `/api/overview` | inspect + show por documento; agregados/listagem/fila |
| `/api/document?id=...` | show do documento exato |
| `/api/evidence?id=...&stage=...&index=...` | show do detalhe e da evidência |

Etapas de evidência: classification, mentions, events, summarization. IDs, índices,
nomes de parâmetros, duplicação e rotas são validados. POST/PUT/PATCH/DELETE/OPTIONS
não são implementados. Nenhuma rota admite caminho de arquivo, upload ou comando.
Somente três assets públicos fixos são servidos; não há diretório estático privado.

Host deve coincidir exatamente com `127.0.0.1:porta`; Origin, quando fornecido,
deve ser a mesma origem. Sec-Fetch-Site cross-site/same-site é recusado. Não há
CORS permissivo. Todas as respostas usam no-store, nosniff, no-referrer e CSP
restrita à própria origem, bloqueando scripts inline e incorporação em frames.
Textos externos entram no DOM via textContent/createTextNode. Links aceitam apenas
HTTP(S) absoluto, sem credenciais, caracteres de controle ou barras invertidas;
abrem somente por clique, com noopener/noreferrer. Não há carregamento externo
automático ou recurso de exportação textual.

Cada resposta com conteúdo protegido passa novamente pelo S35; a interface não
mantém cache de autorização. Erros 404 indicam seleção inexistente; 400 parâmetros
inválidos; 403 origem recusada; 409 bloqueio de validação; 503 referências/bundle
indisponíveis. O contrato S35 agrega algumas falhas de direitos, hash e software:
nesses casos a mensagem informa o bloqueio sem alegar uma causa mais específica.
Falha de carregamento limpa a visão exibida, sem números fictícios ou score zero.
Logs não incluem URLs de consulta, IDs ou conteúdo; início imprime o endereço local.

**Limite:** localhost não é autenticação nem isolamento contra todos os processos
locais. Use somente em máquina privada confiável. Conteúdo já visualizado não pode
ser recuperado de screenshots/memória do usuário após revogação. Capturas devem
permanecer privadas; a exibição interna não autoriza redistribuição. Não há TLS,
acesso multiusuário/institucional ou implantação operacional neste incremento.

## Validação e limites científicos

[Testes S36](../tests/test_demo_ui.py) usam fixtures sintéticas e socketpair local,
mantendo a proibição de conexões externas da suíte. Incluem bind/encerramento,
consultas, preservação, falhas, direitos, adulteração, Host/Origin, métodos, URLs,
assets e Unicode. O ambiente precisa permitir sockets locais. Checks adicionais:

```sh
.venv/bin/mypy src demo/s36/server.py
.venv/bin/python -m compileall -q demo/s36
node --check demo/s36/static/app.js
```

Node é ferramenta opcional de verificação de JavaScript, não dependência do servidor.
Os gates canônicos continuam em [development](development.md#ambiente-e-reprodução).
A demonstração real usou Chrome headless instalado, sem dependência adicionada ao
projeto; verificou desktop, viewport móvel e XSS sintético separado das capturas reais.

S19 UNRESOLVED; S24 PENDING/Ready for Human Annotation=NO; guia NOT FROZEN;
S28 NO_ELIGIBLE_WINNER; S29 gpt-oss-20b decidido; S30 READY_FOR_MACHINE_PASSES=NO;
A07 pendente; OQ-009 aberta; P4 parcial; P5 científico NOT STARTED. Nenhum LLM,
passe A/B, avaliação científica, anotação humana, normalização ontológica, RAG,
notificação, scheduler, GCP ou backlog S30. Score experimental não estima risco
sanitário validado; fila não autoriza alertas.
