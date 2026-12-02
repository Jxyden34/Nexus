#!/usr/bin/env bash
set -Eeuo pipefail
source "$HOME/.config/nexus/core.env"
BASE='http://127.0.0.1:8770'
echo '=== HEALTH ==='
curl --fail-with-body -sS --max-time 5 "$BASE/health"; echo
echo '=== ALLOWED TOOL ==='
curl --fail-with-body -sS --max-time 5 -H "Authorization: Bearer $NEXUS_API_KEY" -H 'Content-Type: application/json' \
  --data '{"tool":"nexus.health_summary","args":{}}' "$BASE/v1/tools/call"; echo
echo '=== BLOCKED TOOL (expected HTTP 403) ==='
code=$(curl -sS -o /dev/null --max-time 5 -w '%{http_code}' -H "Authorization: Bearer $NEXUS_API_KEY" \
  -H 'Content-Type: application/json' --data '{"tool":"system.exec","args":{"command":"whoami"}}' "$BASE/v1/tools/call")
[[ "$code" == '403' ]] || { echo "SECURITY_TEST_FAILED: unexpected HTTP $code"; exit 1; }
echo 'Blocked unknown tool: HTTP 403 (PASS)'
echo '=== NO TOKEN (expected HTTP 401) ==='
code=$(curl -sS -o /dev/null --max-time 5 -w '%{http_code}' -H 'Content-Type: application/json' \
  --data '{"tool":"nexus.ping","args":{}}' "$BASE/v1/tools/call")
[[ "$code" == '401' ]] || { echo "SECURITY_TEST_FAILED: unexpected HTTP $code"; exit 1; }
echo 'Rejected unauthenticated request: HTTP 401 (PASS)'
echo '=== LISTENER ==='
ss -lnt '( sport = :8770 )'
echo 'STAGE3_OK'
