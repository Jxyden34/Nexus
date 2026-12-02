# Nexus v1.1: authenticated job queue

v1.1 adds three staged installations, preserved here as independently runnable packages:

- `stages/stage3`: authenticated, allowlisted tool router on `127.0.0.1:8770`. Test: `bash test.sh` (ends in `STAGE3_OK`).
- `stages/stage4`: SQLite queue and separate worker on `127.0.0.1:8771`. Test: `python3 test.py` (ends in `STAGE4_OK`).
- `stages/stage5`: Nexus Edge gateway on `127.0.0.1:8772` by default. Test: `python3 test.py` (ends in `STAGE5_LOCAL_OK`).

Install **in order**, from each stage directory, after backing up the existing configuration and checking the previous services are active. The Stage 5 gateway must remain private or behind network controls. Do not deploy it directly on an Internet-facing port.

For AWS job support, add `NEXUS_EDGE_TOKEN`, `NEXUS_CF_ACCESS_CLIENT_ID`, `NEXUS_CF_ACCESS_CLIENT_SECRET` fields to the existing Secrets Manager JSON secret, and set `NEXUS_JOBS_URL` to the separate, Cloudflare Access-protected jobs hostname. Service Auth is required: an Access **Allow** policy may redirect a valid service-token caller to interactive login (`302`).

Alexa custom intents with no slots: `StartHealthJobIntent`, `CheckJobIntent`. Keep ordinary `ChatIntent`. In development, saying `Start a Nexus health check` creates a job and asking `What is the result of my last check` retrieves it. When complete, the initial checker reports two services: Hermes gateway and Alexa bridge.

**Queue persistence:** SQLite lives under `~/.local/state/nexus/jobs.sqlite3` (not in Git). Conversation history remains in DynamoDB. The queue's tool allowlist rejects arbitrary code, remote commands and unknown service names.

**Rollbacks:** The Stage 4 and Stage 5 folders include rollback scripts; restoring Lambda is a separate AWS action. Do not apply the Stage 5 localhost listener tests unchanged after deliberately binding Edge to a LAN IP.
