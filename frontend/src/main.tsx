import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { ApisProvider } from './api/ApisProvider'
import { AuthApi } from './api/AuthApi'
import { BookingsApi } from './api/BookingsApi'
import { EventsApi } from './api/EventsApi'
import { HttpClient } from './api/HttpClient'
import { TokenStore } from './api/TokenStore'
import { AppRoutes } from './App'
import { ADMIN_SESSION_EXPIRED, AuthProvider, SESSION_EXPIRED } from './auth/AuthProvider'
import type { AdminServices } from './admin/AdminApp'
import './index.css'

// Composition root: the one place that builds the concrete API objects.
const tokens = new TokenStore()
const http = new HttpClient(tokens, undefined, () => window.dispatchEvent(new Event(SESSION_EXPIRED)))

// The admin console keeps its own token, so its session never mixes with a customer's.
const adminTokens = new TokenStore('tickets.admin-token')
const adminHttp = new HttpClient(adminTokens, undefined, () => window.dispatchEvent(new Event(ADMIN_SESSION_EXPIRED)))
const admin: AdminServices = {
  auth: new AuthApi(adminHttp),
  tokens: adminTokens,
  apis: { events: new EventsApi(adminHttp), bookings: new BookingsApi(adminHttp) },
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AuthProvider api={new AuthApi(http)} tokens={tokens}>
      <ApisProvider apis={{ events: new EventsApi(http), bookings: new BookingsApi(http) }}>
        <BrowserRouter>
          <AppRoutes admin={admin} />
        </BrowserRouter>
      </ApisProvider>
    </AuthProvider>
  </StrictMode>,
)
