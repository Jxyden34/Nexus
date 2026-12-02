# Project roadmap

| Version | Status | Goal |
|---|---|---|
| v1.0.0 | Released | Alexa conversation foundation |
| v1.1.0 | Released | Durable background jobs and guarded tools |
| v1.2.0 | Released, tested in one deployment | Read-only host monitoring and Alexa reporting |
| v1.3.0 | In development | Configurable checks, Engram memory and natural-language dispatch |
| v1.4.0 | Planned | Monitoring thresholds, detailed diagnostics, dashboards and alerts |
| v1.5.0 | Planned | Engram voice editing/deletion, retention and advanced memory controls |
| v1.6.0 | Planned | Optional smart-home adapters with explicit permissions |
| Later | Ideas | Developer CI integrations, plug-in system, multi-user controls |

The v1.3 candidate removes assumptions about host names and roles. Owners choose up to eight approved hosts and fixed probes through a local configuration file. Stable release requires on-device tests, AWS regression checks and a successful physical Alexa job.

Development process: issue → branch → tests → pull request → review → merge → deliberate deployment → version tag. CI alone cannot verify live AWS, Alexa, Cloudflare or SSH behaviour.
