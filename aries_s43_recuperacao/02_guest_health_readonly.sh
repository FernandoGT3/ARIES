#!/usr/bin/env bash
# ARIES S43-P | Rodar DENTRO do Ubuntu guest apenas após conexão SSH autorizada.
# Somente leitura: não inicia serviços, não carrega modelo e não envia prompts.
set -u
printf '\n=== S43-P guest read-only | %s ===\n' "$(date -u +%FT%TZ)"
echo '[1] Uptime e boot:'
uptime || true
systemd-analyze time || true
if command -v cloud-init >/dev/null 2>&1; then cloud-init status --long || true; fi

echo '[2] SSH e agentes GCP:'
for u in ssh.service sshd.service google-guest-agent.service google-oslogin-cache.service; do
  printf '  %s -> ' "$u"
  systemctl is-active "$u" 2>/dev/null || true
done
systemctl is-enabled ssh.service 2>/dev/null || true
ss -ltn '( sport = :22 )' 2>/dev/null || true

echo '[3] Falhas ssh do boot, linhas recentes (sanitizar IPs/identidades antes de compartilhar):'
journalctl -b -u ssh.service -u sshd.service --no-pager -n 35 2>/dev/null || true

echo '[4] Serviço ARIES e endpoint localhost:'
for u in aries-llm.service; do
  printf '  %s -> ' "$u"
  systemctl is-active "$u" 2>/dev/null || true
done
ss -ltn '( sport = :8080 )' 2>/dev/null || true
printf '  GET /health | HTTP '
curl --noproxy '*' -sS -o /dev/null -w '%{http_code}\n' --connect-timeout 2 --max-time 8 http://127.0.0.1:8080/health || true

echo '[FIM] Inspeção concluída, sem executar inferência.'
