# Nexus architecture

Nexus has two paths: conversational AI requests and authenticated background jobs.

| Component | Location | Role |
|---|---|---|
| Alexa custom skill | Amazon | Voice interface and fixed intents |
| AWS Lambda | AWS | Conversation relay and background-job dispatch |
| AWS Secrets Manager | AWS | Service credentials |
| DynamoDB | AWS | Recent conversation state and latest job reference |
| Cloudflare Tunnel and Access | Cloud / Linux connector | Authenticated HTTPS ingress |
| Alexa bridge | Linux controller | Authenticated relay to Hermes |
| Hermes Agent | Linux controller | AI orchestration and model backend |
| Nexus Edge :8772 | Linux controller | Authenticated job ingress |
| Nexus Queue :8771 | Loopback | Durable SQLite queue and status |
| Nexus Worker | Linux controller | Execute only approved tools |
| Nexus Core :8770 | Loopback | Enforce tool and argument permissions |
| Monitoring targets | Local / SSH | Fixed, read-only OS and app probes |

The v1.2 historical implementation monitored a fixed development inventory. The v1.3 development implementation instead reads a host allowlist from the Linux operator's local config file.

## Trust boundaries

1. Alexa requests only fixed tool names, never arbitrary shell commands, URLs or hosts.
2. Lambda authenticates to Cloudflare Service Auth and Nexus Edge with separate credentials.
3. Edge forwards to the local queue. The queue and Core independently validate tool parameters.
4. Remote probes use locally approved SSH endpoints, non-interactive SSH, strict host-key validation and bounded timeouts.
5. Read-only checks do not restart services or modify the hosts. Optional application metrics depend on the permissions of the monitoring identity.

The controller and model backend do not have to be on the same host. Any LAN-bound Edge port must be firewall-restricted in addition to its bearer token. Do not expose Core or Queue directly to the Internet.

A responsive server or HTTP endpoint does **not** prove that all applications, disks or backups are healthy. See the [configuration guide](CONFIGURATION.md) and [security policy](../SECURITY.md).
