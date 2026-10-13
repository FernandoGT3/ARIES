#!/usr/bin/env bash
set -Eeuo pipefail
DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ ! -f "$DIR/.env" ]]; then echo 'Missing .env: cp .env.example .env and edit it' >&2; exit 1; fi
# shellcheck disable=SC1091
source "$DIR/.env"
: "${PROJECT_ID:?}" "${REGION:?}" "${ZONE:?}" "${INSTANCE:?}" "${MACHINE_TYPE:?}" "${DISK_SIZE_GB:?}" "${VPC:?}" "${SUBNET:?}" "${TAG:?}"
[[ "$PROJECT_ID" != replace-with-your-project-id ]] || { echo 'Edit PROJECT_ID in .env' >&2; exit 1; }
GC=(--project="$PROJECT_ID")
SSH=(--project="$PROJECT_ID" --zone="$ZONE" --tunnel-through-iap)
case "${1:-help}" in
  precheck)
    gcloud auth list --filter='status:ACTIVE'
    gcloud billing projects describe "$PROJECT_ID" --format='yaml(billingEnabled,billingAccountName)'
    gcloud compute machine-types describe "$MACHINE_TYPE" --zone="$ZONE" "${GC[@]}" --format='table(name,guestCpus,memoryMb)'
    ;;
  create)
    echo 'Creates VPC, subnet, IAP SSH firewall and an on-demand VM with an EPHEMERAL PUBLIC IP for downloads.'
    echo 'No inbound public SSH and no inbound inference firewall rule are created.'
    read -r -p "Type CREATE to proceed: " ok
    [[ "$ok" == CREATE ]] || exit 1
    gcloud services enable compute.googleapis.com iap.googleapis.com --project="$PROJECT_ID"
    if ! gcloud compute networks describe "$VPC" "${GC[@]}" >/dev/null 2>&1; then
      gcloud compute networks create "$VPC" --subnet-mode=custom "${GC[@]}"
    fi
    if ! gcloud compute networks subnets describe "$SUBNET" --region="$REGION" "${GC[@]}" >/dev/null 2>&1; then
      gcloud compute networks subnets create "$SUBNET" --region="$REGION" --network="$VPC" --range=10.32.0.0/24 "${GC[@]}"
    fi
    if ! gcloud compute firewall-rules describe "${VPC}-iap-ssh" "${GC[@]}" >/dev/null 2>&1; then
      gcloud compute firewall-rules create "${VPC}-iap-ssh" --network="$VPC" \
        --direction=INGRESS --action=ALLOW --priority=1000 \
        --rules=tcp:22 --source-ranges=35.235.240.0/20 --target-tags="$TAG" "${GC[@]}"
    fi
    gcloud compute instances create "$INSTANCE" --zone="$ZONE" "${GC[@]}" \
      --machine-type="$MACHINE_TYPE" --subnet="$SUBNET" --tags="$TAG" \
      --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud \
      --boot-disk-size="${DISK_SIZE_GB}GB" --boot-disk-type=pd-balanced \
      --boot-disk-auto-delete --metadata=enable-oslogin=TRUE \
      --no-service-account --no-scopes
    echo 'Grant OS Login + IAP tunnel roles to your Google account if SSH reports access denied.'
    ;;
  upload)
    gcloud compute scp --recurse "$DIR/guest" "$INSTANCE:~/aries-guest" "${SSH[@]}"
    ;;
  install)
    gcloud compute ssh "$INSTANCE" "${SSH[@]}" --command='sudo bash ~/aries-guest/setup_vm.sh'
    ;;
  download)
    gcloud compute ssh "$INSTANCE" "${SSH[@]}" --command='sudo bash ~/aries-guest/download_model.sh'
    ;;
  enable-server)
    if ! gcloud compute firewall-rules describe "${VPC}-deny-egress" "${GC[@]}" >/dev/null 2>&1; then
      echo 'Network egress is still unlocked: run ./gcp.sh lockdown BEFORE starting inference.' >&2
      exit 1
    fi
    gcloud compute ssh "$INSTANCE" "${SSH[@]}" --command='sudo systemctl enable --now aries-llm && sudo systemctl status --no-pager aries-llm'
    ;;
  get-key)
    install -d -m 0700 "$DIR/.secrets"
    umask 077
    gcloud compute ssh "$INSTANCE" "${SSH[@]}" --command='sudo cat /etc/aries-llm/api-key' > "$DIR/.secrets/aries_api_key"
    chmod 0600 "$DIR/.secrets/aries_api_key"
    python3 - "$DIR/.secrets/aries_api_key" <<'PY'
