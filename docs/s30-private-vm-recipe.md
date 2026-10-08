# S30 — receita parametrizável de VM privada

Esta receita não provisiona recurso, escolhe provedor ou transfere documentos.
O modelo permanece gpt-oss-20b. Origem: [S30/ADR-038](gpt-oss-local-provisioning-v1.md).

| Parâmetro a registrar em dossiê privado | Contrato prospectivo |
| --- | --- |
| Controle/acesso | Projeto responsável, referência privada da VM, conta, provider, região e autorização de uso identificados antes de dados reais |
| CPU/RAM | Linux x86_64; iniciar com ≥8 vCPU e 32 GiB físicos, sujeitos a preflight; números são proposta de provisionamento, não aprovação de capacidade |
| GPU | Opcional, desativada por padrão; backend/driver/binários/hashes e memória dedicada medidos exigem configuração/proveniência próprias; compartilhada não soma RAM |
| Sistema | Imagem/revisão/kernel/glibc registrados; Python 3.12, systemd/cgroup v2 e bubblewrap compatíveis; runtime CPU b11429 fixado |
| Disco | Volume privado cifrado; pelo menos pesos restantes + reserva e artefatos de execução; sugestão 50 GiB livres antes da aquisição |
| Pesos | Revisão/tamanho/SHA exatos S29; aquisição pública separada dos inputs, sem executar `.part` |
| Transporte | SSH/SFTP com identidade do host validada, autenticação individual e cifragem; nenhum endpoint público de inferência |
| Egress | Permitido somente durante provisionamento explícito; negado durante tokenizer/inferência; testar dentro do sandbox |
| Filesystem | UID dedicado, diretórios 0700, arquivos 0600; credenciais e respostas do outro passe não montadas |
| Retenção | Responsável, prazo, destino cifrado dos resultados/evidências e autorização de descarte definidos antes da transferência; nenhuma limpeza automática de históricos |
| Auditoria | Manifestos canônicos, hashes integrais, inventário, runtime/system libraries, limits, isolamento, contexto e software snapshots |

Procedimento ao disponibilizar a VM:

1. Inventariar host/conta/região/imagem, validar acesso do projeto, storage privado,
   transporte e ausência de exposição pública. Guardar nomes de acesso somente no dossiê.
2. Provisionar runtime fixado, Python e isolamento. Reabrir seus hashes e licenças.
   Aquisição do GGUF pode ocorrer diretamente da fonte fixa, com verificação integral.
3. Executar controles sintéticos de OOM/timeout/cancelamento e probes artificiais
   S30 sequenciais. Não copiar corpus para resolver problemas de instalação.
4. Somente após autorização da VM concreta e validação de direitos/controles,
   transferir os inputs privados autorizados por canal cifrado; conferir hashes de
   origem/destino. Nunca publicá-los no Git, bucket público, logs ou artefatos CI.
5. Reexecutar gate do tokenizer completo; validar memória e contexto separadamente.
   Congelar novo binding prospectivo com identidade da VM e software efetivo. Binding
   local de outro host não serve de autorização nem pode ser editado para representar a VM.
6. Aguardar tarefa própria para A/B. Qualquer execução futura deve preservar separação
   dos passes e não disponibilizar outputs aos revisores humanos antes do gate humano.
7. Exportar apenas artefatos autorizados por transporte cifrado; verificar recepção e
   audit trail. Descartar temporários/recursos conforme prazo autorizado, preservando
   evidências históricas. Nunca presumir aprovação institucional ou waiver.

Não há dependência de SDK/CLI de provedor nesta receita. Credenciais, endpoints,
provider/região e regras de firewall concretos serão preenchidos somente quando
existirem e forem autorizados. Essas pendências não reabrem OQ-002.
