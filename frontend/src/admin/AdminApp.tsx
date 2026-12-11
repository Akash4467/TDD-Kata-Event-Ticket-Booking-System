import type { ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router'
import type { AuthApi } from '../api/AuthApi'
import { ApisProvider, type Apis } from '../api/ApisProvider'
import type { TokenStore } from '../api/TokenStore'
import { ADMIN_SESSION_EXPIRED, AuthProvider, useAuth } from '../auth/AuthProvider'
import { AdminEventsPage } from './AdminEventsPage'
import { AdminLayout } from './AdminLayout'
import { DashboardPage } from './DashboardPage'

/** The console's own session and API objects, separate from the public site's (built in main.tsx). */
export interface AdminServices {
  auth: AuthApi
  tokens: TokenStore
  apis: Apis
}

/** The admin console, mounted at /admin/*: its own session, layout and pages. Sign-in is the shared /login. */
export function AdminApp({ services }: { services: AdminServices }) {
  return (
    <AuthProvider api={services.auth} tokens={services.tokens} expiredEvent={ADMIN_SESSION_EXPIRED}>
      <ApisProvider apis={services.apis}>
        <Routes>
          <Route path="login" element={<Navigate to="/login" replace />} />
          <Route element={<RequireAdmin><AdminLayout /></RequireAdmin>}>
            <Route index element={<DashboardPage />} />
            <Route path="events" element={<AdminEventsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/admin" replace />} />
        </Routes>
      </ApisProvider>
    </AuthProvider>
  )
}

function RequireAdmin({ children }: { children: ReactNode }) {
  const { status, user } = useAuth()
  if (status === 'loading')
    return <p role="status" className="grid min-h-dvh place-items-center bg-canvas text-muted">Loading</p>
  return user?.role === 'admin' ? children : <Navigate to="/login" replace />
}
