import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { useApis } from '../api/ApisProvider'
import { messageOf } from '../api/errors'
import type { Booking, BookingStatus } from '../api/types'
import { Button } from '../ui/Button'
import { formatPrice, formatWhen } from '../ui/format'
import { Reveal } from '../ui/Reveal'
import { useTitle } from '../ui/useTitle'

type Load = { state: 'loading' } | { state: 'ready'; bookings: Booking[] } | { state: 'failed'; message: string }

const STATUS: Record<BookingStatus, { label: string; className: string }> = {
  pending: { label: 'Awaiting payment', className: 'bg-pending/15 text-pending' },
  confirmed: { label: 'Confirmed', className: 'bg-confirmed/15 text-confirmed' },
  failed: { label: 'Payment failed', className: 'bg-failed/15 text-failed' },
  expired: { label: 'Expired', className: 'bg-closed/15 text-closed' },
  cancelled: { label: 'Cancelled', className: 'bg-closed/15 text-closed' },
}

// Mirrors the server's rule so the button only shows when cancelling can work; the server still decides.
const canCancel = (booking: Booking) => booking.status === 'confirmed' && new Date(booking.event.starts_at) > new Date()

export function MyBookingsPage() {
  const { bookings: api } = useApis()
  const [load, setLoad] = useState<Load>({ state: 'loading' })
  useTitle('My bookings')

  useEffect(() => {
    api
      .mine()
      .then((bookings) => setLoad({ state: 'ready', bookings }))
      .catch((e) => setLoad({ state: 'failed', message: messageOf(e) }))
  }, [api])

  const replace = (updated: Booking) =>
    setLoad((current) =>
      current.state === 'ready' ? { ...current, bookings: current.bookings.map((b) => (b.id === updated.id ? updated : b)) } : current,
    )

  const upcoming = load.state === 'ready' ? load.bookings.filter(canCancel).length : 0

  return (
    <>
      <section className="flex flex-wrap items-end justify-between gap-6 bg-ink px-6 pb-12 pt-16 text-paper md:px-10">
        <h1 className="font-display text-[clamp(4rem,12vw,10rem)] leading-[0.85]">
          <span className="block overflow-hidden"><span className="animate-rise block">My bookings</span></span>
        </h1>
        {load.state === 'ready' && load.bookings.length > 0 && (
          <p className="flex items-end gap-3">
            <span className="font-display text-8xl leading-[0.8]">{upcoming}</span>
            <span className="pb-1 text-sm leading-tight">upcoming<br />{upcoming === 1 ? 'booking' : 'bookings'}</span>
          </p>
        )}
      </section>

      <section className="px-6 py-14 md:px-10">
        {load.state === 'loading' && <p role="status" className="py-16 text-center font-display text-3xl text-muted">Loading bookings</p>}
        {load.state === 'failed' && (
          <p role="alert" className="py-16 text-center">{load.message}</p>
        )}
        {load.state === 'ready' && load.bookings.length === 0 && (
          <div className="flex flex-col items-center gap-5 py-16 text-center">
            <p className="font-display text-5xl">No bookings yet</p>
            <p className="text-muted">Find something worth going to.</p>
            <Link to="/" className="inline-flex h-11 items-center rounded-full bg-ink px-6 text-sm font-semibold text-paper hover:bg-ink/85">
              Browse events
            </Link>
          </div>
        )}
        {load.state === 'ready' && load.bookings.length > 0 && (
          <ul aria-label="Bookings" className="mx-auto flex max-w-4xl flex-col gap-6">
            {load.bookings.map((booking, i) => (
              <BookingTicket key={booking.id} booking={booking} delay={Math.min(i, 4) * 80} onChange={replace} />
            ))}
          </ul>
        )}
      </section>
    </>
  )
}

/** One booking drawn as a ticket: the event on the left, a tear-off stub with the details on the right. */
function BookingTicket({ booking, delay, onChange }: { booking: Booking; delay: number; onChange(b: Booking): void }) {
  const { bookings: api } = useApis()
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const status = STATUS[booking.status]
  const faded = booking.status !== 'confirmed' && booking.status !== 'pending'

  const cancel = async () => {
    setBusy(true)
    setError(null)
    try {
      onChange(await api.cancel(booking.id))
      setConfirming(false)
    } catch (e) {
      setError(messageOf(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Reveal as="li" delay={delay} className={`grid overflow-hidden rounded-card border border-line md:grid-cols-[1fr_16rem]`}>
      <div className="flex flex-col gap-4 p-6 md:p-8">
        <span className={`w-fit rounded-full px-3 py-1 text-xs font-semibold ${status.className}`}>{status.label}</span>
        <h2 className={`font-display text-5xl leading-[0.9] ${faded ? 'text-muted' : ''}`}>{booking.event.name}</h2>
        <dl className="text-sm">
          <dt className="sr-only">Venue</dt>
          <dd className="font-semibold">{booking.event.venue}</dd>
          <dt className="sr-only">When</dt>
          <dd className="text-muted">{formatWhen(booking.event.starts_at)}</dd>
        </dl>

        {canCancel(booking) &&
          (confirming ? (
            <div className="flex flex-wrap items-center gap-3 rounded-2xl bg-ink/5 p-4">
              <p className="w-full text-sm">
                Cancel {booking.tickets === 1 ? 'this ticket' : `these ${booking.tickets} tickets`}? The seats go back on sale.
              </p>
              <Button disabled={busy} onClick={cancel}>Yes, cancel</Button>
              <Button tone="light" className="border border-ink/25" disabled={busy} onClick={() => setConfirming(false)}>
                Keep it
              </Button>
            </div>
          ) : (
            <Button tone="light" className="w-fit border border-ink/25" onClick={() => setConfirming(true)}>
              Cancel booking
            </Button>
          ))}
        {error && <p role="alert" className="text-sm text-failed">{error}</p>}
      </div>

      {/* The stub: a dashed tear line and notches where it meets the ticket body. */}
      <div className={`relative grid grid-cols-3 gap-4 border-t-2 border-dashed border-line p-6 ${faded ? 'bg-closed' : 'bg-ink'} text-paper md:grid-cols-1 md:border-l-2 md:border-t-0 md:p-8`}>
        <span aria-hidden className="absolute -left-3 -top-3 size-6 rounded-full bg-paper max-md:hidden" />
        <span aria-hidden className="absolute -bottom-3 -left-3 size-6 rounded-full bg-paper max-md:hidden" />
        <Detail label="Seats">{booking.seats.join(', ')}</Detail>
        <Detail label="Tickets">{booking.tickets === 1 ? '1 ticket' : `${booking.tickets} tickets`}</Detail>
        <Detail label="Total">{formatPrice(booking.total_price)}</Detail>
      </div>
    </Reveal>
  )
}

function Detail({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-widest text-paper/60">{label}</p>
      <p className="font-display text-2xl leading-tight">{children}</p>
    </div>
  )
}
