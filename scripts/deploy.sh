#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

: "${CDK_DEFAULT_ACCOUNT:?set CDK_DEFAULT_ACCOUNT}"
: "${CDK_DEFAULT_REGION:?set CDK_DEFAULT_REGION}"

STAGE="${CDK_STAGE:-dev}"
APP_SHORT="${CDK_APP_SHORT_NAME:-rcabot}"
BRAND="${CDK_BRAND_DOMAIN:-example.com}"

exec npx aws-cdk@2 deploy --all --require-approval broadening \
  -c account="$CDK_DEFAULT_ACCOUNT" \
  -c region="$CDK_DEFAULT_REGION" \
  -c stage="$STAGE" \
  -c appShortName="$APP_SHORT" \
  -c brandDomain="$BRAND" \
  "$@"
