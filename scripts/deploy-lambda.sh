#!/usr/bin/env bash
# Explicit code-only AWS Lambda deployment, preserving live configuration.
set -Eeuo pipefail
if [[ "$#" -ne 2 || "$1" != "--deploy" ]]; then
  echo "Usage: AWS_REGION=eu-west-1 $0 --deploy FUNCTION_NAME" >&2
  exit 2
fi
FUNCTION="$2"
REGION="$(printenv AWS_REGION || true)"
if [[ -z "$REGION" || ! "$FUNCTION" =~ ^[A-Za-z0-9_-]{1,64}$ ]]; then
  echo "ERROR: Explicit AWS_REGION and valid FUNCTION_NAME required." >&2
  exit 2
fi
for command_name in aws zip mktemp; do
  command -v "$command_name" >/dev/null || { echo "Missing $command_name" >&2; exit 1; }
done
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
test -r "$ROOT/aws/lambda_function.py"
ACCOUNT="$(aws sts get-caller-identity --query Account --output text --region "$REGION")"
echo "Target account: $ACCOUNT, region: $REGION, function: $FUNCTION"
if [[ -n "$(printenv AWS_ACCOUNT_ID || true)" && "$ACCOUNT" != "$(printenv AWS_ACCOUNT_ID)" ]]; then
  echo "AWS account mismatch. Nothing deployed." >&2
  exit 1
fi
echo "Back up the existing Lambda first. Only function code will be updated."
TMP="$(mktemp -d)"
trap 'rm -rf -- "$TMP"' EXIT
cp "$ROOT/aws/lambda_function.py" "$TMP/lambda_function.py"
(cd "$TMP" && zip -q function.zip lambda_function.py)
aws lambda update-function-code --function-name "$FUNCTION" --zip-file "fileb://$TMP/function.zip" --region "$REGION"
aws lambda wait function-updated --function-name "$FUNCTION" --region "$REGION"
echo "Lambda source updated; environment variables and secrets are unchanged."
