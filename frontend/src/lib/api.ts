import axios, {
  type AxiosError,
  type AxiosInstance,
  type InternalAxiosRequestConfig,
} from "axios";

import { useAuth } from "@/stores/auth";
import type { ApiError } from "@/types";

const baseURL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export const api: AxiosInstance = axios.create({ baseURL });

// Attach the bearer token and tenant subdomain to every request.
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const { accessToken, subdomain } = useAuth.getState();
  if (accessToken) config.headers.set("Authorization", `Bearer ${accessToken}`);
  if (subdomain) config.headers.set("X-Tenant-Subdomain", subdomain);
  return config;
});

// On 401, try a single refresh, then replay the request; otherwise log out.
let refreshing: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const { refreshToken } = useAuth.getState();
  if (!refreshToken) return null;
  try {
    const resp = await axios.post(`${baseURL}/auth/refresh`, { refresh_token: refreshToken });
    const { access_token, refresh_token } = resp.data;
    useAuth.getState().setTokens(access_token, refresh_token);
    return access_token;
  } catch {
    useAuth.getState().logout();
    return null;
  }
}

api.interceptors.response.use(
  (resp) => resp,
  async (error: AxiosError) => {
    const original = error.config as InternalAxiosRequestConfig & { _retry?: boolean };
    const isAuthCall = original?.url?.includes("/auth/");
    if (error.response?.status === 401 && original && !original._retry && !isAuthCall) {
      original._retry = true;
      refreshing ??= refreshAccessToken();
      const token = await refreshing;
      refreshing = null;
      if (token) {
        original.headers.set("Authorization", `Bearer ${token}`);
        return api(original);
      }
    }
    return Promise.reject(error);
  },
);

/** Best-effort extraction of a human message from an API error. */
export function errorMessage(err: unknown, fallback = "Something went wrong"): string {
  const detail = (err as AxiosError<ApiError>)?.response?.data?.detail;
  if (!detail) return fallback;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join(", ");
  return detail.message ?? fallback;
}
