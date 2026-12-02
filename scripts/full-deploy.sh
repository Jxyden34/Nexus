#!/usr/bin/env bash
# Historical one-shot Hermes installer retired to prevent accidental damage.
set -Eeuo pipefail
echo "The original full deploy script is disabled. It used an upstream example" >&2
echo "endpoint and could overwrite production Lambda configuration." >&2
echo "See docs/SETUP.md, docs/ENGRAM.md and docs/NATURAL_LANGUAGE.md." >&2
echo "For code-only deployment use scripts/deploy-lambda.sh explicitly." >&2
exit 1
