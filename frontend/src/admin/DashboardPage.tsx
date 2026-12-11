import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { useApis } from '../api/ApisProvider'
import { messageOf } from '../api/errors'
import type { EventSummary } from '../api/types'
import { formatWhen } from '../ui/format'
import { useTitle } from '../ui/useTitle'
import { AdminHeader } from './AdminHeader'

const LOW_SEATS = 10 // "selling fast" at or below this many seats left

type Load = { state: 'loading' } | { state: 'ready'; events: EventSummary[] } | { state: 'failed'; message: string }

export function DashboardPage() {
  const { events: api } = useApis()
  const [load, setLoad] = useState<Load>({ state: 'loading' })
  useTitle('Dashboard')

  useEffect(() => {
    api
      .upcoming()
      .then((events) => setLoad({ state: 'ready', events }))
      .catch((e) => setLoad({ state: 'failed', message: messageOf(e) }))
  }, [api])

  return (
    <>
      <AdminHeader
        title="Dashboard"
        description="How upcoming events are selling."
        actions={
          <Link to="/admin/events?new=1" className="inline-flex h-10 items-center rounded-xl bg-ink px-4 text-sm font-semibold text-paper hover:bg-ink/85">
            New event
          </Link>
        }
      />
      <div className="flex flex-col gap-6 px-6 py-8 md:px-10">
        {load.state === 'loading' && <p role="status" className="text-muted">Loading</p>}
        {load.state === 'failed' && <p role="alert" className="rounded-xl bg-failed/10 px-4 py-3 text-sm text-failed">{load.message}</p>}
        {load.state === 'ready' && <Overview events={load.events} />}
      </div>
    </>
  )
}

function Overview({ events }: { events: EventSummary[] }) {
  const byDate = [...events].sort((a, b) => a.starts_at.localeCompare(b.starts_at))
  const next = byDate[0]
  const seatsLeft = events.reduce((sum, e) => sum + e.seats_available, 0)
  const soldOut = events.filter((e) => e.seats_available === 0).length
  const sellingFast = events.filter((e) => e.seats_available <= LOW_SEATS).sort((a, b) => a.seats_available - b.seats_available)

  return (
    <>
      <dl className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Upcoming events">{events.length}</Stat>
        <Stat label="Seats left">{seatsLeft.toLocaleString('en-IN')}</Stat>
        <Stat label="Sold out">{soldOut}</Stat>
        <Stat label="Next event" accent>
          {next ? (
            <>
              <span className="line-clamp-2 block text-xl leading-tight">{next.name}</span>
              <span className="block text-sm font-normal text-ink/70">{formatWhen(next.starts_at)}</span>
            </>
          ) : (
            '—'
          )}
        </Stat>
      </dl>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Selling fast" note={`${LOW_SEATS} seats or fewer`}>
          {sellingFast.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted">Every event has plenty of seats.</p>
          ) : (
            <ul aria-label="Selling fast" className="divide-y divide-line">
              {sellingFast.map((event) => (
                <li key={event.id} className="flex items-center justify-between gap-4 py-3">
                  <div className="min-w-0">
                    <Link to="/admin/events" className="block truncate font-semibold hover:underline">{event.name}</Link>
                    <p className="text-xs text-muted">{formatWhen(event.starts_at)}</p>
                  </div>
                  {event.seats_available === 0 ? (
                    <span className="rounded-md bg-failed/10 px-2 py-0.5 text-xs font-semibold text-failed">Sold out</span>
                  ) : (
                    <span className="rounded-md bg-pending/10 px-2 py-0.5 text-xs font-semibold text-pending">{event.seats_available} left</span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Coming up" note="Next five events">
          {byDate.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted">No upcoming events.</p>
          ) : (
            <ol className="divide-y divide-line">
              {byDate.slice(0, 5).map((event) => (
                <li key={event.id} className="flex items-center justify-between gap-4 py-3">
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{event.name}</p>
                    <p className="text-xs text-muted">{event.venue}</p>
                  </div>
                  <p className="shrink-0 text-right text-sm">
                    {formatWhen(event.starts_at)}
                    <span className="block text-xs text-muted">{event.seats_available} seats left</span>
                  </p>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>
    </>
  )
}

function Stat({ label, accent = false, children }: { label: string; accent?: boolean; children: ReactNode }) {
  return (
    <div className={`rounded-2xl border p-5 ${accent ? 'border-lavender bg-lavender' : 'border-line bg-paper'}`}>
      <dt className={`text-sm ${accent ? 'text-ink/70' : 'text-muted'}`}>{label}</dt>
      <dd className="mt-2 text-3xl font-bold tracking-tight">{children}</dd>
    </div>
  )
}

function Card({ title, note, children }: { title: string; note: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-paper p-5">
      <div className="mb-2 flex items-baseline justify-between gap-4">
        <h2 className="font-bold">{title}</h2>
        <p className="text-xs text-muted">{note}</p>
      </div>
      {children}
    </section>
  )
}
