#!/usr/bin/env bash
set -Eeuo pipefail
systemctl --user disable --now nexus-queue.service nexus-worker.service
printf 'STAGE4_ROLLED_BACK: Stage 3 and Alexa services were not modified.\n'
printf 'Database retained at %s\n' "$HOME/.local/state/nexus/jobs.sqlite3"
