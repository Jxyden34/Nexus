# Natural language in Nexus (development candidate)

Rather than requiring fixed phrases, the Alexa ChatIntent now recognises
selected everyday English forms and dispatches **only approved jobs**.
Unrecognised requests remain ordinary Hermes conversations.

| Example | Result |
|---|---|
| "Can you check my homelab?" | All configured host checks |
| "Check everything" | All configured host checks |
| "How is my GPU Server doing?" | Check configured GPU Server |
| "Check Docker on GPU Server" | Check configured host; report Docker result |
| "How many containers are running on Blackwall?" | Return actual running container count |
| "What happened to my last check?" | Read last queued-job result |
| "Remember that my backups run on Sundays" | Save explicit Engram memory, if enabled |
| "What did I say about backups?" | AI conversation enriched by Engram recall |
| "Tell me about Docker" | Ordinary AI conversation |

A follow-up "What is the result of my last check?" returns measured values.
CPU results are one-minute system load, not CPU percentage. A host that did
not respond is reported as unavailable, not definitely offline.

## Security limits

- Alexa speech never supplies arbitrary shell commands, SSH keys or URLs.
- The host inventory and optional HTTP/TCP/service checks are configured
  locally by the operator, then validated by Queue and Core.
- The deterministic router recognises requests but does not use generated
  LLM tool calls to grant permissions.
- Read-only checks include system metrics, Docker, NVIDIA GPU, Ollama,
  Kubernetes, Grafana, HTTP endpoints, TCP ports, disk mounts and systemd.
- Unknown hosts or operations are rejected. Restarts/deployments are not
  accessible from voice. Further checks require an explicitly reviewed plugin.

## Alexa limitation

The skill still depends on Alexa's built interaction model. New ChatIntent
carrier phrases such as "can you {query}" and "how is {query}" help capture
natural requests, but Alexa can still choose FallbackIntent or strip the
carrier words before delivering the slot. The Lambda parser handles common
stripped forms but this is **not unrestricted free-form Alexa recognition**.

Back up the live English (UK) interaction model and test the new one in
the Developer Console and on an Echo before publishing.

Offline: python3 aws/test_lambda.py
On-device: python3 stages/v1.3/test.py
