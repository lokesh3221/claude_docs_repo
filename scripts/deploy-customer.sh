#!/usr/bin/env bash
# Deploy platform for a config pack using customers/{config_pack_id}/deploy.env
set -euo pipefail

CONFIG_PACK_ID="${1:?Usage: deploy-customer.sh <config_pack_id> [stage]}"
STAGE="${2:-Dev}"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

DEPLOY_ENV_FILE="$ROOT/customers/$CONFIG_PACK_ID/deploy.env"
if [[ ! -f "$DEPLOY_ENV_FILE" ]]; then
  echo "ERROR: Config pack not found: $DEPLOY_ENV_FILE" >&2
  exit 1
fi

# Load non-secret deploy flags from deploy.env
set -a
# shellcheck source=/dev/null
source "$DEPLOY_ENV_FILE"
set +a

# Optional secrets from customers/{id}/secrets.env (never commit real values)
SECRETS_FILE="$ROOT/customers/$CONFIG_PACK_ID/secrets.env"
if [[ -f "$SECRETS_FILE" ]]; then
  set -a
  # shellcheck source=/dev/null
  source "$SECRETS_FILE"
  set +a
fi

ACCOUNT_ID="${CDK_DEFAULT_ACCOUNT:-$(aws sts get-caller-identity --query Account --output text)}"
REGION="${CDK_DEFAULT_REGION:-ap-south-1}"

CUSTOMER_ID="${CDK_CUSTOMER_ID:-$CONFIG_PACK_ID}"
PREFIX="${CDK_PREFIX:?CDK_PREFIX is required in deploy.env}"
APP_NAME="${CDK_APP_NAME:-platform-support}"
BRAND="${CDK_BRAND:-Support}"
BRAND_DOMAIN="${CDK_BRAND_DOMAIN:-example.com}"
DEPLOY_STAGE="${CDK_STAGE:-$STAGE}"
GEO_ALLOWLIST="${CDK_GEO_ALLOWLIST:-none}"
CRM_TYPE="${CDK_CRM_TYPE:-none}"
PROFILE_TYPE="${CDK_PROFILE_TYPE:-none}"

if [[ -z "${cognitoAdminPassword:-}" ]]; then
  echo "ERROR: cognitoAdminPassword is required." >&2
  echo "  Set it in customers/$CONFIG_PACK_ID/secrets.env (see secrets.env.example)" >&2
  echo "  or export cognitoAdminPassword before running this script." >&2
  exit 1
fi

echo "==> Validating config pack: $CONFIG_PACK_ID"
python3 scripts/validate-customer-pack.py "$CONFIG_PACK_ID"

CDK_ARGS=(
  deploy --all --require-approval never
  -c "account=$ACCOUNT_ID"
  -c "region=$REGION"
  -c "customerId=$CUSTOMER_ID"
  -c "prefix=$PREFIX"
  -c "brand=$BRAND"
  -c "brandDomain=$BRAND_DOMAIN"
  -c "appName=$APP_NAME"
  -c "stage=$DEPLOY_STAGE"
  -c "geoAllowlist=$GEO_ALLOWLIST"
  -c "crmType=$CRM_TYPE"
  -c "profileType=$PROFILE_TYPE"
  -c "cognitoAdminPassword=$cognitoAdminPassword"
)

# Pass optional integration secrets when set
[[ -n "${profileApiUrl:-}" ]] && CDK_ARGS+=(-c "profileApiUrl=$profileApiUrl")
[[ -n "${profileApiKey:-}" ]] && CDK_ARGS+=(-c "profileApiKey=$profileApiKey")
[[ -n "${crmTokenUrl:-}" ]] && CDK_ARGS+=(-c "crmTokenUrl=$crmTokenUrl")
[[ -n "${crmCaseUrl:-}" ]] && CDK_ARGS+=(-c "crmCaseUrl=$crmCaseUrl")
[[ -n "${crmClientId:-}" ]] && CDK_ARGS+=(-c "crmClientId=$crmClientId")
[[ -n "${crmClientSecret:-}" ]] && CDK_ARGS+=(-c "crmClientSecret=$crmClientSecret")

echo "==> Deploying stacks: customer=$CUSTOMER_ID prefix=$PREFIX stage=$DEPLOY_STAGE region=$REGION"
cdk "${CDK_ARGS[@]}" "${@:3}"

CONFIG_BUCKET="${PREFIX}-config"
echo "==> Uploading config pack to s3://${CONFIG_BUCKET}/"
python3 scripts/upload-config-pack.py "$CONFIG_PACK_ID" \
  --bucket "$CONFIG_BUCKET" \
  --region "$REGION"

echo "==> Deploy complete for $CONFIG_PACK_ID ($DEPLOY_STAGE)"
echo "    Config bucket: s3://${CONFIG_BUCKET}/customers/${CONFIG_PACK_ID}/"
echo "    Check CloudFormation outputs for CloudFront URL, WebSocket URL, and Cognito IDs."
