#!/usr/bin/env bash
set -Eeuo pipefail
[[ "$(id -u)" == 0 ]] || { echo 'Run: sudo bash setup_vm.sh' >&2; exit 1; }
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl git cmake build-essential python3 openssl
id aries >/dev/null 2>&1 || useradd --system --home-dir /opt/aries --shell /usr/sbin/nologin aries
install -d -m 0750 -o aries -g aries /opt/aries /opt/aries/models
install -d -m 0750 -o root -g aries /etc/aries-llm
if [[ ! -d /opt/aries/llama.cpp/.git ]]; then
  git clone https://github.com/ggml-org/llama.cpp.git /opt/aries/llama.cpp
fi
cd /opt/aries/llama.cpp
# This is the historical S29/S30 source commit; a fresh build is NOT byte-identical
# to the prior binaries. Treat it as new software and revalidate before real inputs.
git checkout --detach d81235049384534c167caea52b85a694f6103d14
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=OFF -DLLAMA_CURL=OFF
cmake --build build --target llama-server -j 4
BIN=/opt/aries/llama.cpp/build/bin/llama-server
[[ -x "$BIN" ]] || { echo 'llama-server binary missing' >&2; exit 1; }
"$BIN" --help 2>&1 | grep -q -- '--api-key-file' || {
  echo 'Pinned runtime does not expose --api-key-file: stop and inspect compatible auth flags; no server configured.' >&2; exit 1;
}
echo "Built commit $(git rev-parse HEAD)"
sha256sum "$BIN"
if [[ ! -s /etc/aries-llm/api-key ]]; then
  openssl rand -hex 32 > /etc/aries-llm/api-key
fi
chown root:aries /etc/aries-llm/api-key
chmod 0640 /etc/aries-llm/api-key
cat > /etc/systemd/system/aries-llm.service <<'UNIT'
[Unit]
Description=ARIES gpt-oss-20b private inference (CPU llama.cpp)
After=network-online.target
Wants=network-online.target
ConditionPathExists=/opt/aries/models/gpt-oss-20b-MXFP4.gguf

[Service]
Type=simple
User=aries
Group=aries
WorkingDirectory=/opt/aries
UMask=0077
ExecStart=/opt/aries/llama.cpp/build/bin/llama-server --model /opt/aries/models/gpt-oss-20b-MXFP4.gguf --host 127.0.0.1 --port 8080 --ctx-size 32768 --threads 8 --threads-batch 8 --n-gpu-layers 0 --parallel 1 --alias gpt-oss-20b --jinja --api-key-file /etc/aries-llm/api-key
Restart=no
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
LimitCORE=0
StandardOutput=null
StandardError=null

[Install]
WantedBy=multi-user.target
UNIT
cat > /etc/systemd/system/aries-auto-stop.service <<'UNIT'
[Unit]
Description=Automatically power off ARIES development VM after 4 hours
[Service]
Type=oneshot
ExecStart=/usr/bin/systemctl poweroff
UNIT
cat > /etc/systemd/system/aries-auto-stop.timer <<'UNIT'
[Unit]
Description=Safety timer: auto poweroff 4 hours after VM boot
[Timer]
OnBootSec=4h
Persistent=false
Unit=aries-auto-stop.service
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now aries-auto-stop.timer
chown -R root:root /opt/aries/llama.cpp
## The aries service must be able to load shared .so libraries under build/bin.
# The repository contains no secrets; use standard read/execute permissions.
chmod 0755 /opt/aries/llama.cpp /opt/aries/llama.cpp/build /opt/aries/llama.cpp/build/bin
chmod 0755 "$BIN"
echo 'Runtime installed. Next: ./gcp.sh download, then ./gcp.sh enable-server.'
echo 'Auto-stop timer enabled; inspect with systemctl list-timers aries-auto-stop.timer.'
