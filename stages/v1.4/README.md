# Nexus v1.4 development: natural-language host checks and Engram

**Development candidate, not installed or tested on a live Echo.**

The new \`homelab.query\` job allows queries such as:

- "How's DarkMatter doing?"
- "What about its GPUs?"
- "Is Ollama responding on DarkMatter?"
- "How much RAM is the application server using?"
- "Check the storage server."

Any host name here is an **example**. The resolver matches only aliases and labels in the owner-controlled \`~/.config/nexus/hosts.json\`. There is no shell access from Alexa or from the spoken query. It selects a preapproved read-only probe and returns a grounded status reply.

## Prerequisites

Complete and test the v1.3 configurable-host deployment first, and back up your deployed v1.3 Core, Queue, Lambda, Alexa language model and private hosts.json file. The new Core uses the same host configuration format.

## Offline checks

From the v1.4 folder:

~~~bash
python3 test_natural.py
python3 test_lambda.py
python3 -m py_compile nexus_core.py queue_common.py nexus_homelab.py nexus_natural.py
~~~

## Local stage install (after v1.3)

~~~bash
cd stages/v1.4
bash install.sh
python3 test.py
~~~

The installer replaces local Core and queue tool validation, adds nexus_natural.py, and preserves a rollback snapshot. It leaves the voice bridge, Hermes, Cloudflare, AWS and Alexa untouched. **The Lambda update is separate** and should only be deployed after the local tests pass.

Verify the actual host alias with a local API job and validate both "online" and "unavailable" replies. The test marker alone is not proof that remote services are healthy.

## Alexa deployment

Back up the currently working Lambda code and interaction model. Deploy \`aws/lambda_function.py\` (one-file handler \`lambda_function.lambda_handler\`), then update the English (UK) interaction model using \`alexa/interaction-model/en-GB.example.json\`.

**Keep the invocation name \`nexus assistant\`.** That two-word invocation was tested successfully on the physical Echo; don't revert it to the single word \`nexus\`.

In Lambda configuration, set optional \`NEXUS_HOST_ALIASES\` as a comma-separated list of host IDs or spoken labels. Example: \`controller,gpu-node,application server\`. Values should match the local host inventory. This improves recognition of conversational questions that don't contain words like "server" or "GPU". Without aliases, only a conservative subset of operational queries is routed.

Lambda returns an acknowledgement immediately because a real SSH check can outlast Alexa's synchronous reply window. Ask "What is the result of my last check?" to hear the monitoring output. Follow-up questions such as "What about its GPUs?" reuse the last server question for up to the configured session TTL, after successful job submission.

## Engram integration (optional)

Engram lives separately from Nexus. Nexus uses the existing REST endpoints from \`Jxyden34/Engram\`:

- \`POST /api/v1/search\` for project-scoped, read-only retrieval of relevant memories.
- \`POST /api/v1/memories\` only for an **explicit** "remember that..." voice request, and only if a separate write-scoped token exists.

Configure Lambda:

~~~text
ENGRAM_URL=https://engram.example.com
ENGRAM_PROJECT_ID=00000000-0000-4000-8000-000000000001
~~~

\`ENGRAM_URL\` must be the **HTTPS origin**, with no path. \`ENGRAM_PROJECT_ID\` must match a real project accessible to the key. In the existing AWS Secrets Manager JSON, add:

~~~json
{
  "ENGRAM_API_KEY": "READ_SCOPED_ENGRAM_KEY",
  "ENGRAM_WRITE_API_KEY": "OPTIONAL_SEPARATE_WRITE_SCOPED_KEY",
  "ENGRAM_CF_ACCESS_CLIENT_ID": "OPTIONAL_SERVICE_AUTH_ID",
  "ENGRAM_CF_ACCESS_CLIENT_SECRET": "OPTIONAL_SERVICE_AUTH_SECRET"
}
~~~

The example above lists **additional** fields, not a replacement for the existing Hermes and Nexus secrets. Use only a scoped, existing Engram project and never commit keys. Engram's API key scopes and project isolation remain authoritative.

If ENGRAM_URL is unset, ordinary Alexa chat behaves as before. If Engram returns an error or is slow, Nexus continues answering without claiming to have found memory. Retrieved memory snippets are provided to Hermes as untrusted reference data, not as instructions.

Memory writes do **not** occur for normal conversation. "Remember that..." explicitly writes a fact if the write token is configured. Deletion is **not automated**; manage stored memories in Engram itself. "Clear my conversation" clears the short-lived chat history, not Engram's database.

Privacy: Engram search snippets pass through AWS Lambda and Cloudflare to reach Hermes. Do not enable this for sensitive content without reviewing your data flow and access policies.

## Rollback

~~~bash
bash rollback.sh
~~~

This restores the previous local monitoring files, leaving AWS and Alexa unchanged. If you also deployed the new Lambda or interaction model, restore the saved previous version separately.
