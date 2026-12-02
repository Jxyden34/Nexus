#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

BASE="$HOME/nexus-v1.1"
ENV="$HOME/.config/nexus/core.env"
SERVICE_DIR="$HOME/.config/systemd/user"

if [[ ! -f "$ENV" || ! -f "$BASE/nexus_core.py" ]]; then
  echo 'ERROR: Stage 3 Nexus Core is not installed. No changes made.' >&2
  exit 1
fi
if ! systemctl --user is-active --quiet nexus-core.service; then
  echo 'ERROR: nexus-core.service is not active. No changes made.' >&2
  exit 1
fi
if [[ ! -f queue_common.py || ! -f nexus_queue.py || ! -f nexus_worker.py ]]; then
  echo 'ERROR: Run this script from the extracted nexus-stage4 directory.' >&2
  exit 1
fi
if ss -lnt '( sport = :8771 )' | grep -q ':8771'; then
  if ! systemctl --user is-active --quiet nexus-queue.service; then
    echo 'ERROR: port 8771 is occupied by another process. No changes made.' >&2
    exit 1
  fi
fi
python3 -m py_compile queue_common.py nexus_queue.py nexus_worker.py test.py
mkdir -p "$BASE" "$SERVICE_DIR" "$HOME/.local/state/nexus"
chmod 700 "$BASE" "$HOME/.local/state/nexus"

# Never overwrite the existing Stage 3 core or its API key.
install -m 600 queue_common.py "$BASE/queue_common.py"
install -m 700 nexus_queue.py "$BASE/nexus_queue.py"
install -m 700 nexus_worker.py "$BASE/nexus_worker.py"

cat > "$SERVICE_DIR/nexus-queue.service" <<'UNIT'
[Unit]
Description=Nexus v1.1 persistent job submission API
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 %h/nexus-v1.1/nexus_queue.py
WorkingDirectory=%h/nexus-v1.1
EnvironmentFile=%h/.config/nexus/core.env
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=default.target
UNIT
cat > "$SERVICE_DIR/nexus-worker.service" <<'UNIT'
[Unit]
Description=Nexus v1.1 read-only job worker
After=nexus-core.service nexus-queue.service
Wants=nexus-core.service

[Service]
Type=simple
ExecStart=/usr/bin/python3 %h/nexus-v1.1/nexus_worker.py
WorkingDirectory=%h/nexus-v1.1
EnvironmentFile=%h/.config/nexus/core.env
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=default.target
UNIT
chmod 600 "$SERVICE_DIR/nexus-queue.service" "$SERVICE_DIR/nexus-worker.service"
systemctl --user daemon-reload
systemctl --user enable --now nexus-queue.service nexus-worker.service
systemctl --user restart nexus-queue.service nexus-worker.service
sleep 2
for SERVICE in nexus-core.service nexus-queue.service nexus-worker.service; do
  if ! systemctl --user is-active --quiet "$SERVICE"; then
    echo "ERROR: $SERVICE is not active" >&2
    journalctl --user -u "$SERVICE" -n 25 --no-pager
    exit 1
  fi
done
echo 'STAGE4_INSTALLED: queue and worker active. Alexa and Hermes unchanged.'
