import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

export const api = axios.create({ baseURL: "/api/v1" });

const ACCESS = "mc_access";
const REFRESH = "mc_refresh";

export const tokens = {
  get access() { return sessionStorage.getItem(ACCESS); },
  get refresh() { return sessionStorage.getItem(REFRESH); },
  set(access: string, refresh: string) {
    sessionStorage.setItem(ACCESS, access);
    sessionStorage.setItem(REFRESH, refresh);
  },
  clear() {
    sessionStorage.removeItem(ACCESS);
    sessionStorage.removeItem(REFRESH);
  },
};

api.interceptors.request.use((config) => {
  if (tokens.access) config.headers.Authorization = `Bearer ${tokens.access}`;
  return config;
});

let refreshing: Promise<string> | null = null;

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const original = error.config as InternalAxiosRequestConfig & { _retry?: boolean };
    if (error.response?.status === 401 && tokens.refresh && !original._retry && !original.url?.includes("/auth/")) {
      original._retry = true;
      try {
        refreshing ??= axios
          .post("/api/v1/auth/refresh", { refresh_token: tokens.refresh })
          .then((r) => {
            tokens.set(r.data.access_token, r.data.refresh_token);
            return r.data.access_token as string;
          })
          .finally(() => { refreshing = null; });
        const access = await refreshing;
        original.headers.Authorization = `Bearer ${access}`;
        return api(original);
      } catch {
        tokens.clear();
        window.location.assign("/login");
      }
    }
    return Promise.reject(error);
  },
);

/** Messaggio leggibile da un errore API (formato {code, detail}). */
export function errorMessage(e: unknown): string {
  if (axios.isAxiosError(e)) {
    const d = e.response?.data as { detail?: unknown } | undefined;
    if (typeof d?.detail === "string") return d.detail;
    if (Array.isArray(d?.detail)) return d.detail.map((x: { msg: string; loc: string[] }) => `${x.loc.slice(1).join(".")}: ${x.msg}`).join("; ");
    if (e.response?.status === 409) return "Il record è stato modificato da un altro utente: ricaricare i dati.";
    return e.message;
  }
  if (e instanceof Error) return e.message;
  return String(e);
}
