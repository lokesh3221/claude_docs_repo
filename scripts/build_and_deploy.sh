#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

: "${CDK_DEFAULT_ACCOUNT:?CDK_DEFAULT_ACCOUNT must be set}"
: "${CDK_DEFAULT_REGION:?CDK_DEFAULT_REGION must be set}"

STAGE="${CDK_STAGE:-dev}"
APP_SHORT="${CDK_APP_SHORT_NAME:-rcabot}"
BRAND_DOMAIN="${CDK_BRAND_DOMAIN:-example.com}"
QUALIFIER="rcabotv1"

echo "Account : $CDK_DEFAULT_ACCOUNT"
echo "Region  : $CDK_DEFAULT_REGION"
echo "Stage   : $STAGE"
echo "App     : $APP_SHORT"
echo "Domain  : $BRAND_DOMAIN"

CDK_CTX=(
  -c "account=$CDK_DEFAULT_ACCOUNT"
  -c "region=$CDK_DEFAULT_REGION"
  -c "stage=$STAGE"
  -c "appShortName=$APP_SHORT"
  -c "brandDomain=$BRAND_DOMAIN"
)

echo "Destroying existing stacks (if any)..."
npx aws-cdk@2 destroy --all --force "${CDK_CTX[@]}" || true

echo "Bootstrapping $CDK_DEFAULT_REGION..."
npx aws-cdk@2 bootstrap "aws://${CDK_DEFAULT_ACCOUNT}/${CDK_DEFAULT_REGION}" --qualifier "$QUALIFIER"

echo "Bootstrapping us-east-1 (CloudFront WAF)..."
npx aws-cdk@2 bootstrap "aws://${CDK_DEFAULT_ACCOUNT}/us-east-1" --qualifier "$QUALIFIER"

echo "Deploying..."
npx aws-cdk@2 deploy --all --require-approval broadening "${CDK_CTX[@]}" "$@"

echo "Done. Admin user: admin@${BRAND_DOMAIN}"
echo "Retrieve password from Secrets Manager (*cognito-admin* secret in ${CDK_DEFAULT_REGION})."
