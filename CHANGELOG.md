# Changelog

Tagged releases follow semantic-style version numbers. The v1.0 to v1.2 entries describe verified work in the original development environment.

## Unreleased: v1.3 development

- Added locally configurable monitoring inventory with safe aliases, friendly labels and optional read-only check profiles.
- Updated Alexa summaries to report any supported inventory size instead of exactly four named machines.
- Added a new v1.3 installation stage, example configuration, offline tests and migration notes.
- Updated README and documentation for reuse on different self-hosted systems.
- Added GitHub Actions baseline CI checks and a generic encrypted backup helper.
- Added opt-in Engram context retrieval and explicit voice memory saving through project-scoped REST credentials.
- Added conservative natural-language routing and focused spoken results for approved host checks.
- Added HTTP/TCP, disk-mount and system-service read-only probes.
- Replaced unsafe legacy Lambda deployment defaults with an explicit code-only update script.
- **Not yet live-verified or tagged as a stable release.**

## v1.2.0: 2026-12-02

- Implemented read-only metrics, Docker, NVIDIA, Ollama, Kubernetes, Grafana and systemd checks for the original fixed development inventory.
- Added voice-triggered host-monitoring jobs and spoken results.
- Fixed OpenSSH under systemd by using a known per-user SSH configuration.
- Verified all four originally configured hosts through the worker and Alexa skill.

## v1.1.0: 2026-12-02

- Added authenticated Core tool router, SQLite job queue, worker and separate Edge gateway.
- Added Cloudflare Access Service Auth integration and Alexa job intents.
- Verified job persistence, tool restrictions and voice job retrieval.

## v1.0.0: 2026-12-02

- Added AWS Lambda conversational integration with Hermes Agent via Alexa and Cloudflare.
- Added Nexus persona and DynamoDB short-term conversation history.
- Verified voice conversations on a physical Echo.
