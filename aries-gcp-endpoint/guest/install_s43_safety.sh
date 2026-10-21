#!/usr/bin/env bash
set -Eeuo pipefail

[[ "$(id -u)" == 0 ]] || {
  echo 'Run with sudo on the authorized ARIES guest.' >&2
  exit 1
}

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_DIR="${SCRIPT_DIR}/systemd"
TIMER="aries-session-stop.timer"
SERVICE="aries-session-stop.service"

for unit in "${TIMER}" "${SERVICE}"; do
  [[ -f "${SOURCE_DIR}/${unit}" && ! -L "${SOURCE_DIR}/${unit}" ]] || {
    echo "Missing regular source unit: ${unit}" >&2
    exit 1
  }
done

install -o root -g root -m 0644 "${SOURCE_DIR}/${SERVICE}" "/etc/systemd/system/${SERVICE}"
install -o root -g root -m 0644 "${SOURCE_DIR}/${TIMER}" "/etc/systemd/system/${TIMER}"
systemctl daemon-reload
systemctl enable --now "${TIMER}"
systemctl is-enabled --quiet "${TIMER}"
systemctl is-active --quiet "${TIMER}"

echo 'S43 guest safety timer installed and active.'
sha256sum "/etc/systemd/system/${TIMER}" "/etc/systemd/system/${SERVICE}"
systemctl show "${TIMER}" --property=NextElapseUSecMonotonic --no-pager
