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

// On 401 from a KC-issued token, the token has likely expired.
// Redirect to the KC login page so the user can re-authenticate.
api.interceptors.response.use(
  (resp) => resp,
  (error: AxiosError) => {
    const original = error.config as InternalAxiosRequestConfig & { _retry?: boolean };
    if (
      error.response?.status === 401 &&
      original &&
      !original._retry &&
      !original.url?.includes("/auth/")
    ) {
      // Clear local tokens; the Login page handles redirect to KC.
      useAuth.getState().logout();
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
