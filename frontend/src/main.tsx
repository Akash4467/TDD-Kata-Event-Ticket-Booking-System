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
import { AuthProvider, SESSION_EXPIRED } from './auth/AuthProvider'
import './index.css'

// Composition root: the one place that builds the concrete API objects.
const tokens = new TokenStore()
const http = new HttpClient(tokens, undefined, () => window.dispatchEvent(new Event(SESSION_EXPIRED)))

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AuthProvider api={new AuthApi(http)} tokens={tokens}>
      <ApisProvider apis={{ events: new EventsApi(http), bookings: new BookingsApi(http) }}>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </ApisProvider>
    </AuthProvider>
  </StrictMode>,
)
