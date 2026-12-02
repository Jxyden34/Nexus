# Project roadmap

| Version | Status | Goal |
|---|---|---|
| v1.0.0 | Released | Alexa conversation foundation |
| v1.1.0 | Released | Durable background jobs and guarded tools |
| v1.2.0 | Released, tested in one deployment | Read-only host monitoring and Alexa reporting |
| v1.3.0 | In development | Generic, locally configurable host inventory and dynamic voice summaries |
| v1.4.0 | In development | Natural-language host monitoring, contextual follow-ups and optional Engram project-scoped memory |
| v1.5.0 | Planned | Monitoring thresholds, alerts, memory lifecycle UX and richer diagnostics |
| v1.6.0 | Planned | Optional smart-home adapters with explicit permissions |
| Later | Ideas | Developer CI integrations, plug-in system, multi-user controls |

The v1.3 candidate removes assumptions about host names and roles. Owners choose up to eight approved hosts and fixed probes through a local configuration file. Stable release requires on-device tests, AWS regression checks and a successful physical Alexa job.

Development process: issue → branch → tests → pull request → review → merge → deliberate deployment → version tag. CI alone cannot verify live AWS, Alexa, Cloudflare or SSH behaviour.

The v1.4 developer branch adds a bounded natural-language router and opt-in Engram search/explicit writes. It must pass offline regression tests and physical Echo, local SSH and Engram integration tests before release.
