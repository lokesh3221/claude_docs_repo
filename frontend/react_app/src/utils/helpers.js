/** Minimum length for a chat session_id (custom or generated). */
export const MIN_SESSION_ID_LENGTH = 33;

function randomHexBytes(byteLen) {
  const arr = new Uint8Array(byteLen);
  if (typeof crypto !== 'undefined' && crypto.getRandomValues) {
    crypto.getRandomValues(arr);
  } else {
    for (let i = 0; i < byteLen; i += 1) {
      arr[i] = Math.floor(Math.random() * 256);
    }
  }
  return Array.from(arr, (b) => b.toString(16).padStart(2, '0')).join('');
}

/**
 * Chat session ID used with the WebSocket backend — always ≥ MIN_SESSION_ID_LENGTH.
 */
export function generateSessionId() {
  const ts = Date.now().toString();
  const rnd = randomHexBytes(16);
  return `session-${ts}-${rnd}`;
}

/**
 * Generate a short unique ID (for message keys, etc.)
 */
export const uid = () => {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
};

/**
 * Current time as HH:MM:SS string.
 */
export const nowTs = () => {
  return new Date().toTimeString().slice(0, 8);
};
