import { NavLink, Outlet } from 'react-router'
import { useAuth } from '../auth/AuthProvider'
import { Wordmark } from './Wordmark'

const icons = {
  dashboard: 'M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z',
  events: 'M3 7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-2a2 2 0 0 0 0-4zM15 5v12',
}

function Icon({ path }: { path: string }) {
  return (
    <svg aria-hidden viewBox="0 0 24 24" className="size-5 fill-none stroke-current" strokeWidth={1.8} strokeLinejoin="round">
      <path d={path} />
    </svg>
  )
}

const navLink = ({ isActive }: { isActive: boolean }) =>
  `flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors ${
    isActive ? 'bg-paper/10 text-paper' : 'text-paper/60 hover:bg-paper/5 hover:text-paper'
  }`

/** Console frame: a dark sidebar (a top bar on phones) beside a light work area. */
export function AdminLayout() {
  const { user, logout } = useAuth()
  return (
    <div className="min-h-dvh bg-canvas text-ink lg:grid lg:grid-cols-[15rem_1fr]">
      <a href="#admin-content" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-lavender focus:px-4 focus:py-2">
        Skip to content
      </a>
      <aside className="flex flex-wrap items-center gap-x-6 gap-y-3 bg-sidebar px-5 py-4 text-paper lg:sticky lg:top-0 lg:h-dvh lg:flex-col lg:flex-nowrap lg:items-stretch lg:py-6">
        <Wordmark tone="light" />
        <nav aria-label="Admin" className="flex gap-1 lg:mt-8 lg:flex-col">
          <NavLink to="/admin" end className={navLink}><Icon path={icons.dashboard} />Dashboard</NavLink>
          <NavLink to="/admin/events" className={navLink}><Icon path={icons.events} />Events</NavLink>
        </nav>
        <div className="ml-auto flex items-center gap-4 text-sm lg:ml-0 lg:mt-auto lg:flex-col lg:items-stretch lg:gap-2">
          <p className="hidden truncate text-paper/50 lg:block" title={user?.email}>{user?.email}</p>
          <a href="/" target="_blank" rel="noreferrer" className="text-paper/60 hover:text-paper">View site ↗</a>
          <button onClick={logout} className="rounded-xl text-left text-paper/60 hover:text-paper lg:border lg:border-paper/15 lg:px-3 lg:py-2">
            Log out
          </button>
        </div>
      </aside>
      <main id="admin-content" tabIndex={-1} className="min-w-0 outline-none">
        <Outlet />
      </main>
    </div>
  )
}
