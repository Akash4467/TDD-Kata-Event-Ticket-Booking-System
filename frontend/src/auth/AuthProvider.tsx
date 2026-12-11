import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import type { AuthApi } from '../api/AuthApi'
import type { TokenStore } from '../api/TokenStore'
import type { User } from '../api/types'

interface AuthState {
  status: 'loading' | 'ready'
  user: User | null
  login(email: string, password: string): Promise<User>
  register(email: string, password: string): Promise<void>
  logout(): void
}

const AuthContext = createContext<AuthState | null>(null)

/** Fired (by the HTTP client) when the server rejects the stored token mid-session. */
export const SESSION_EXPIRED = 'tickets:session-expired'
/** The same, for the admin console's own session. */
export const ADMIN_SESSION_EXPIRED = 'tickets:admin-session-expired'

/**
 * The signed-in user. A stored token is checked with the server on load. The site and the admin console
 * each have one, with their own token store and expiry event, so signing out of one keeps the other.
 */
export function AuthProvider({
  api,
  tokens,
  expiredEvent = SESSION_EXPIRED,
  children,
}: {
  api: AuthApi
  tokens: TokenStore
  expiredEvent?: string
  children: ReactNode
}) {
  const [status, setStatus] = useState<AuthState['status']>('loading')
  const [user, setUser] = useState<User | null>(null)

  const logout = useCallback(() => {
    tokens.clear()
    setUser(null)
  }, [tokens])

  useEffect(() => {
    window.addEventListener(expiredEvent, logout)
    return () => window.removeEventListener(expiredEvent, logout)
  }, [expiredEvent, logout])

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
      const me = await api.me()
      setUser(me)
      return me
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
