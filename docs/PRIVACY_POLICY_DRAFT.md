# Nexus privacy policy template (DRAFT)

**Operator:** [OPERATOR NAME] | **Contact:** [CONTACT EMAIL] | **Last reviewed:** [DATE]

Nexus is an AI voice assistant that connects Alexa with an operator-managed conversational AI and a restricted infrastructure monitoring service. Alexa and AWS process voice requests and identifiers; Cloudflare carries authenticated requests to the operator's configured services. A local or privately hosted model may generate text responses.

Nexus may store limited recent dialogue and a last-job reference in AWS DynamoDB. The example configuration uses a short session retention period, but DynamoDB TTL deletion is asynchronous. Completed jobs, monitoring metadata and technical logs may be retained in the operator's SQLite queue, AWS CloudWatch, Cloudflare or local services. Monitoring applies only to systems configured by the operator.

A deploying operator must fill in the **actual** data processing entities, regions, retention periods, security measures, deletion/contact procedures and privacy rights before publication. Deleting Alexa's recordings does not automatically erase developer-controlled data.

Do not speak passwords, financial details or other sensitive information to the skill. AI answers may be inaccurate. Nexus is not ready for public or child-directed distribution without additional review.

**Template only.** This is not a complete privacy notice or legal assessment.
