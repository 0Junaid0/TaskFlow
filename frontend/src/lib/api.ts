import axios, { type AxiosError, type InternalAxiosRequestConfig } from "axios";

import { useAuthStore } from "@/stores/authStore";
import type { ApiErrorEnvelope } from "@/types/auth";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = useAuthStore.getState().accessToken;
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const { refreshToken, setTokens, clearSession } = useAuthStore.getState();
  if (!refreshToken) {
    clearSession();
    return null;
  }
  try {
    const { data } = await axios.post<{ access: string; refresh?: string }>(
      `${API_BASE_URL}/auth/token/refresh/`,
      { refresh: refreshToken }
    );
    setTokens({
      access: data.access,
      refresh: data.refresh ?? refreshToken,
    });
    return data.access;
  } catch {
    clearSession();
    return null;
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
    const url = originalRequest?.url ?? "";
    const isAuthEndpoint =
      url.includes("/auth/login/") ||
      url.includes("/auth/register/") ||
      url.includes("/auth/token/refresh/");

    if (error.response?.status === 401 && originalRequest && !originalRequest._retry && !isAuthEndpoint) {
      originalRequest._retry = true;
      if (!refreshPromise) {
        refreshPromise = refreshAccessToken().finally(() => {
          refreshPromise = null;
        });
      }
      const newAccess = await refreshPromise;
      if (newAccess && originalRequest.headers) {
        originalRequest.headers.Authorization = `Bearer ${newAccess}`;
        return api(originalRequest);
      }
    }
    return Promise.reject(error);
  }
);

export function extractApiError(error: unknown): string {
  if (axios.isAxiosError<ApiErrorEnvelope>(error)) {
    const payload = error.response?.data?.error;
    if (payload?.details && typeof payload.details === "object") {
      const firstVal = Object.values(payload.details)[0];
      if (Array.isArray(firstVal) && firstVal.length > 0) {
        return String(firstVal[0]);
      }
      if (typeof firstVal === "string") {
        return firstVal;
      }
    }
    if (payload?.message) {
      return payload.message;
    }
  }
  return "Something went wrong. Please try again.";
}
