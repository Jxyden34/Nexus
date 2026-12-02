#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

BASE="$HOME/nexus-v1.1"
CFG="$HOME/.config/nexus"
ROLLBACK_DIR="$HOME/.local/state/nexus/rollbacks"
POINTER="$CFG/v1.4-last-backup"
FILES=(nexus_core.py nexus_worker.py queue_common.py)

for src in nexus_core.py nexus_worker.py queue_common.py nexus_homelab.py nexus_natural.py hosts.example.json test.py; do
    [[ -f "$src" ]] || { echo "ERROR: Run install.sh inside the extracted nexus-v1.4 folder (missing $src)" >&2; exit 1; }
done
for unit in nexus-core.service nexus-queue.service nexus-worker.service nexus-edge.service hermes-alexa.service; do
    systemctl --user is-active --quiet "$unit" || { echo "ERROR: $unit must already be active" >&2; exit 1; }
done
for file in "${FILES[@]}"; do
    [[ -f "$BASE/$file" ]] || { echo "ERROR: Existing file missing: $BASE/$file" >&2; exit 1; }
done
python3 -m py_compile nexus_core.py nexus_homelab.py nexus_natural.py nexus_worker.py queue_common.py test.py

mkdir -p "$ROLLBACK_DIR" "$CFG"
backup="$ROLLBACK_DIR/v1.4-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -m 700 "$backup"
for file in "${FILES[@]}"; do
    cp -p "$BASE/$file" "$backup/$file"
done
[[ ! -f "$BASE/nexus_homelab.py" ]] || cp -p "$BASE/nexus_homelab.py" "$backup/nexus_homelab.py"
[[ ! -f "$CFG/hosts.json" ]] || cp -p "$CFG/hosts.json" "$backup/hosts.json"
[[ ! -f "$BASE/nexus_natural.py" ]] || cp -p "$BASE/nexus_natural.py" "$backup/nexus_natural.py"

# Save rollback reference for an intentional, explicit reversal.
printf '%s\n' "$backup" > "$POINTER"
chmod 600 "$POINTER"
install -m 600 nexus_homelab.py "$BASE/nexus_homelab.py"
install -m 600 nexus_natural.py "$BASE/nexus_natural.py"
install -m 600 nexus_core.py "$BASE/nexus_core.py"
install -m 600 queue_common.py "$BASE/queue_common.py"
install -m 600 nexus_worker.py "$BASE/nexus_worker.py"
if [[ ! -f "$CFG/hosts.json" ]]; then
    install -m 600 hosts.example.json "$CFG/hosts.json"
fi

# Update only internal router and queue. Do not restart Alexa, Hermes or the Edge.
systemctl --user restart nexus-core.service nexus-queue.service nexus-worker.service
for i in $(seq 1 50); do
    if curl -fsS --max-time 1 http://127.0.0.1:8770/health >/dev/null 2>&1 && \
       curl -fsS --max-time 1 http://127.0.0.1:8771/health >/dev/null 2>&1; then
        echo "INSTALL_OK: Nexus v1.4 natural-language monitoring tools ready. Backup: $backup"
        echo 'Your Alexa bridge, Hermes Gateway, Nexus Edge, Cloudflare and Lambda were not modified.'
        exit 0
    fi
    sleep 0.25
done
echo 'ERROR: Router/queue readiness check failed; use bash rollback.sh' >&2
journalctl --user -u nexus-core.service -u nexus-queue.service -u nexus-worker.service -n 30 --no-pager >&2
exit 1
