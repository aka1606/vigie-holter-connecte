import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, setUnauthorizedHandler, type Me } from './api'

type Ctx = { me: Me | null; loading: boolean; refresh: () => Promise<void>; logout: () => Promise<void>; setMe: (m: Me | null) => void }
const AuthCtx = createContext<Ctx>(null!)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(true)
  const refresh = useCallback(async () => {
    try { setMe(await api<Me>('/auth/me')) } catch { setMe(null) } finally { setLoading(false) }
  }, [])
  const logout = useCallback(async () => {
    try { await api('/auth/logout', { method: 'POST' }) } catch { /* déjà déconnecté */ }
    setMe(null)
  }, [])
  useEffect(() => { setUnauthorizedHandler(() => setMe(null)); refresh() }, [refresh])
  return <AuthCtx.Provider value={{ me, loading, refresh, logout, setMe }}>{children}</AuthCtx.Provider>
}
export const useAuth = () => useContext(AuthCtx)

/** Recharge périodiquement une ressource (les urgences changent sans que le médecin clique). */
export function usePolling<T>(load: () => Promise<T>, everyMs: number, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const reload = useCallback(async () => {
    try { setData(await load()); setError(null) } catch (e) { setError((e as Error).message) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  useEffect(() => {
    reload()
    const t = setInterval(reload, everyMs)
    return () => clearInterval(t)
  }, [reload, everyMs])
  return { data, error, reload }
}
