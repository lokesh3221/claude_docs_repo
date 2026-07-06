#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

: "${CDK_DEFAULT_ACCOUNT:?Set CDK_DEFAULT_ACCOUNT}"
: "${CDK_DEFAULT_REGION:?Set CDK_DEFAULT_REGION}"

STAGE="${CDK_STAGE:-dev}"
export CDK_SKIP_BEDROCK_MODEL_CHECK="${CDK_SKIP_BEDROCK_MODEL_CHECK:-1}"
export CDK_NAG_VERBOSE="${CDK_NAG_VERBOSE:-1}"

if [[ -d .venv ]]; then
  source .venv/bin/activate
fi

if [[ -n "${CDK_BIN:-}" ]]; then
  CDK="$CDK_BIN"
elif command -v cdk >/dev/null 2>&1; then
  CDK="cdk"
elif command -v npx >/dev/null 2>&1; then
  CDK="npx aws-cdk"
else
  echo "AWS CDK CLI not found. Install with: npm install -g aws-cdk"
  exit 1
fi
LOG="$(mktemp)"
trap 'rm -f "$LOG"' EXIT

echo "Running CDK synth with cdk-nag (stage=${STAGE})…"
$CDK synth \
  -c "account=${CDK_DEFAULT_ACCOUNT}" \
  -c "region=${CDK_DEFAULT_REGION}" \
  -c "stage=${STAGE}" \
  >"$LOG" 2>&1

if grep -E 'AwsSolutions-[A-Z0-9]+:' "$LOG"; then
  echo ""
  echo "Unresolved cdk-nag findings detected. Review output above or run:"
  echo "  CDK_NAG_VERBOSE=1 $CDK synth -c account=... -c region=... -c stage=${STAGE}"
  exit 1
fi

echo "cdk-nag: no unresolved AwsSolutions findings."
