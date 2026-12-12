import { useEffect, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router'
import { useApis } from '../api/ApisProvider'
import { messageOf } from '../api/errors'
import type { EventInput, EventSummary, NewEventInput } from '../api/types'
import { Button } from '../ui/Button'
import { formatPrice, formatWhen } from '../ui/format'
import { TextField } from '../ui/TextField'
import { useTitle } from '../ui/useTitle'
import { AdminHeader } from './AdminHeader'
import { EventForm } from './EventForm'
import { Panel } from './Panel'

type Load = { state: 'loading' } | { state: 'ready'; events: EventSummary[] } | { state: 'failed'; message: string }
type Open =
  | { kind: 'none' }
  | { kind: 'new' }
  | { kind: 'edit'; event: EventSummary }
  | { kind: 'seats'; event: EventSummary }
  | { kind: 'delete'; event: EventSummary }

const byDate = (a: EventSummary, b: EventSummary) => a.starts_at.localeCompare(b.starts_at)
const matches = (event: EventSummary, query: string) =>
  [event.name, event.code, event.venue].some((text) => text.toLowerCase().includes(query.trim().toLowerCase()))

// shortcut: lists upcoming events only (the API has no "all events" call), so past events are not editable here.
export function AdminEventsPage() {
  const { events: api } = useApis()
  const [params, setParams] = useSearchParams()
  const [load, setLoad] = useState<Load>({ state: 'loading' })
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState<Open>(params.get('new') ? { kind: 'new' } : { kind: 'none' })
  useTitle('Events')

  useEffect(() => {
    api
      .upcoming()
      .then((events) => setLoad({ state: 'ready', events: [...events].sort(byDate) }))
      .catch((e) => setLoad({ state: 'failed', message: messageOf(e) }))
  }, [api])

  const close = () => {
    setOpen({ kind: 'none' })
    if (params.has('new')) setParams({}, { replace: true }) // so a reload does not reopen the form
  }
  const upsert = (saved: EventSummary) =>
    setLoad((current) =>
      current.state === 'ready' ? { ...current, events: [...current.events.filter((e) => e.id !== saved.id), saved].sort(byDate) } : current,
    )
  const drop = (id: string) =>
    setLoad((current) => (current.state === 'ready' ? { ...current, events: current.events.filter((e) => e.id !== id) } : current))

  const save = async (input: EventInput | NewEventInput) => {
    upsert(open.kind === 'edit' ? await api.update(open.event.id, input) : await api.create(input as NewEventInput))
    close()
  }

  const events = load.state === 'ready' ? load.events : []
  const shown = events.filter((event) => matches(event, query))

  return (
    <>
      <AdminHeader
        title="Events"
        description={load.state === 'ready' ? `${events.length} upcoming` : undefined}
        actions={<Button className="h-10 rounded-xl" onClick={() => setOpen({ kind: 'new' })}>New event</Button>}
      />
      <div className="px-6 py-8 md:px-10">
        <div className="overflow-hidden rounded-2xl border border-line bg-paper">
          <div className="border-b border-line p-4">
            <input
              type="search"
              aria-label="Filter events"
              placeholder="Filter by name, code or venue"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="h-10 w-full max-w-sm rounded-xl border border-line bg-canvas px-4 text-sm outline-none focus:border-ink/40 focus:bg-paper"
            />
          </div>

          {load.state === 'loading' && <p role="status" className="p-8 text-center text-sm text-muted">Loading events</p>}
          {load.state === 'failed' && <p role="alert" className="p-8 text-center text-sm text-failed">{load.message}</p>}
          {load.state === 'ready' && shown.length === 0 && (
            <p className="p-8 text-center text-sm text-muted">{events.length ? 'No events match that filter.' : 'No upcoming events yet.'}</p>
          )}
          {shown.length > 0 && (
            <div role="region" aria-label="Events table" tabIndex={0} className="relative overflow-x-auto focus-visible:outline-2 focus-visible:outline-ink">
              {/* relative: the sr-only header text is absolutely positioned and would otherwise escape
                  this scroll box and widen the whole page on phones. */}
              <table className="w-full min-w-[46rem] text-left text-sm">
                <thead className="bg-canvas text-xs uppercase tracking-wider text-muted">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">Event</th>
                    <th scope="col" className="px-4 py-3 font-semibold">Date</th>
                    <th scope="col" className="px-4 py-3 text-right font-semibold">Price</th>
                    <th scope="col" className="px-4 py-3 text-right font-semibold">Seats left</th>
                    <th scope="col" className="px-4 py-3"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {shown.map((event) => (
                    <tr key={event.id} className="hover:bg-canvas/60">
                      <td className="px-4 py-3">
                        <p className="font-semibold">{event.name}</p>
                        <p className="text-xs text-muted">
                          <span className="mr-2 rounded bg-canvas px-1.5 py-0.5 font-mono text-[0.7rem] text-ink">{event.code}</span>
                          {event.venue}
                        </p>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">{formatWhen(event.starts_at)}</td>
                      <td className="px-4 py-3 text-right">{formatPrice(event.ticket_price)}</td>
                      <td className="px-4 py-3 text-right">
                        <span className={event.seats_available === 0 ? 'font-semibold text-failed' : event.seats_available <= 10 ? 'font-semibold text-pending' : ''}>
                          {event.seats_available}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex justify-end gap-1">
                          <RowAction label={`Edit ${event.name}`} onClick={() => setOpen({ kind: 'edit', event })}>Edit</RowAction>
                          <RowAction label={`Add seats to ${event.name}`} onClick={() => setOpen({ kind: 'seats', event })}>Add seats</RowAction>
                          <RowAction label={`Delete ${event.name}`} danger onClick={() => setOpen({ kind: 'delete', event })}>Delete</RowAction>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {(open.kind === 'new' || open.kind === 'edit') && (
        <Panel variant="drawer" title={open.kind === 'new' ? 'New event' : `Edit ${open.event.name}`} onClose={close}>
          <EventForm key={open.kind === 'edit' ? open.event.id : 'new'} event={open.kind === 'edit' ? open.event : undefined} onSave={save} onCancel={close} />
        </Panel>
      )}
      {open.kind === 'seats' && <AddSeatsDialog event={open.event} onDone={(e) => { upsert(e); close() }} onClose={close} />}
      {open.kind === 'delete' && <DeleteDialog event={open.event} onDone={() => { drop(open.event.id); close() }} onClose={close} />}
    </>
  )
}

function RowAction({ label, danger = false, onClick, children }: { label: string; danger?: boolean; onClick(): void; children: string }) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      className={`rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors ${danger ? 'text-failed hover:bg-failed/10' : 'text-ink/70 hover:bg-canvas hover:text-ink'}`}
    >
      {children}
    </button>
  )
}

function AddSeatsDialog({ event, onDone, onClose }: { event: EventSummary; onDone(e: EventSummary): void; onClose(): void }) {
  const { events: api } = useApis()
  const [seats, setSeats] = useState('')
  const [invalid, setInvalid] = useState<string>()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const n = Number(seats)
    if (!(Number.isInteger(n) && n >= 1 && n <= 5000)) return setInvalid('Enter between 1 and 5000 seats')
    setInvalid(undefined)
    setBusy(true)
    try {
      onDone(await api.addSeats(event.id, n))
    } catch (err) {
      setError(messageOf(err))
      setBusy(false)
    }
  }

  return (
    <Panel title={`Add seats to ${event.name}`} onClose={onClose}>
      <form noValidate onSubmit={submit} className="flex flex-col gap-4">
        <p className="text-sm text-muted">{event.seats_available} seats left now. New seats continue the row labels after the last one, 10 to a row.</p>
        <TextField label="Seats to add" type="number" min={1} max={5000} inputMode="numeric" value={seats} error={invalid} onChange={(e) => setSeats(e.target.value)} />
        {error && <p role="alert" className="text-sm text-failed">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button type="button" tone="light" className="rounded-xl border border-line" onClick={onClose}>Cancel</Button>
          <Button type="submit" className="rounded-xl" disabled={busy}>Add</Button>
        </div>
      </form>
    </Panel>
  )
}

function DeleteDialog({ event, onDone, onClose }: { event: EventSummary; onDone(): void; onClose(): void }) {
  const { events: api } = useApis()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const confirm = async () => {
    setBusy(true)
    try {
      await api.remove(event.id)
      onDone()
    } catch (err) {
      setError(messageOf(err))
      setBusy(false)
    }
  }

  return (
    <Panel title={`Delete ${event.name}?`} onClose={onClose}>
      <p className="text-sm">All bookings for it are cancelled and its seats removed. Customers keep a record in their bookings. This cannot be undone.</p>
      {error && <p role="alert" className="mt-3 text-sm text-failed">{error}</p>}
      <div className="mt-6 flex justify-end gap-2">
        <Button type="button" tone="light" data-autofocus className="rounded-xl border border-line" onClick={onClose}>Keep it</Button>
        <Button type="button" tone="danger" className="rounded-xl" disabled={busy} onClick={confirm}>Yes, delete</Button>
      </div>
    </Panel>
  )
}
