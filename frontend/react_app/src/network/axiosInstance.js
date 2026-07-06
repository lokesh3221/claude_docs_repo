import axios from 'axios';
import { getEnv } from '@/config/env';

const axiosInstance = axios.create({
  headers: { 'Content-Type': 'application/json' },
});

// attach api key for ticket requests
axiosInstance.interceptors.request.use((config) => {
  const env = getEnv();
  const ticketUrl = env.VITE_TICKET_API_URL;
  if (ticketUrl && (config.url === ticketUrl || config.url?.startsWith?.(ticketUrl))) {
    config.headers['x-api-key'] = env.VITE_TICKET_API_KEY;
  }
  return config;
});

// normalise errors into a consitent shape
axiosInstance.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status || 0;
    const body = error.response?.data || null;
    const message = error.response
      ? `Server error: ${status}`
      : 'Network error';
    return Promise.reject({ status, body, message });
  }
);

export default axiosInstance;
