#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

if ! command -v gpg >/dev/null 2>&1; then
  echo 'GnuPG is required. Install it with: sudo apt-get update && sudo apt-get install -y gnupg'
  exit 1
fi

BACKUP_DIR="$HOME/nexus-backups"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ARCHIVE="$BACKUP_DIR/nexus-pocketoracle-$STAMP.tar.gz.gpg"
WORK="$(mktemp -d)"
SUCCESS=0
cleanup() {
  rm -rf -- "$WORK"
  if [[ "$SUCCESS" != "1" ]]; then
    rm -f -- "$ARCHIVE"
  fi
}
trap cleanup EXIT

install -d -m 700 "$BACKUP_DIR" "$WORK/home" "$WORK/metadata"

# Hermes top-level configuration, including .env; encrypted in the final archive.
if [[ -d "$HOME/.hermes" ]]; then
  install -d -m 700 "$WORK/home/.hermes"
  while IFS= read -r -d '' file; do
    cp -a -- "$file" "$WORK/home/.hermes/"
  done < <(find "$HOME/.hermes" -maxdepth 1 -type f -print0)
fi

# Alexa-to-Hermes HTTP bridge source.
if [[ -d "$HOME/projects/alexa-private-ai/bridge" ]]; then
  install -d -m 700 "$WORK/home/projects/alexa-private-ai"
  cp -a -- "$HOME/projects/alexa-private-ai/bridge" "$WORK/home/projects/alexa-private-ai/"
fi

# Nexus local configuration and deployed source (encrypted in the backup).
if [[ -d "$HOME/.config/nexus" ]]; then
  install -d -m 700 "$WORK/home/.config"
  cp -a -- "$HOME/.config/nexus" "$WORK/home/.config/"
fi
if [[ -d "$HOME/nexus-v1.1" ]]; then
  cp -a -- "$HOME/nexus-v1.1" "$WORK/home/"
fi
# Make a consistent SQLite snapshot without copying a live WAL database.
if [[ -f "$HOME/.local/state/nexus/jobs.sqlite3" ]]; then
  install -d -m 700 "$WORK/home/.local/state/nexus"
  python3 - "$HOME/.local/state/nexus/jobs.sqlite3" "$WORK/home/.local/state/nexus/jobs.sqlite3" <<'SQLITEBACKUP'
import sqlite3, sys
source = sqlite3.connect(f'file:{sys.argv[1]}?mode=ro', uri=True)
target = sqlite3.connect(sys.argv[2])
try:
    source.backup(target)
finally:
    target.close()
    source.close()
SQLITEBACKUP
fi

# User-level systemd service files, when present.
for svc in hermes-alexa.service hermes-gateway.service; do
  source="$HOME/.config/systemd/user/$svc"
  if [[ -e "$source" || -L "$source" ]]; then
    install -d -m 700 "$WORK/home/.config/systemd/user"
    cp -a -- "$source" "$WORK/home/.config/systemd/user/"
  fi
  systemctl --user cat "$svc" > "$WORK/metadata/user-$svc.txt" 2>&1 || true
  systemctl cat "$svc" > "$WORK/metadata/system-$svc.txt" 2>&1 || true
  systemctl --user is-active "$svc" > "$WORK/metadata/user-$svc.state" 2>&1 || true
done

# Code revisions and non-secret service health snapshots.
git -C "$HOME/.hermes/hermes-agent" rev-parse HEAD > "$WORK/metadata/hermes-git-sha.txt" 2>/dev/null || true
git -C "$HOME/projects/alexa-private-ai" rev-parse HEAD > "$WORK/metadata/alexa-private-ai-git-sha.txt" 2>/dev/null || true
hostnamectl > "$WORK/metadata/hostnamectl.txt" 2>&1 || true

if ! find "$WORK/home" -type f -print -quit | grep -q .; then
  echo 'ERROR: No local Nexus/Hermes files were found. Check the home directory and paths.'
  exit 1
fi

# Prompt on the real terminal rather than through the tar pipeline.
# --pinentry-mode loopback avoids gpg-agent/pinentry TTY errors on SSH sessions.
if [[ ! -r /dev/tty ]]; then
  echo 'ERROR: No interactive terminal. Connect using ssh -t USER@POCKETORACLE_IP' >&2
  exit 1
fi
printf '\nEncrypting backup (choose a strong passphrase and keep it safe)...\n'
IFS= read -r -s -p 'Enter backup passphrase: ' PASSPHRASE </dev/tty
printf '\n' > /dev/tty
IFS= read -r -s -p 'Confirm backup passphrase: ' CONFIRM </dev/tty
printf '\n' > /dev/tty
if [[ -z "$PASSPHRASE" || "$PASSPHRASE" != "$CONFIRM" ]]; then
  echo 'ERROR: Passphrases were empty or did not match.' >&2
  exit 1
fi
unset CONFIRM

# The passphrase goes through a private file descriptor, not command arguments,
# environment variables, disk files, or stdout.
tar -C "$WORK" -czf - . | \
  gpg --batch --yes --pinentry-mode loopback --passphrase-fd 3 \
    --symmetric --cipher-algo AES256 --output "$ARCHIVE" \
    3< <(printf '%s\n' "$PASSPHRASE")

printf '\nVerifying archive decrypts and lists correctly...\n'
gpg --batch --pinentry-mode loopback --passphrase-fd 3 \
  --quiet --decrypt "$ARCHIVE" 3< <(printf '%s\n' "$PASSPHRASE") | \
  tar -tzf - > /dev/null
unset PASSPHRASE
chmod 600 "$ARCHIVE"
SUCCESS=1
echo "BACKUP_OK: $ARCHIVE"
ls -lh -- "$ARCHIVE"
echo 'Do not share the archive or its passphrase: it includes API credentials.'
