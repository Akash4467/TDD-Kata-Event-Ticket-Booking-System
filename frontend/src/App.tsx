import type { ReactNode } from 'react'
import { Navigate, NavLink, Outlet, Route, Routes, useLocation } from 'react-router'
import { useAuth } from './auth/AuthProvider'
import { AdminApp, type AdminServices } from './admin/AdminApp'
import { EventPage } from './bookings/EventPage'
import { MyBookingsPage } from './bookings/MyBookingsPage'
import { EventsPage } from './events/EventsPage'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'

/** The public site, plus the admin console under /admin with its own session (`admin`). */
export function AppRoutes({ admin }: { admin: AdminServices }) {
  return (
    <Routes>
      <Route path="/admin/*" element={<AdminApp services={admin} />} />
      <Route path="/login" element={<SignedOutOnly><LoginPage admin={admin} /></SignedOutOnly>} />
      <Route path="/register" element={<SignedOutOnly><RegisterPage /></SignedOutOnly>} />
      <Route element={<RequireAuth><AppShell /></RequireAuth>}>
        <Route index element={<EventsPage />} />
        <Route path="events/:eventId" element={<EventPage />} />
        <Route path="bookings" element={<MyBookingsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function Loading() {
  return (
    <p role="status" className="grid min-h-dvh place-items-center font-display text-3xl">
      Loading
    </p>
  )
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { status, user } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <Loading />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return children
}

function SignedOutOnly({ children }: { children: ReactNode }) {
  const { status, user } = useAuth()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/'
  if (status === 'loading') return <Loading />
  // Signing in re-renders this guard first, so it must also honour where the visitor was going.
  // An admin is mid hand-off to the console: the log in page moves them on itself.
  return user && user.role !== 'admin' ? <Navigate to={from} replace /> : children
}

const navLink = ({ isActive }: { isActive: boolean }) =>
  `font-display text-lg tracking-wide transition-opacity sm:text-xl ${isActive ? 'opacity-100' : 'opacity-60 hover:opacity-100'}`

function AppShell() {
  const { logout } = useAuth()
  return (
    <div className="min-h-dvh">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-full focus:bg-lavender focus:px-5 focus:py-2 focus:text-ink"
      >
        Skip to content
      </a>
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 bg-ink px-6 py-4 text-paper md:px-10">
        <NavLink to="/" className="font-display text-2xl tracking-wide">
          Tickets
        </NavLink>
        <nav aria-label="Main" className="flex flex-wrap items-center gap-x-4 gap-y-1 sm:gap-x-5">
          <NavLink to="/" end className={navLink}>Events</NavLink>
          <NavLink to="/bookings" className={navLink}>My bookings</NavLink>
          <button onClick={logout} className="font-display text-lg tracking-wide opacity-60 hover:opacity-100 sm:text-xl">
            Log out
          </button>
        </nav>
      </header>
      <main id="content" tabIndex={-1} className="outline-none">
        <Outlet />
      </main>
    </div>
  )
}
