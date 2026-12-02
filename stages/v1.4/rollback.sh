#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
BASE="$HOME/nexus-v1.1"
CFG="$HOME/.config/nexus"
POINTER="$CFG/v1.4-last-backup"
[[ -f "$POINTER" ]] || { echo 'ERROR: No v1.4 rollback available' >&2; exit 1; }
backup="$(cat "$POINTER")"
[[ "$backup" == "$HOME/.local/state/nexus/rollbacks/v1.4-"* ]] || { echo 'ERROR: Unsafe rollback path' >&2; exit 1; }
for file in nexus_core.py nexus_worker.py queue_common.py; do
  [[ -f "$backup/$file" ]] || { echo "ERROR: Missing rollback file: $file" >&2; exit 1; }
done
for file in nexus_core.py nexus_worker.py queue_common.py; do
  cp -p "$backup/$file" "$BASE/$file"
done
if [[ -f "$backup/nexus_homelab.py" ]]; then
  cp -p "$backup/nexus_homelab.py" "$BASE/nexus_homelab.py"
else
  rm -f "$BASE/nexus_homelab.py"
fi
if [[ -f "$backup/nexus_natural.py" ]]; then
  cp -p "$backup/nexus_natural.py" "$BASE/nexus_natural.py"
else
  rm -f "$BASE/nexus_natural.py"
fi
if [[ -f "$backup/hosts.json" ]]; then
  cp -p "$backup/hosts.json" "$CFG/hosts.json"
fi
systemctl --user restart nexus-core.service nexus-queue.service nexus-worker.service
echo 'ROLLBACK_OK: Restored the previous Nexus Core and job worker.'
