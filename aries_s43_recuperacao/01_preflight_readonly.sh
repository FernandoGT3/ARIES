#!/usr/bin/env bash
# ARIES S43-P | Diagnóstico administrativo somente leitura.
# Não inicia VM, não modifica IAM/firewall/metadata e não executa inferência.
set -Eeuo pipefail
umask 077

PROJECT="${PROJECT:-aries-llm}"
ZONE="${ZONE:-us-central1-a}"
INSTANCE="${INSTANCE:-aries-llm-dev}"
EXPECTED_ID="${EXPECTED_ID:-6304499999093095626}"
RULE="${RULE:-aries-llm-vpc-iap-ssh}"
OUT="${OUT:-./aries_s43a_$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$OUT"
REPORT="$OUT/RESUMO_PARA_COMPARTILHAR.txt"
: > "$REPORT"

say() { printf '%s\n' "$*" | tee -a "$REPORT"; }
error_note() { say "  [AVISO] $1: falha ou permissão insuficiente; detalhes locais em $OUT/$2.err"; }
fetch() {
  local name="$1"; shift
  if "$@" > "$OUT/$name.json" 2> "$OUT/$name.err"; then
    say "  [OK] $name: consulta concluída (JSON local protegido; NÃO compartilhar bruto)."
    return 0
  else
    error_note "$name" "$name"
    return 1
  fi
}
json_summary() {
  local input="$1" kind="$2"
  python3 - "$input" "$kind" <<'PY' | tee -a "$REPORT"
import json,sys
with open(sys.argv[1],encoding='utf-8') as f: d=json.load(f)
kind=sys.argv[2]
md=lambda x:{i.get('key'):i.get('value') for i in x if isinstance(i,dict)}
allowed=('enable-oslogin','block-project-ssh-keys','serial-port-logging-enable','enable-guest-attributes')
if kind=='instance':
    nics=d.get('networkInterfaces',[]); nic=nics[0] if nics else {}
    mm=md(d.get('metadata',{}).get('items',[]))
    print('  ID:',d.get('id'),'estado:',d.get('status'),'tipo:',str(d.get('machineType','')).split('/')[-1])
    print('  nic0 VPC:',str(nic.get('network','')).split('/')[-1],'subnet:',str(nic.get('subnetwork','')).split('/')[-1])
    print('  IP externo presente:',bool(nic.get('accessConfigs')),'tags:',','.join(d.get('tags',{}).get('items',[])))
    print('  Conta de serviço anexada:',bool(d.get('serviceAccounts')))
    print('  Metadados da VM (apenas chaves de controle):', {k:mm.get(k,'<não definido>') for k in allowed})
elif kind=='project':
    mm=md(d.get('commonInstanceMetadata',{}).get('items',[]))
    print('  Metadados do projeto (apenas chaves de controle):',{k:mm.get(k,'<não definido>') for k in allowed})
elif kind=='firewall':
    for k in ('name','network','direction','priority','disabled','sourceRanges','targetTags','targetServiceAccounts','allowed','denied'):
        value=d.get(k, '<não definido>')
        if k=='network':value=str(value).split('/')[-1]
        print(' ',k,':',value)
elif kind=='effective':
    if isinstance(d,list): print('  Regras efetivas reportadas:',len(d)); print('  nomes:',[x.get('name','') for x in d if isinstance(x,dict)][:40])
    elif isinstance(d,dict): print('  Seções retornadas:',','.join(d.keys()),'| revisar arquivo JSON local para ordem, ação e prioridade')
    else: print('  Formato não esperado; revisar arquivo local')
elif kind=='iam':
    user=sys.argv[3] if len(sys.argv)>3 else ''
    members={user,'user:'+user}
    roles=[]
    for b in d.get('bindings',[]):
        if any(m in members for m in b.get('members',[])):
            roles.append(b.get('role','?')+(' [condição]' if b.get('condition') else ''))
    print('  Roles DIRETAS visíveis da conta ativa no projeto:',roles or '<nenhuma direta encontrada>')
    print('  Não inclui automaticamente heranças, grupos, escopos de recurso ou IAM Conditions em outros níveis.')
PY
}

command -v gcloud >/dev/null || { echo 'ERRO: gcloud não encontrado. Instale/abra o Cloud Shell e repita.' >&2; exit 2; }
command -v python3 >/dev/null || { echo 'ERRO: python3 não encontrado.' >&2; exit 2; }

