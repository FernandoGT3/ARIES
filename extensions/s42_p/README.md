# S42-P — controle operacional experimental

Contrato, configuração privada, evidências e limites:
[gcp-operational-control-v1.md](../../docs/gcp-operational-control-v1.md).

`python -m s42_p` somente consulta identidade/estado. Nenhuma mutação está
habilitada por padrão. `run_session` é integração futura explicitamente autorizada
com S41; não é comando de demonstração. Nível C cloud e inferência não executados
neste incremento. Testes usam fixtures autorais, nunca corpus ou credenciais reais.
