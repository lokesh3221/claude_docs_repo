/** Set once after runtime config is loaded (from config.json or Vite env fallback). */
let runtimeConfig = null;

export function setRuntimeConfig(config) {
  runtimeConfig = config;
}

export function getRuntimeConfig() {
  return runtimeConfig;
}
