#!/usr/bin/env bash
# Build the app, inject config.json from Secrets Manager, sync to S3, invalidate CloudFront.
# Required env: S3_BUCKET, CLOUDFRONT_ID (default: EO0ICKBGONQLM)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

S3_BUCKET="${S3_BUCKET:?Set S3_BUCKET to your UI bucket name}"
CLOUDFRONT_ID="${CLOUDFRONT_ID:?Set CLOUDFRONT_ID to your CloudFront distribution id}"
SECRET_ID="${SECRET_ID:?Set SECRET_ID to your frontend config secret name}"

npm ci
npm run build
"$ROOT/scripts/write-config-from-secret.sh" "$ROOT/dist/config.json"

aws s3 sync "$ROOT/dist/" "s3://${S3_BUCKET}/" --delete
aws cloudfront create-invalidation --distribution-id "$CLOUDFRONT_ID" --paths "/*" --output text
echo "Deployed to s3://${S3_BUCKET}/"
