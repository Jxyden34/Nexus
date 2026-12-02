# Host configuration

The generic v1.3 monitoring implementation accepts a **locally owned, validated allowlist** at:

~~~text
~/.config/nexus/hosts.json
~~~

Copy the example file from the repository to the Nexus service account and set permissions:

~~~bash
install -d -m 700 "$HOME/.config/nexus"
install -m 600 stages/v1.3/hosts.example.json "$HOME/.config/nexus/hosts.json"
~~~

Do not commit the resulting local file. Modify it to match your own machines.

## Inventory schema

| Field | Allowed value | Description |
|---|---|---|
| Host object key | Lowercase slug, max 32 characters | Unique alias used by the tool allowlist |
| enabled | Boolean (required) | Whether to run the probe |
| local | Boolean | Set true for the Nexus machine; only one local host is supported |
| ssh_target | SSH destination string | Required for remote hosts, not permitted on local hosts |
| label | Safe display name, max 40 characters | Spoken by Alexa |
| checks | Array of known plugin IDs | Optional additional probes |
| services | Array of specific systemd service names, max 8 | Used only with the services plugin |

Between one and eight host entries are accepted. All enabled hosts report basic RAM usage, one-minute load and root filesystem usage. Disabled hosts appear as **not configured**.

## Available checks

| Plugin | What it checks | Required permission or tool |
|---|---|---|
| services | Explicit user-systemd services | systemctl --user |
| docker | Running containers and status | Docker CLI + read permission |
| nvidia | GPU names, VRAM and utilisation | nvidia-smi |
| ollama | Local HTTP API health | Loopback port 11434 |
| kubernetes | Kubernetes node readiness | kubectl and kubeconfig |
| grafana | Local HTTP health | Loopback port 3000 |

The probe commands and loopback HTTP endpoints are fixed in code. Unknown checks and unsupported fields are rejected. No voice input becomes a remote shell command.

## SSH

Use dedicated, least-privileged monitoring accounts and verified SSH host keys. Add the appropriate key for the *Nexus service account* to its SSH configuration:

~~~sshconfig
Host app.example.internal
    User monitor
    IdentityFile ~/.ssh/nexus_monitor_ed25519
    IdentitiesOnly yes
    BatchMode yes
    StrictHostKeyChecking yes
~~~

The monitoring client enforces BatchMode, StrictHostKeyChecking, no forwarding and a bounded timeout. It explicitly uses the account's SSH configuration to avoid a previously observed system-wide systemd SSH configuration error.

Avoid adding a monitoring identity to the Docker group or allowing unrestricted sudo merely to make optional checks pass.

## Migrating from v1.2

The tagged v1.2 source retains the original fixed inventory. The v1.3 installer will **preserve an existing** local hosts file.

Older entries without checks remain valid but only receive **basic metrics** in v1.3 until you explicitly set check profiles. Before upgrading, back up your configuration and add the appropriate checks and labels for your own hosts:

~~~bash
cp -p ~/.config/nexus/hosts.json ~/.config/nexus/hosts.json.pre-v1.3
python3 -m json.tool ~/.config/nexus/hosts.json >/dev/null
~~~

Do not assume the old fixed-role checks are automatically migrated. Read [v1.3 stage instructions](../stages/v1.3/README.md) and validate on a non-production environment before deploying.

## Security model

The host file is the allowlist, not a route for Alexa to request arbitrary endpoints. The queue and Core both reject unknown tool names and unknown host aliases. Disabled hosts are not contacted. Cloudflare, AWS and Lambda should not receive SSH identities, host target lists, arbitrary commands or local secret files.


## Extended read-only diagnostics (development candidate)

The operator can also configure HTTP/TCP probes, mounted filesystems and
system-level systemd units. These run on the monitored machine, not in Lambda.

Example entries inside a host profile:

~~~json
{
  "checks": ["http", "tcp", "mounts", "system_services"],
  "http_checks": [
    {"name": "app-health", "url": "https://app.example.com/health"}
  ],
  "tcp_checks": [
    {"name": "ssh", "host": "127.0.0.1", "port": 22}
  ],
  "mounts": ["/", "/srv/data"],
  "system_services": ["ssh.service"]
}
~~~

Use these fields alongside the required enabled/local/ssh_target/label fields
in the actual hosts.json file. This example is a **fragment**, not an entire
inventory.

- HTTP requests do not follow redirects. Plain HTTP is limited to localhost
  targets; public/nonlocal requests must use HTTPS.
- TCP performs a short connection test to explicitly configured host/port
  pairs.
- Mounts report disk usage and do not write or repair filesystems.
- system_services checks explicitly listed system units using systemctl
  is-active, with no service restarts.
- Invalid or undeclared profiles, paths and destinations are rejected by
  configuration validation.

Never let Alexa transcription or an AI model fill these endpoints dynamically.
Avoid probing systems or ports you do not own or administer. See
[Natural-language commands](NATURAL_LANGUAGE.md) for how speech maps to these
pre-approved checks.
