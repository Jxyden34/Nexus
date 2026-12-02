# Troubleshooting

| Symptom | Possible cause | Action |
|---|---|---|
| Nexus Core or Edge returns 401 | Missing/invalid bearer token | Check secret wiring without printing credentials |
| Unknown tool or host returns 403 | Tool or host is not approved | Review allowlist; do not enable arbitrary execution |
| Cloudflare returns 502 | Connector cannot reach its origin | Confirm routing, network binding and firewall |
| Authenticated request redirects to login | Interactive Cloudflare Access Allow policy | Use scoped Service Auth |
| Alexa invokes an old persona | Old Lambda version deployed | Check endpoint ARN and deploy the intended code |
| Alexa falls back after free-form input | Sample utterance did not match | Add a tested carrier phrase and rebuild the model |
| SSH works interactively but service reports unavailable | Service environment or SSH configuration differs | Test the exact probe under systemd, use a trusted per-user SSH configuration |
| OpenSSH reports bad owner/permissions on system-wide config | SSH client config is rejected under systemd context | Use explicit -F with per-user config; keep host-key verification |
| Optional app check says unavailable | Tool missing or monitoring identity lacks permissions | Check dependency and read-only access |
| v1.2 optional checks disappear after v1.3 upgrade | New profiles no longer inferred from old host names | Add explicit checks arrays to local hosts file |
| Test reports success but a host is unavailable | Tests validate schemas/jobs, not all host health | Inspect every reachability state |

Example diagnostic (replace the placeholder target):

~~~bash
systemd-run --user --pipe --wait --collect -p NoNewPrivileges=yes -p PrivateTmp=yes \
  /usr/bin/ssh -F "$HOME/.ssh/config" -T -o BatchMode=yes \
  -o StrictHostKeyChecking=yes monitor@server.example.internal hostname
~~~

The original development troubleshooting history is retained in [TEST-EVIDENCE](TEST-EVIDENCE.md). It is not a guarantee for other environments.
