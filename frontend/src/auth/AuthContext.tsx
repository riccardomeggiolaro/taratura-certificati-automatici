import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, tokens } from "@/api/client";
import type { User } from "@/api/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  can: (...permissions: string[]) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const loadMe = useCallback(async () => {
    if (!tokens.access) { setLoading(false); return; }
    try {
      setUser((await api.get<User>("/auth/me")).data);
    } catch {
      tokens.clear();
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadMe(); }, [loadMe]);

  const value = useMemo<AuthState>(() => ({
    user,
    loading,
    async login(username, password) {
      const { data } = await api.post("/auth/login", { username, password });
      tokens.set(data.access_token, data.refresh_token);
      setUser((await api.get<User>("/auth/me")).data);
    },
    logout() { tokens.clear(); setUser(null); },
    can: (...perms) => !!user && perms.every((p) => user.permissions.includes(p)),
  }), [user, loading]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth fuori da AuthProvider");
  return ctx;
}

/** Mostra i figli solo se l'utente ha tutti i permessi richiesti. */
export function Can({ perm, children }: { perm: string | string[]; children: ReactNode }) {
  const { can } = useAuth();
  return can(...(Array.isArray(perm) ? perm : [perm])) ? <>{children}</> : null;
}
