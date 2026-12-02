# Installation and deployment guide

Nexus is a staged integration of Alexa, AWS Lambda, Cloudflare Access, Hermes Agent and Linux services. It does not create cloud accounts or configure Alexa automatically. Start with a **test environment**, preserve working configurations and never commit live secrets.

## Requirements

- Linux controller with Python 3.11+; systemd user services; curl, ssh and sqlite3-enabled Python.
- Existing Hermes Agent gateway, with a compatible model backend such as Ollama.
- AWS account: Lambda Python 3.12, Secrets Manager, DynamoDB, scoped IAM permissions, CloudWatch logs.
- Alexa Developer Console: custom skill and corresponding Alexa account/device.
- Cloudflare zone, tunnel and Access **Service Auth** applications for both Alexa bridge and jobs endpoints.
- Host key verification and appropriate private SSH keys for remote monitoring.
- Optional GnuPG for encrypted backups.

## 1. Hermes and Alexa bridge

Install and configure Hermes Agent according to its upstream instructions, using an authenticated API endpoint. Review the example HTTP bridge at [alexa/bridge](../alexa/bridge/) rather than overwriting an existing bridge.

Local example checks:

~~~bash
systemctl --user is-active hermes-gateway.service hermes-alexa.service
curl -fsS http://127.0.0.1:8642/health
curl -fsS http://127.0.0.1:8765/health
~~~

If a Cloudflare connector is on another host, the bridge must bind to a protected interface reachable by the connector; do not expose it directly to the public Internet.

## 2. Cloudflare Access

Configure two separate published hostnames on a Cloudflare tunnel:

| Example hostname | Backend origin | Protection |
|---|---|---|
| alexa.example.com | Bridge on port 8765 | Dedicated Access Service Auth |
| jobs.example.com | Nexus Edge on port 8772 | Different Access Service Auth |

Use local loopback origins if the connector is colocated with the service, or a trusted LAN destination with firewall restrictions otherwise. A 502 often indicates origin connectivity; a 302 to login can indicate an interactive policy instead of Service Auth. Unauthenticated requests should be rejected.

## 3. AWS Lambda and credentials

Configure Secrets Manager with these JSON keys and **real secret values kept in AWS**:

~~~json
{
  "HERMES_API_KEY": "YOUR_SECRET",
  "CF_ACCESS_CLIENT_ID": "YOUR_SECRET",
  "CF_ACCESS_CLIENT_SECRET": "YOUR_SECRET",
  "NEXUS_EDGE_TOKEN": "YOUR_SECRET",
  "NEXUS_CF_ACCESS_CLIENT_ID": "YOUR_SECRET",
  "NEXUS_CF_ACCESS_CLIENT_SECRET": "YOUR_SECRET"
}
~~~

The schema examples are placeholders, not usable tokens. Set the Lambda environment variables from [aws/.env.example](../aws/.env.example), including HERMES_URL, NEXUS_JOBS_URL, SECRET_NAME, DYNAMODB_TABLE and MODEL. Set the handler to lambda_function.lambda_handler.

DynamoDB: create a table with string partition key **userId** and TTL field **ttl**. Scope Lambda's IAM access to the required secret and table, plus normal CloudWatch logging. Avoid recording bearer tokens or complete request bodies in logs.

The Lambda can cache secrets during a warm invocation. After rotating a token, refresh Lambda execution environments as part of the rollout.

## 4. Alexa custom skill

Create an Alexa custom skill (the provided interaction model uses English UK) and set its Lambda ARN endpoint. Start with [alexa/interaction-model/en-GB.example.json](../alexa/interaction-model/en-GB.example.json).

Required custom intents: ChatIntent, ClearHistoryIntent, StartHealthJobIntent, StartHomelabJobIntent, CheckJobIntent. Save and build the language model. Test launch, conversation, a basic health job, a monitoring job and result retrieval.

Alexa utterances cannot specify the target SSH host; the monitor uses the local allowlist.

## 5. Install Linux components

On the prepared controller host, from a local clone of this repository:

~~~bash
cd stages/stage3
bash install.sh && bash test.sh
cd ../stage4
bash install.sh && python3 test.py
cd ../stage5
bash install.sh && python3 test.py
~~~

Expected markers: STAGE3_OK, STAGE4_OK and STAGE5_LOCAL_OK. The Stage 5 test expects loopback and needs adjustment when Edge is intentionally bound to a trusted LAN interface. Never put Core or Queue on a public interface.

## 6. Stable v1.2 release

The historical v1.2 stage uses a fixed monitoring inventory and should only be installed following its [version-specific instructions](../stages/v1.2/README.md):

~~~bash
cd ../v1.2
bash install.sh
python3 test.py
~~~

The v1.2 code and tag are preserved for existing deployments. Its historic four-host inventory is not a requirement of the new generic model.

## 7. Generic v1.3 development candidate

Configure host aliases, friendly labels and approved checks in the private local hosts file. Read [host configuration](CONFIGURATION.md) and [stage README](../stages/v1.3/README.md) before installing this **unreleased** version.

~~~bash
cd ../v1.3
python3 test_generic.py
bash install.sh
python3 test.py
~~~

Expected local marker: NEXUS_V13_OK, plus individual host results to inspect. Upgrade does not automatically map historic host roles to new plugins. The installer preserves existing host settings, so you must select your desired checks explicitly.

## 8. Deploy Lambda and validate voice

Back up the existing Lambda version. Deploy [aws/lambda_function.py](../aws/lambda_function.py) and keep the necessary environment and Secrets Manager settings. Offline mocks:

~~~bash
python3 aws/test_lambda.py
~~~

Verify the actual end-to-end flow on an Echo:
- Alexa opens Nexus and talks to the model.
- StartHomelabJobIntent queues a job.
- CheckJobIntent retrieves a grounded report with the configured host labels.

A successful mocked test or a responding SSH host is not a guarantee that every service is healthy.

## 9. Backup, rollback and cost

Use [scripts/backup-nexus.sh](../scripts/backup-nexus.sh) to create a GPG-encrypted backup on the controller host. Export your AWS Lambda source, Alexa interaction model and Cloudflare route/policy details separately. Store encryption keys and archives securely.

Each stage contains rollback instructions. Nexus v1.3 does not change Alexa, Hermes or Edge services, but a Lambda code rollback is a separate AWS operation.

AWS Secrets Manager, DynamoDB, Lambda, CloudWatch and Cloudflare can incur charges. Set budgets, monitor usage and consider the privacy implications of transmitting voice requests through cloud providers.
