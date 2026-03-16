import axios, { AxiosInstance } from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
const WS_BASE_URL = (API_BASE_URL.replace('http', 'ws'));

const API_KEY = import.meta.env.VITE_API_KEY || '';

export const WS_BASE = WS_BASE_URL;

const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
    'X-API-Key': API_KEY,
  },
  timeout: 30000,
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      console.error('NEXUS API: Invalid or missing API key');
    }
    if (error.response?.status === 429) {
      console.warn('NEXUS API: Rate limit exceeded');
    }
    return Promise.reject(error);
  }
);

export default apiClient;
