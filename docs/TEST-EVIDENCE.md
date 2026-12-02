# Confirmed testing evidence (2 December 2026)

- **Stage 3:** health OK, allowed service tool OK, unknown tool returned 403, absent token returned 401, listener `127.0.0.1:8770`, `STAGE3_OK`.
- **Stage 4:** queue auth, read-only restrictions, persisted SQLite jobs, worker completion, `STAGE4_OK`; immediate post-restart request briefly refused before service readiness, then passed after recovery.
- **Stage 5A:** edge health, auth, queue through edge, original bridge health, loopback listener and six running services passed, `STAGE5_LOCAL_OK`.
- **Stage 5B:** authenticated Cloudflare request returned 200 after changing `Allow` policy to `Service Auth`; Echo health job submitted and result retrieved successfully.
- **v1.2:** manual SSH worked for three remote machines. Under systemd it failed with `Bad owner or permissions on /etc/ssh/ssh_config.d/20-systemd-ssh-proxy.conf`; `ssh -F ~/.ssh/config` resolved this. After patch, all four hosts returned `online` in the queued local monitor. `NEXUS_V12_OK`.
- **v1.2 Alexa:** Echo accepted `Check my homelab` and responded: `Checked four servers. PocketOracle, DarkMatter, Blackwall, Calisto responded. No explicit warning states were reported.`

These are historical results supplied in the development conversation, **not a fresh CI execution on production**. If monitoring reports that a host responded, that does not guarantee Docker/K3s/Jellyfin/Engram and every system service is healthy.
