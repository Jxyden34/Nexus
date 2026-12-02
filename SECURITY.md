# Security policy

Nexus is currently designed for trusted, self-hosted deployments. Do not publish unrestricted endpoints or expose a private homelab to arbitrary Alexa users.

## Credentials

Never commit or share live environment files, AWS secrets, Cloudflare tokens, API bearer tokens, SSH private keys, host inventories with internal network information, SQLite databases or encrypted backup archives.

If a secret was ever pasted into a message, log, issue or repository, **rotate it** and update every consumer. Keep the new secret out of Git.

## Architecture controls

- Core and Queue should bind to loopback.
- Edge should require a dedicated high-entropy bearer token and be reachable only from an approved tunnel/origin path.
- Cloudflare Access should use scoped Service Auth for machine-to-machine calls.
- Voice requests must only invoke explicitly allowlisted tools; they do not supply raw SSH commands or host targets.
- Monitoring SSH uses strict host-key validation, BatchMode and no forwarding.
- Monitoring users should have minimal privileges. Docker group access can effectively grant root-level control.
- Restarts, deployments, destructive actions and arbitrary commands are not part of the current voice tool allowlist.

Public or multi-user deployments need more complete authentication, authorisation, rate limiting, separation of data, privacy review and audit trails.

## Reporting

Please report security vulnerabilities through a private GitHub security advisory. Redact confidential logs before sending them.
