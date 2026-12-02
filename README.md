# Nexus 🤖

<img src="assets/Nexus-Icon-108x108.png" alt="Nexus logo" width="90" />

**A self-hosted AI voice assistant for conversations, monitoring and secure background automation.**

Nexus connects an Amazon Alexa custom skill to a locally hosted AI agent, a durable job queue and a restricted tool API. It is designed for **your** servers and services, not one particular homelab or hardware setup.

**Release status:** v1.2.0 is the last verified release. Generic monitoring, Engram memory and natural-language commands are development candidates and have not been live-verified.

## What Nexus can do

- Converse through Alexa using Hermes Agent and a compatible AI model backend, including Ollama.
- Queue authenticated jobs in SQLite and retrieve their results by voice.
- Perform read-only Linux monitoring without exposing arbitrary shell commands.
- Monitor local and remote hosts over validated, key-based SSH.
- Optionally check Docker, NVIDIA GPUs, Ollama, systemd services, Kubernetes, Grafana, mounted disks, HTTP endpoints and TCP ports.
- **In development:** opt-in Engram long-term memory and natural-language commands for approved monitoring targets.
- Enforce tool, host and argument allowlists at the API and queue boundaries.

Alexa, AWS and Cloudflare are still used for voice transport even when the model runs locally. Nexus does not automatically repair servers or operate smart-home devices.

## Architecture

~~~text
Alexa Custom Skill
      |
      v
AWS Lambda ------ DynamoDB / Secrets Manager
      |
      +---- Cloudflare Access ---- Alexa Bridge ---- Hermes Agent / Local LLM
      |
      +---- Cloudflare Access ---- Nexus Edge :8772
                                      |
                                 Queue :8771 / SQLite
                                      |
                                  Worker
                                      |
                                 Core :8770
                                      |
                          Configured local / SSH probes
~~~

Core and Queue are loopback-only; Edge must remain behind dedicated authentication and appropriate network controls.

## Requirements

- Linux controller host, Python 3.11+, systemd user services and OpenSSH
- Hermes Agent and a compatible AI model backend
- Amazon Alexa developer account and compatible Alexa device
- AWS Lambda, DynamoDB, Secrets Manager, appropriate IAM role
- Cloudflare Tunnel and Access Service Auth
- SSH access for optional remote hosts

This is a **staged integration**, not a one-command installer. Follow the [full setup guide](docs/SETUP.md).

## Natural-language monitoring and memory (development branch)

Nexus can interpret everyday requests such as "How is my GPU Server doing?",
"Check Docker on my app server", "Check everything" and
"Remember that my backups happen on Sundays".

Engram retrieval and explicit saving are opt-in, restricted to authorised
Alexa users. The assistant does **not** store every conversation in Engram.
Read-only diagnostics are limited to a configured inventory: spoken commands
cannot add hosts or run arbitrary SSH commands.

See [natural-language commands](docs/NATURAL_LANGUAGE.md) and
[Engram integration](docs/ENGRAM.md). No live skill changes have been made.

## Configurable host monitoring (v1.3 development)

Monitoring targets are specified in a **local** configuration file rather than hardcoded in the application. A sample inventory:

~~~json
{
  "controller": {
    "enabled": true,
    "local": true,
    "label": "Main Server",
    "checks": ["services"],
    "services": ["hermes-gateway.service", "nexus-core.service"]
  },
  "gpu-node": {
    "enabled": true,
    "label": "GPU Server",
    "ssh_target": "monitor@gpu-node.example.internal",
    "checks": ["docker", "nvidia", "ollama"]
  },
  "storage-node": {
    "enabled": false,
    "label": "Storage Server",
    "ssh_target": "monitor@storage.example.internal",
    "checks": []
  }
}
~~~

One to eight hosts can be configured. Every reachable host gets RAM, load and root-disk metrics; additional checks are explicitly selected. Alexa only requests a **pre-approved summary**, so spoken input cannot add SSH targets or commands.

See [host configuration](docs/CONFIGURATION.md) for the schema, permissions and migration from v1.2.

## Installation and tests

On a prepared host, with the required cloud services configured, install the historical stages in order:

~~~bash
cd stages/stage3 && bash install.sh && bash test.sh
cd ../stage4 && bash install.sh && python3 test.py
cd ../stage5 && bash install.sh && python3 test.py
cd ../v1.2 && bash install.sh && python3 test.py
~~~

The v1.3 code is a **development candidate** and must be tested before upgrading a functioning installation.

Offline tests:

~~~bash
python3 scripts/validate_repo.py
python3 aws/test_lambda.py
python3 stages/v1.3/test_generic.py
~~~

These tests do not establish production readiness or verify remote hosts. Observe each host status and complete a real Alexa job test before publishing a release.

## Voice example

> **User:** Alexa, open Nexus.  
> **Nexus:** Nexus online. What can I do for you?  
> **User:** Check my homelab.  
> **Nexus:** I've started checking your configured servers. Ask for the result of my last check.  
> **User:** What is the result of my last check?  
> **Nexus:** Reports whichever configured hosts responded, were unavailable or are disabled.

## Documentation

- [Setup and prerequisites](docs/SETUP.md)
- [Generic host configuration](docs/CONFIGURATION.md)
- [Natural-language voice commands](docs/NATURAL_LANGUAGE.md)
- [Engram memory integration](docs/ENGRAM.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Alexa model](docs/ALEXA.md)
- [Operations and backups](docs/OPERATIONS.md)
- [Security policy](SECURITY.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Roadmap](docs/ROADMAP.md) and [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)

## Contributing and licence

Nexus is [MIT licensed](LICENSE). Changes should use branches and pull requests, with tests and relevant documentation updates. Third-party tools and APIs retain their own licences and terms.

The Alexa/Hermes integration was informed by [Alexa Private AI](https://github.com/nickcoury/alexa-private-ai) and works with [Hermes Agent](https://github.com/NousResearch/hermes-agent). This repository must not contain live credentials, SSH private keys or private host inventory.
