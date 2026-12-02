#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

BASE="$HOME/nexus-v1.1"
CONFIG="$HOME/.config/nexus"
UNIT="$HOME/.config/systemd/user/nexus-core.service"

if [[ ! -f ./nexus_core.py ]]; then
  echo 'Run install.sh from the extracted nexus-stage3 directory' >&2
  exit 1
fi
if command -v ss >/dev/null 2>&1 && ss -lnt '( sport = :8770 )' | grep -q ':8770'; then
  echo 'Port 8770 is already in use. No changes made.' >&2
  exit 1
fi
mkdir -p "$BASE" "$CONFIG" "$(dirname "$UNIT")"
install -m 700 ./nexus_core.py "$BASE/nexus_core.py"
if [[ ! -f "$CONFIG/core.env" ]]; then
  API_KEY="$(python3 -c 'import secrets;print(secrets.token_urlsafe(48))')"
  printf 'NEXUS_API_KEY=%s\nNEXUS_PORT=8770\n' "$API_KEY" > "$CONFIG/core.env"
  unset API_KEY
fi
chmod 700 "$CONFIG" "$BASE"
chmod 600 "$CONFIG/core.env"

cat > "$UNIT" <<'UNIT'
[Unit]
Description=Nexus Core restricted localhost tool router
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 %h/nexus-v1.1/nexus_core.py
EnvironmentFile=%h/.config/nexus/core.env
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=default.target
UNIT
chmod 600 "$UNIT"
/usr/bin/python3 -m py_compile "$BASE/nexus_core.py"
systemctl --user daemon-reload
systemctl --user enable --now nexus-core.service
sleep 1
systemctl --user is-active --quiet nexus-core.service || {
  journalctl --user -u nexus-core.service -n 25 --no-pager
  exit 1
}
echo 'INSTALL_OK: nexus-core.service is active'
echo 'The existing Hermes and Alexa services were not modified.'