say "ARIES S43-P | pré-diagnóstico sem mudanças | $(date -u +%FT%TZ)"
say "Projeto=$PROJECT VM=$INSTANCE Zona=$ZONE | arquivos locais=$OUT"
ACTIVE="$(gcloud auth list --filter='status:ACTIVE' --format='value(account)' 2> "$OUT/auth.err" | head -n 1 || true)"
if [[ -z "$ACTIVE" ]]; then say '[PARE] Nenhuma conta gcloud ativa.'; exit 3; fi
say '  [OK] Há uma conta gcloud ativa (identidade ocultada no resumo).'

say '[1/7] VM, estado e identidade:'
if ! fetch 'instance' gcloud compute instances describe "$INSTANCE" --zone="$ZONE" --project="$PROJECT" --format=json; then exit 4; fi
json_summary "$OUT/instance.json" instance
REAL_ID="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("id",""))' "$OUT/instance.json")"
if [[ "$REAL_ID" != "$EXPECTED_ID" ]]; then
  say "[PARE] ID atual ($REAL_ID) difere do ID esperado ($EXPECTED_ID). Não executar ensaio até esclarecer."
  exit 5
fi
say '  [OK] ID da instância coincide com o histórico S43-P.'

say '[2/7] Metadados herdados do projeto:'
if fetch 'project_metadata' gcloud compute project-info describe --project="$PROJECT" --format=json; then
  json_summary "$OUT/project_metadata.json" project
fi

say '[3/7] Regra VPC historicamente registrada:'
if fetch 'firewall_iap' gcloud compute firewall-rules describe "$RULE" --project="$PROJECT" --format=json; then
  json_summary "$OUT/firewall_iap.json" firewall
fi

say '[4/7] Firewalls efetivos de nic0 (inclusive políticas superiores se retornadas):'
if fetch 'firewalls_effective' gcloud compute instances network-interfaces get-effective-firewalls "$INSTANCE" --zone="$ZONE" --network-interface=nic0 --project="$PROJECT" --format=json; then
  json_summary "$OUT/firewalls_effective.json" effective
fi

say '[5/7] IAM direto do projeto: somente papéis associados à conta ativa:'
if fetch 'project_iam' gcloud projects get-iam-policy "$PROJECT" --format=json; then
  python3 - "$OUT/project_iam.json" "$ACTIVE" <<'PY' | tee -a "$REPORT"
import json,sys
j=json.load(open(sys.argv[1])); a=sys.argv[2]
for b in j.get('bindings',[]):
    if 'user:'+a in b.get('members',[]) or a in b.get('members',[]):
        print('  ',b.get('role'),('[CONDIÇÃO — examinar escopo]' if b.get('condition') else ''))
print('  [Nota] papéis via grupos/herança e policy da instância/IAP não são inferíveis desta lista.')
PY
fi

say '[6/7] IAM vinculado à instância Compute (não equivale à política IAP):'
if fetch 'instance_iam' gcloud compute instances get-iam-policy "$INSTANCE" --zone="$ZONE" --project="$PROJECT" --format=json; then
  say '  [OK] Política exportada para inspeção local (não assumir cobertura IAP).'
fi

say '[7/7] Cloud Logging: existem logs de console serial da VM?'
FILTER="resource.type=\"gce_instance\" AND logName=\"projects/$PROJECT/logs/serialconsole.googleapis.com%2Fserial_port_1_output\" AND resource.labels.instance_id=\"$EXPECTED_ID\""
if fetch 'serial_logging' gcloud logging read "$FILTER" --project="$PROJECT" --freshness=7d --limit=100 --format=json; then
  python3 - "$OUT/serial_logging.json" <<'PY' | tee -a "$REPORT"
import json,sys
x=json.load(open(sys.argv[1])); print('  Registros seriais encontrados (últimos 7 dias, até 100):',len(x))
print('  Zero registros NÃO comprova ausência de boot/sshd: logging serial pode estar desativado.')
PY
fi
say '[FIM] Nenhuma VM foi ligada, nenhuma configuração GCP foi modificada.'
say 'Compartilhe SOMENTE o arquivo RESUMO_PARA_COMPARTILHAR.txt e mensagens de erro previamente sanitizadas.'
