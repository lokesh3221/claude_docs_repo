import { createContext, useContext, useState, useEffect, useMemo } from 'react';
import { setRuntimeConfig } from '@/config/runtime';
import { LoadingFallback } from '@/components';

const ConfigContext = createContext(null);

const REQUIRED_KEYS = [
  'VITE_COGNITO_REGION',
  'VITE_COGNITO_USER_POOL_ID',
  'VITE_COGNITO_CLIENT_ID',
  'VITE_TICKET_API_URL',
  'VITE_TICKET_API_KEY',
  'VITE_WEBSOCKET_BASE_URL',
];

function mergeViteEnv(overrides = {}) {
  const out = { ...overrides };
  for (const key of REQUIRED_KEYS) {
    if (!out[key] && import.meta.env[key]) {
      out[key] = import.meta.env[key];
    }
  }
  return out;
}

function validateConfig(obj) {
  const missing = REQUIRED_KEYS.filter((k) => !obj[k]);
  return missing;
}

export const ConfigProvider = ({ children }) => {
  const [config, setConfig] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    const base = import.meta.env.BASE_URL || '/';
    const path = (base.endsWith('/') ? base : `${base}/`) + 'config.json';
    const url = new URL(path, window.location.origin).href;

    fetch(url, { cache: 'no-store' })
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((data) => {
        const merged = mergeViteEnv(data);
        const missing = validateConfig(merged);
        if (missing.length) throw new Error(`Missing keys: ${missing.join(', ')}`);
        if (!cancelled) {
          setRuntimeConfig(merged);
          setConfig(merged);
        }
      })
      .catch(() => {
        const merged = mergeViteEnv({});
        const missing = validateConfig(merged);
        if (!cancelled) {
          if (missing.length) {
            setError(
              `No config.json and missing Vite env: ${missing.join(
                ', ',
              )}. Add public/config.json or a .env file for local dev.`,
            );
          } else {
            setRuntimeConfig(merged);
            setConfig(merged);
          }
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const value = useMemo(() => ({ config }), [config]);

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f0f2f8] dark:bg-[#0d0f1a] p-8">
        <div className="max-w-md rounded-xl border border-red-200 dark:border-red-900/50 bg-white dark:bg-[#12141f] p-6 text-center shadow-lg">
          <h1 className="text-lg font-semibold text-[#0f1117] dark:text-[#eceef8] mb-2">
            Configuration error
          </h1>
          <p className="text-sm text-[#5a6478] dark:text-[#7b82a8] leading-relaxed">{error}</p>
        </div>
      </div>
    );
  }

  if (!config) {
    return <LoadingFallback />;
  }

  return <ConfigContext.Provider value={value}>{children}</ConfigContext.Provider>;
};

/** Full runtime config object (same shape as former import.meta.env VITE_* keys). */
export const useConfig = () => {
  const ctx = useContext(ConfigContext);
  if (!ctx?.config) {
    throw new Error('useConfig must be used within ConfigProvider after config is loaded');
  }
  return ctx.config;
};
