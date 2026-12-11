import type { ReactNode } from 'react'
import { Navigate, NavLink, Outlet, Route, Routes, useLocation } from 'react-router'
import { useAuth } from './auth/AuthProvider'
import { EventPage } from './bookings/EventPage'
import { MyBookingsPage } from './bookings/MyBookingsPage'
import { EventsPage } from './events/EventsPage'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<SignedOutOnly><LoginPage /></SignedOutOnly>} />
      <Route path="/register" element={<SignedOutOnly><RegisterPage /></SignedOutOnly>} />
      <Route element={<RequireAuth><AppShell /></RequireAuth>}>
        <Route index element={<EventsPage />} />
        <Route path="events/:eventId" element={<EventPage />} />
        <Route path="bookings" element={<MyBookingsPage />} />
        <Route path="admin" element={<RequireAdmin><Placeholder title="Manage events" /></RequireAdmin>} />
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

function RequireAdmin({ children }: { children: ReactNode }) {
  return useAuth().user?.role === 'admin' ? children : <Navigate to="/" replace />
}

function SignedOutOnly({ children }: { children: ReactNode }) {
  const { status, user } = useAuth()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/'
  if (status === 'loading') return <Loading />
  // Signing in re-renders this guard first, so it must also honour where the visitor was going.
  return user ? <Navigate to={from} replace /> : children
}

const navLink = ({ isActive }: { isActive: boolean }) =>
  `font-display text-xl tracking-wide transition-opacity ${isActive ? 'opacity-100' : 'opacity-60 hover:opacity-100'}`

function AppShell() {
  const { user, logout } = useAuth()
  return (
    <div className="min-h-dvh">
      <header className="flex items-center justify-between gap-6 bg-ink px-6 py-4 text-paper md:px-10">
        <NavLink to="/" className="font-display text-2xl tracking-wide">
          Tickets
        </NavLink>
        <nav aria-label="Main" className="flex items-center gap-5">
          <NavLink to="/" end className={navLink}>Events</NavLink>
          <NavLink to="/bookings" className={navLink}>My bookings</NavLink>
          {user?.role === 'admin' && <NavLink to="/admin" className={navLink}>Admin</NavLink>}
          <button onClick={logout} className="font-display text-xl tracking-wide opacity-60 hover:opacity-100">
            Log out
          </button>
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  )
}

// shortcut: stand-in page, replaced in chunk 12.
function Placeholder({ title }: { title: string }) {
  return <h1 className="px-6 py-16 font-display text-7xl md:px-10">{title}</h1>
}
