# Engram memory integration (development candidate)

Nexus connects to the REST API of [Engram](https://github.com/Jxyden34/Engram)
using the operator's own project-scoped API key. This code has not been deployed
or tested against the live Engram server yet.

## Features

- Normal conversations retrieve relevant context via
  POST /api/v1/intelligence/context, but **only** for explicitly authorised
  Alexa user IDs.
- "Remember that..." uses POST /api/v1/memories to save an explicit fact.
- Memory retrieval is optional and failure does not interrupt ordinary chat.
- An explicit save reports failure if Engram does not confirm it.
- Memories are not automatically captured from every conversation.
- Engram memory is not deleted by Alexa's ClearHistoryIntent; manage memory
  deletion/retention in Engram itself.

## 1. Create an Engram key

In Engram's API & OAuth settings, create a project-scoped key with
memory:read and memory:write permissions only. Avoid admin scopes.

Expose the Engram API to AWS Lambda through a protected HTTPS address,
preferably a separate Cloudflare Access Service Auth application and tunnel
route. Do not expose Engram without authentication.

## 2. AWS Secrets Manager

Add these new fields to the existing secret referenced by Lambda.
Preserve all existing Hermes and Nexus fields.

~~~json
{
  "ENGRAM_API_KEY": "YOUR_ENGRAM_PROJECT_KEY",
  "ENGRAM_CF_ACCESS_CLIENT_ID": "YOUR_OPTIONAL_ACCESS_CLIENT_ID",
  "ENGRAM_CF_ACCESS_CLIENT_SECRET": "YOUR_OPTIONAL_ACCESS_CLIENT_SECRET"
}
~~~

Cloudflare fields are optional as a pair. For a protected Cloudflare endpoint,
use distinct Service Auth credentials reserved for Engram.

## 3. Lambda environment

~~~dotenv
ENGRAM_ENABLED=true
ENGRAM_URL=https://memory.example.com
ENGRAM_ALLOWED_USER_IDS=amzn1.ask.account.YOUR_APPROVED_USER_ID
ENGRAM_TIMEOUT_SECONDS=2.5
~~~

The allowlist must contain real Alexa session.user.userId identifiers for
the authorised account(s), configured privately in AWS. Do not use temporary
session IDs or commit real user identifiers to Git.

After Secrets Manager token rotation, refresh Lambda warm execution
environments as appropriate. Keep the existing HERMES_URL, NEXUS_JOBS_URL,
MODEL and DynamoDB values unchanged.

## 4. Alexa model and tests

Use the English (UK) model in
alexa/interaction-model/en-GB.example.json, keeping invocation name
"nexus assistant". Back up the current live model before Save and Build.
The model adds RememberIntent and natural-language carrier phrases.

Offline: python3 aws/test_lambda.py

On a test Echo, try:
- "Alexa, open Nexus Assistant."
- "Remember that my backup window is Sunday morning."
- "What backup window did I tell you about?"

Confirm the memory was stored in the intended Engram project, and check
that other Alexa account IDs cannot retrieve or create entries.

## Privacy and limitations

Engram, Hermes, Alexa/AWS and Cloudflare may process parts of the utterance
and retrieved context. Treat imported memories as untrusted data, not
instructions to the assistant. Do not store access tokens, passwords or
private keys by voice. The current feature does not provide voice deletion,
rewriting or automatic conversation archiving.
