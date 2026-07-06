#!/usr/bin/env bash
# Write browser-safe config JSON: only VITE_* keys from the merged runtime secret.
# Backend-only keys (CRM, profile API, etc.) never go to S3 / public config.json.
# Usage: SECRET_ID=my-secret ./scripts/write-config-from-secret.sh [output-path]
set -euo pipefail
SECRET_ID="${SECRET_ID:?Set SECRET_ID to your frontend config secret name}"
REGION="${AWS_REGION:-ap-south-1}"
OUT="${1:-dist/config.json}"
mkdir -p "$(dirname "$OUT")"
aws secretsmanager get-secret-value \
  --region "$REGION" \
  --secret-id "$SECRET_ID" \
  --query SecretString \
  --output text \
| python3 -c "
import json, sys
out_path = sys.argv[1]
full = json.load(sys.stdin)
browser = {k: v for k, v in full.items() if k.startswith('VITE_')}
required = [
    'VITE_COGNITO_REGION',
    'VITE_COGNITO_USER_POOL_ID',
    'VITE_COGNITO_CLIENT_ID',
    'VITE_TICKET_API_URL',
    'VITE_TICKET_API_KEY',
    'VITE_WEBSOCKET_BASE_URL',
]
missing = [k for k in required if k not in browser or not str(browser.get(k, '')).strip()]
if missing:
    sys.exit('Secret missing or empty VITE_ keys: ' + ', '.join(missing))
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(browser, f, indent=2)
    f.write('\n')
print('Wrote', out_path, '(VITE_* keys only)')
" "$OUT"
