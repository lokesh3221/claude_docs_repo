import { getRuntimeConfig } from './runtime';

const KEYS = [
  'VITE_COGNITO_REGION',
  'VITE_COGNITO_USER_POOL_ID',
  'VITE_COGNITO_CLIENT_ID',
  'VITE_TICKET_API_URL',
  'VITE_TICKET_API_KEY',
  'VITE_WEBSOCKET_BASE_URL',
  'VITE_BRAND_NAME',
  'VITE_APP_TITLE',
  'VITE_FOOTER_TEXT',
];

/**
 * Effective configuration: runtime (from config.json) first, then Vite build-time env.
 */
export function getEnv() {
  const rt = getRuntimeConfig();
  const out = {};
  for (const key of KEYS) {
    out[key] = rt?.[key] ?? import.meta.env[key];
  }
  out.VITE_SESSION_FIELDS = rt?.VITE_SESSION_FIELDS ?? import.meta.env.VITE_SESSION_FIELDS ?? [];
  return out;
}

export function getBrandName() {
  return getEnv().VITE_BRAND_NAME || 'Support';
}

export function getAppTitle() {
  return getEnv().VITE_APP_TITLE || `${getBrandName()} Support Platform`;
}

export function getFooterText() {
  return getEnv().VITE_FOOTER_TEXT || `${getBrandName()} — Internal Use Only`;
}

export function getSessionFields() {
  const raw = getEnv().VITE_SESSION_FIELDS;
  if (Array.isArray(raw)) return raw;
  if (typeof raw === 'string' && raw.trim()) {
    try {
      return JSON.parse(raw);
    } catch {
      return [];
    }
  }
  return [
    { key: 'mobile_number', label: 'Mobile Number', required: true, placeholder: 'e.g. 5550100100' },
    { key: 'account_id', label: 'Account ID', required: false, placeholder: 'ACC-000000' },
  ];
}

export default getEnv;
