import { create } from "zustand";
import { persist } from "zustand/middleware";

import type { User } from "@/types";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: User | null;
  /** School subdomain sent as X-Tenant-Subdomain; empty = platform/super-admin. */
  subdomain: string;

  setSession: (tokens: { access: string; refresh: string }, user: User) => void;
  setTokens: (access: string, refresh: string) => void;
  setUser: (user: User) => void;
  setSubdomain: (subdomain: string) => void;
  logout: () => void;
}

export const useAuth = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      subdomain: "",

      setSession: (tokens, user) =>
        set({ accessToken: tokens.access, refreshToken: tokens.refresh, user }),
      setTokens: (access, refresh) => set({ accessToken: access, refreshToken: refresh }),
      setUser: (user) => set({ user }),
      setSubdomain: (subdomain) => set({ subdomain }),
      logout: () => set({ accessToken: null, refreshToken: null, user: null }),
    }),
    { name: "bioattend-auth" },
  ),
);

export const isAuthenticated = () => Boolean(useAuth.getState().accessToken);
