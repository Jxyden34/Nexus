#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
BASE="$HOME/nexus-v1.1"
CONF="$HOME/.config/nexus"
UNIT_DIR="$HOME/.config/systemd/user"

[[ -f "$CONF/core.env" ]] || { echo 'ERROR: Stage 3 core.env missing' >&2; exit 1; }
[[ -f nexus_edge.py ]] || { echo 'ERROR: run from nexus-stage5 folder' >&2; exit 1; }
for unit in hermes-alexa.service nexus-core.service nexus-queue.service nexus-worker.service; do
  systemctl --user is-active --quiet "$unit" || { echo "ERROR: $unit not active" >&2; exit 1; }
done
for port in 8765 8770 8771; do
  curl -fsS --max-time 3 "http://127.0.0.1:$port/health" >/dev/null || {
    echo "ERROR: local upstream $port not healthy" >&2; exit 1;
  }
done
if ss -lnt '( sport = :8772 )' | grep -q ':8772' && ! systemctl --user is-active --quiet nexus-edge.service; then
  echo 'ERROR: port 8772 occupied by another process' >&2; exit 1
fi
python3 -m py_compile nexus_edge.py test.py
mkdir -p "$BASE" "$CONF" "$UNIT_DIR"
chmod 700 "$BASE" "$CONF"
install -m 700 nexus_edge.py "$BASE/nexus_edge.py"
if [[ ! -f "$CONF/edge.env" ]]; then
  python3 - <<'PY'
import secrets
from pathlib import Path
p=Path.home()/'.config/nexus/edge.env'
p.write_text('NEXUS_EDGE_TOKEN='+secrets.token_urlsafe(48)+'\nNEXUS_EDGE_HOST=127.0.0.1\nNEXUS_EDGE_PORT=8772\n')
p.chmod(0o600)
PY
fi
chmod 600 "$CONF/edge.env"
cat > "$UNIT_DIR/nexus-edge.service" <<'UNIT'
[Unit]
Description=Nexus Stage 5 authenticated Alexa/job edge gateway
After=nexus-queue.service hermes-alexa.service
Wants=nexus-queue.service

[Service]
Type=simple
ExecStart=/usr/bin/python3 %h/nexus-v1.1/nexus_edge.py
WorkingDirectory=%h/nexus-v1.1
EnvironmentFile=%h/.config/nexus/core.env
EnvironmentFile=%h/.config/nexus/edge.env
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=default.target
UNIT
chmod 600 "$UNIT_DIR/nexus-edge.service"
systemctl --user daemon-reload
systemctl --user enable --now nexus-edge.service
# Wait for socket readiness, not merely systemd active state.
for i in $(seq 1 40); do
  if curl -fsS --max-time 1 http://127.0.0.1:8772/health >/dev/null 2>&1; then
    echo 'STAGE5_EDGE_READY: localhost gateway installed. No Cloudflare or AWS changes made.'
    exit 0
  fi
  sleep 0.25
done
journalctl --user -u nexus-edge.service -n 25 --no-pager
exit 1
