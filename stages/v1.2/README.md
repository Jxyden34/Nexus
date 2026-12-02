# Nexus v1.2: Read-only homelab monitoring

Build date: 2 December 2026. This package builds on the **working** Nexus v1.1 Stage 3 restricted router, Stage 4 SQLite queue/worker, Stage 5 Nexus Edge, and AWS Lambda/Alexa health-check intents.

## Hosts (fixed allowlist)

- **PocketOracle:** Nexus, Hermes and Alexa service status, RAM, root filesystem and load.
- **DarkMatter:** GPU readings from `nvidia-smi`, Docker containers, Ollama HTTP check, system metrics.
- **Blackwall:** Docker containers (including the running Engram/Jellyfin containers if visible), system metrics.
- **Calisto:** K3s node readiness (if `kubectl` is available to the SSH user), Grafana local health, system metrics.

**Earth, Orion and Neptune are excluded**. Nothing in this package manages or restarts machines. If SSH is unavailable it reports `unavailable` or `not_configured`, **not** that the machine is dead. Not all Docker/Grafana/Ollama/Kubernetes checks will be available in every deployment. Missing permissions will be reported rather than bypassed with `sudo`.

## Installation on PocketOracle

From a Windows terminal, copy the ZIP or TAR to `USER@POCKETORACLE_IP`; the latter can be installed as follows:

```powershell
scp "$env:USERPROFILE\Downloads\nexus-v1.2.tar.gz" USER@POCKETORACLE_IP:~/
```

```bash
cd ~
tar -xzf nexus-v1.2.tar.gz
cd nexus-v1.2
bash install.sh
python3 test.py
```

Expected: `INSTALL_OK` followed by `NEXUS_V12_OK`. The test verifies the job queue, unauthenticated/unknown tool rejection, PocketOracle probes and preservation of the v1.1 health tool. This is an **on-device** test; the packaging tests were not run on your Pi.

The installer backs up three original files to `~/.local/state/nexus/rollbacks/`, updates the code in `~/nexus-v1.1/`, creates a sample `~/.config/nexus/hosts.example.json` (only if it doesn't already exist), and restarts **only** `nexus-core`, `nexus-queue`, and `nexus-worker`. It does not modify Alexa, Cloudflare, Secrets Manager, DynamoDB or `nexus-edge`.

## Configure monitoring SSH

The sample host configuration is:

```json
{
  "pocketoracle": {"enabled": true},
  "darkmatter": {"enabled": true, "ssh_target": "monitor@darkmatter.lan.example"},
  "blackwall": {"enabled": true, "ssh_target": "monitor@blackwall.lan.example"},
  "calisto": {"enabled": true, "ssh_target": "monitor@calisto.lan.example"}
}
```

Change the `ssh_target` values in `~/.config/nexus/hosts.json` to the real reachable SSH destinations if these names don't resolve, or set `"enabled": false` for a host you haven't configured yet. **No SSH passwords or private keys should be stored in this JSON file.** Your SSH client is expected to have an existing appropriate private key (or SSH agent). No privilege escalation is used.

Verify each host key via an independent trusted source before accepting an SSH prompt. Establish access interactively once:

```bash
ssh monitor@darkmatter.lan.example hostname
ssh monitor@blackwall.lan.example hostname
ssh monitor@calisto.lan.example hostname
```

Substitute usernames/addresses as appropriate. These are **diagnostic** commands only. If they require passwords or new trust decisions, do not disable host-key checking to get the automation working. Once set up, the following should work without interactive prompts:

```bash
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes monitor@darkmatter.lan.example hostname
```

The Nexus monitoring tool itself uses `StrictHostKeyChecking=yes`, `BatchMode=yes`, no SSH agent forwarding, fixed read-only Python probes, a bounded timeout, and a static allowlist. SSH users should have no unnecessary administrative privileges. For a stronger deployment, create a dedicated read-only monitoring account on each host.

Then rerun:

```bash
cd ~/nexus-v1.2
python3 test.py
```

## Alexa addition, after local tests

The `lambda_function.py` in this package is a complete replacement **based on the previously verified Stage 5B Lambda**. It preserves the original conversations, `StartHealthJobIntent`, `CheckJobIntent`, secrets lookup and Cloudflare connection, and adds `StartHomelabJobIntent`. **Back up the currently deployed Lambda** before replacing it and deploy it only after the Pi tests pass. Existing environment variables and Secrets Manager entries should remain unchanged. No new AWS service is required.

Add this custom intent to the **English (UK)** model, with no slots:

```
StartHomelabJobIntent
```

Samples (add each separately):

```
start a homelab health check
check my homelab
check all my servers
check my server health
start a server check
run a homelab status check
check the home servers
```

Retain the existing `CheckJobIntent` for retrieving the latest result. Save and **Build Model**.

Try on your Echo:

1. **Alexa, open Nexus.**
2. **Start a homelab health check.**
3. **What is the result of my last check?**

The result is based on real SSH/API responses; unresolved access is reported as an inability to check, not an outage. Expect to see `CheckJobIntent` reply that the job is still running if you ask too quickly.

Offline Lambda validation:

```bash
python3 test_lambda.py
```

Expected `LAMBDA_V12_OK`. This uses mocks and doesn't contact AWS, Cloudflare or any real machines. The included test-event JSON files can also be used in the AWS Lambda console.

## Security and limitations

- The new tools are **read-only**; arbitrary commands, new hosts and restarts remain denied by the router and queue.
- SSH host targets can be edited only in a local file; no utterance can supply a hostname, URL, shell command or script.
- The existing Stage 5 Edge/Cloudflare Access tokens and service permissions remain as configured. Direct access on the LAN still requires its separate token, but the LAN itself is not allowlisted.
- The script probes **root filesystem** usage rather than every mount. A check reporting OK doesn't establish that all backups, RAID arrays or VMs are healthy.
- For Calisto, Kubernetes checks may report `unavailable` if the SSH user cannot read kubeconfig. Do not grant root or broad cluster permissions merely to make the check green.
- A server may respond while an application is unhealthy. Reported monitoring scope is intentionally limited.
- Adding the new Lambda does **not** create a general-purpose SSH agent. Voice dispatches only `homelab.summary` with empty arguments.

## Rollback

```bash
cd ~/nexus-v1.2
bash rollback.sh
```

The backup folder is preserved and contains the original Stage 3/4 files. This restores those files, then restarts Core, Queue and Worker. The Alexa, Hermes and Edge processes are left unchanged. If you already deployed the new Lambda and need to undo that, restore the original Lambda source separately using the AWS console.

## 2 December 2026: Verified SSH hotfix

The monitoring source now launches SSH using `ssh -F ~/.ssh/config` (resolved from the service user's home). This bypasses a malformed or insufficiently protected system-wide SSH config that caused `Bad owner or permissions on /etc/ssh/ssh_config.d/20-systemd-ssh-proxy.conf` when the service launched SSH, while preserving the user's explicit known-host checks and batch-mode behaviour. The fix is confirmed working on PocketOracle. **If already installed and tested successfully, do not rerun `install.sh`; deploy only the new Lambda file for the Alexa feature.**
