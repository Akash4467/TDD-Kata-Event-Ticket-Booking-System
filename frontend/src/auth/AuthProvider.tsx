import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import type { AuthApi } from '../api/AuthApi'
import type { TokenStore } from '../api/TokenStore'
import type { User } from '../api/types'

interface AuthState {
  status: 'loading' | 'ready'
  user: User | null
  login(email: string, password: string): Promise<void>
  register(email: string, password: string): Promise<void>
  logout(): void
}

const AuthContext = createContext<AuthState | null>(null)

/** Fired (by the HTTP client) when the server rejects the stored token mid-session. */
export const SESSION_EXPIRED = 'tickets:session-expired'


/** The signed-in user for the whole app. A stored token is checked with the server on load. */
export function AuthProvider({ api, tokens, children }: { api: AuthApi; tokens: TokenStore; children: ReactNode }) {
  const [status, setStatus] = useState<AuthState['status']>('loading')
  const [user, setUser] = useState<User | null>(null)

  const logout = useCallback(() => {
    tokens.clear()
    setUser(null)
  }, [tokens])

  useEffect(() => {
    window.addEventListener(SESSION_EXPIRED, logout)
    return () => window.removeEventListener(SESSION_EXPIRED, logout)
  }, [logout])

  useEffect(() => {
    if (!tokens.get()) {
      setStatus('ready')
      return
    }
    api
      .me()
      .then(setUser)
      .catch(logout)
      .finally(() => setStatus('ready'))
  }, [api, tokens, logout])

  const login = useCallback(
    async (email: string, password: string) => {
      tokens.set(await api.login(email, password))
      setUser(await api.me())
    },
    [api, tokens],
  )

  const register = useCallback(
    async (email: string, password: string) => {
      await api.register(email, password)
      await login(email, password)
    },
    [api, login],
  )

  const value = useMemo(() => ({ status, user, login, register, logout }), [status, user, login, register, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth must be used inside <AuthProvider>')
  return auth
}
