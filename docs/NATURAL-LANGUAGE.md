# Natural-language monitoring and Engram

Nexus v1.4 introduces two optional features that are separate by design:

1. **Live monitoring:** natural-language questions select a host from a locally controlled allowlist. Nexus runs a fresh fixed read-only probe and produces a grounded summary.
2. **Engram context:** relevant project-scoped memories are retrieved for normal conversational questions. Nothing is saved automatically.

This version is a **development candidate**; tests against real AWS, Echo, SSH and Engram instances are still required.

## Example conversation

> Alexa, open Nexus Assistant.  
> How's DarkMatter doing?  
> "I'll check that now. Ask for the result of my last check."  
> What's the result of my last check?  
> "DarkMatter is online. Memory use is [actual reading]..."  
> What about its GPUs?  
> "I'll check that now. Ask for the result of my last check."  
> What's the result of my last check?  
> "DarkMatter is responding. GPU data: [actual query output]..."

The bracketed readings are placeholders, **not a claim of current status**.

The monitoring subsystem is intentionally async, because SSH often exceeds Alexa's short voice-response window. It can report only data from approved checks: basic OS metrics and configured NVIDIA, Docker, Ollama, Kubernetes, Grafana or systemd probes. It cannot run arbitrary commands, access unconfigured machines or check literally every possible service without a defined check.

## How it routes

The Alexa ChatIntent captures a question. A narrow heuristic chooses monitored-host questions and submits \`homelab.query\` to the already protected Nexus Edge and Queue. The local Core reads hosts.json and matches server IDs and labels with word boundaries, rejecting unknown or ambiguous names. It does not pass the utterance to a shell.

For reliably recognising phrases such as "How's DarkMatter?" or "Tell me about the GPU server", configure \`NEXUS_HOST_ALIASES\` in Lambda from the inventory's public-facing host IDs and labels. The Core, not Lambda, remains the authoritative allowlist. Generic AI questions still reach Hermes unchanged.

Follow-ups retain only the previous short server question in DynamoDB for the session lifetime, not the SSH destination or key.

## Engram

On ordinary conversational requests, Lambda can query Engram's \`/api/v1/search\` for the same project as an authenticated, read-scoped token. Up to three brief memory snippets are provided to Hermes as untrusted context. Memory search is best effort and does not block normal chat when Engram is unavailable.

**Explicit save:** "Remember that I prefer local models" calls Engram's \`/api/v1/memories\` using an optional separate write-scoped key.

**Deletion and privacy:** voice-based deletion is not included; manage and delete data in Engram. Voice sessions in DynamoDB and memories in Engram are distinct stores. An operator enabling recall must accept that recalled content travels through the configured cloud Lambda and voice transport.

See [v1.4 setup](../stages/v1.4/README.md) and [security guidance](../SECURITY.md).