import pathlib, re, sys
p = pathlib.Path(sys.argv[1]); key = p.read_text().strip()
if not re.fullmatch(r'[a-f0-9]{64}', key):
    p.unlink(missing_ok=True)
    raise SystemExit('Unexpected key format: file removed. Check SSH output and retry.')
print('Local API key saved privately (.secrets/aries_api_key).')
PY
    ;;
  tunnel)
    echo 'Keep this terminal open. The local endpoint is http://127.0.0.1:8080/v1'
    gcloud compute ssh "$INSTANCE" "${SSH[@]}" -- -N -L 127.0.0.1:8080:127.0.0.1:8080
    ;;
  connect)
    gcloud compute ssh "$INSTANCE" "${SSH[@]}"
    ;;
  start)
    gcloud compute instances start "$INSTANCE" --zone="$ZONE" "${GC[@]}"
    ;;
  stop)
    gcloud compute instances stop "$INSTANCE" --zone="$ZONE" "${GC[@]}"
    ;;
  status)
    gcloud compute instances describe "$INSTANCE" --zone="$ZONE" "${GC[@]}" --format='table(name,status,machineType,disks[0].source,networkInterfaces[0].accessConfigs[0].natIP)'
    ;;
  lockdown)
    echo 'After provisioning, this denies VM-initiated internet egress (including package updates/downloads).'
    echo 'IAP SSH return traffic should remain permitted by stateful firewall handling. Test access after applying.'
    if ! gcloud compute firewall-rules describe "${VPC}-deny-egress" "${GC[@]}" >/dev/null 2>&1; then
      gcloud compute firewall-rules create "${VPC}-deny-egress" --network="$VPC" \
        --direction=EGRESS --action=DENY --rules=all --destination-ranges=0.0.0.0/0 \
        --priority=900 --target-tags="$TAG" "${GC[@]}"
    fi
    ;;
  unlock-egress)
    gcloud compute firewall-rules delete "${VPC}-deny-egress" "${GC[@]}" --quiet
    ;;
  resize)
    new_type="${2:-e2-highmem-8}"
    echo "Requires stopped VM, changes machine type to $new_type, and will affect billing."
    read -r -p 'Type RESIZE to proceed: ' ok
    [[ "$ok" == RESIZE ]] || exit 1
    gcloud compute instances set-machine-type "$INSTANCE" --zone="$ZONE" --machine-type="$new_type" "${GC[@]}"
    ;;
  delete)
    echo 'CAUTION: Deletes VM and AUTO-DELETES ITS BOOT DISK including model and local inference data.'
    read -r -p "Type DELETE to proceed: " ok
    [[ "$ok" == DELETE ]] || exit 1
    gcloud compute instances delete "$INSTANCE" --zone="$ZONE" "${GC[@]}" --quiet
    ;;
  delete-network)
    echo 'Use only after deleting VM. Removes this dedicated VPC / subnet / firewall rules.'
    read -r -p "Type CLEANUP to proceed: " ok
    [[ "$ok" == CLEANUP ]] || exit 1
    for name in "${VPC}-deny-egress" "${VPC}-iap-ssh"; do
      gcloud compute firewall-rules describe "$name" "${GC[@]}" >/dev/null 2>&1 && \
        gcloud compute firewall-rules delete "$name" "${GC[@]}" --quiet || true
    done
    gcloud compute networks subnets delete "$SUBNET" --region="$REGION" "${GC[@]}" --quiet
    gcloud compute networks delete "$VPC" "${GC[@]}" --quiet
    ;;
  help|*)
    echo 'Usage: ./gcp.sh {precheck|create|upload|install|download|enable-server|get-key|tunnel|connect|start|stop|status|lockdown|unlock-egress|resize [e2-highmem-8]|delete|delete-network}'
    ;;
esac
