#!/usr/bin/env bash
set -Eeuo pipefail
[[ "$(id -u)" == 0 ]] || { echo 'Run: sudo bash download_model.sh' >&2; exit 1; }
MODEL=/opt/aries/models/gpt-oss-20b-MXFP4.gguf
EXPECTED_SIZE=12109566624
EXPECTED_SHA=27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901
REV=ef9b12f2ff56c69cf32153a02784e7a3c88bf524
URL="https://huggingface.co/ggml-org/gpt-oss-20b-GGUF/resolve/$REV/gpt-oss-20b-MXFP4.gguf?download=true"
[[ -d /opt/aries/models ]] || { echo 'Install runtime first.' >&2; exit 1; }
if [[ ! -f "$MODEL" ]]; then
  # Deliberate operator-initiated download; -C - resumes an existing .part file.
  runuser -u aries -- env URL="$URL" MODEL="$MODEL" bash -c '
    set -Eeuo pipefail; umask 077
    curl --fail --location --show-error --retry 2 --connect-timeout 30 --continue-at - \
      --output "${MODEL}.part" "$URL"
  '
  [[ "$(stat -c %s "${MODEL}.part")" == "$EXPECTED_SIZE" ]] || {
    echo 'Downloaded size mismatch. Keep .part for diagnosis; do not run it.' >&2; exit 1;
  }
  echo "$EXPECTED_SHA  ${MODEL}.part" | sha256sum --check --status || {
    echo 'SHA-256 mismatch. Keep .part for diagnosis; do not run it.' >&2; exit 1;
  }
  mv --no-clobber "${MODEL}.part" "$MODEL"
fi
[[ "$(stat -c %s "$MODEL")" == "$EXPECTED_SIZE" ]] || exit 1
echo "$EXPECTED_SHA  $MODEL" | sha256sum --check
chown aries:aries "$MODEL"
chmod 0600 "$MODEL"
echo 'S29/S30 exact GGUF hash and size VERIFIED on VM. No inference performed.'
