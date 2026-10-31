import axios from 'axios';
import { keycloak } from '../auth/AuthContext';
import { config } from '../config';

export const api = axios.create({
  baseURL: config.apiBaseUrl,
  timeout: 30000,
});

// Extended timeout API for AI chat (120 seconds to match backend)
export const aiApi = axios.create({
  baseURL: config.apiBaseUrl,
  timeout: 180000,
});

// Shared request interceptor
const requestInterceptor = async (request) => {
  if (keycloak.authenticated) {
    try {
      await keycloak.updateToken(30);
    } catch {
      await keycloak.login();
    }
    request.headers.Authorization = `Bearer ${keycloak.token}`;
  }
  request.headers['X-Request-ID'] = globalThis.crypto?.randomUUID?.() || `req-${Date.now()}-${Math.random()}`;
  return request;
};

// Shared response interceptor
const responseErrorInterceptor = async (error) => {
  if (error.response?.status === 401 && keycloak.authenticated) {
    await keycloak.login();
  }
  return Promise.reject(error);
};

// Apply interceptors to both api instances
api.interceptors.request.use(requestInterceptor);
api.interceptors.response.use((r) => r, responseErrorInterceptor);
aiApi.interceptors.request.use(requestInterceptor);
aiApi.interceptors.response.use((r) => r, responseErrorInterceptor);

export function errorMessage(error) {
  const detail = error.response?.data?.detail;
  if (Array.isArray(detail)) return detail.map((item) => item.msg || String(item)).join(', ');
  if (typeof detail === 'string') return detail;
  return error.message || 'Une erreur inattendue est survenue.';
}

export async function uploadImage(file) {
  const body = new FormData();
  body.append('file', file);
  const response = await api.post('/media/upload', body, {
    timeout: 60000,
  });
  return response.data;
}
