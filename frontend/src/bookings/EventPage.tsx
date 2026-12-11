import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { useApis } from '../api/ApisProvider'
import { messageOf } from '../api/errors'
import type { Booking, EventDetail, PaymentOutcome } from '../api/types'
import { photoFor } from '../events/photos'
import { Button } from '../ui/Button'
import { formatPrice, formatWhen } from '../ui/format'
import { Reveal } from '../ui/Reveal'
import { useTitle } from '../ui/useTitle'
import { SeatMap } from './SeatMap'
import { asClock, useSecondsLeft } from './useSecondsLeft'

type Load = { state: 'loading' } | { state: 'ready'; event: EventDetail } | { state: 'failed'; message: string }

/** Where the person is in booking: choosing seats, holding them while paying, or done. */
type Step = { kind: 'choose' } | { kind: 'held'; booking: Booking } | { kind: 'confirmed'; booking: Booking } | { kind: 'declined' }

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

export function EventPage() {
  const { eventId = '' } = useParams()
  const { events, bookings } = useApis()
  const [load, setLoad] = useState<Load>({ state: 'loading' })
  const [step, setStep] = useState<Step>({ kind: 'choose' })
  const [count, setCount] = useState(1)
  const [picked, setPicked] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(
    () =>
      events
        .get(eventId)
        .then((event) => setLoad({ state: 'ready', event }))
        .catch((e) => setLoad({ state: 'failed', message: messageOf(e) })),
    [events, eventId],
  )
  useEffect(() => {
    reload()
  }, [reload])
  useTitle(load.state === 'ready' ? load.event.name : undefined)

  if (load.state === 'loading') return <p role="status" className="px-6 py-24 text-center font-display text-3xl text-muted">Loading event</p>
  if (load.state === 'failed')
    return (
      <div role="alert" className="flex flex-col items-center gap-4 px-6 py-24 text-center">
        <p className="font-display text-4xl">{load.message}</p>
        <Link to="/" className="underline">Back to events</Link>
      </div>
    )

  const event = load.event
  const started = new Date(event.starts_at) <= new Date()
  const soldOut = event.seats_available === 0

  const changeCount = (next: number) => {
    setCount(next)
    setPicked((current) => current.slice(0, next))
  }
  const toggleSeat = (seatId: string) =>
    setPicked((current) =>
      current.includes(seatId) ? current.filter((id) => id !== seatId) : current.length < count ? [...current, seatId] : current,
    )
  const hold = async () => {
    setBusy(true)
    setError(null)
    try {
      setStep({ kind: 'held', booking: await bookings.hold(event.id, count, picked.length ? picked : undefined) })
    } catch (e) {
      setError(messageOf(e))
      setPicked([])
      reload() // the seat map is stale: show who took what
    } finally {
      setBusy(false)
    }
  }
  const pay = async (booking: Booking, outcome: PaymentOutcome) => {
    setBusy(true)
    setError(null)
    try {
      const paid = await bookings.pay(booking.id, outcome)
      setStep(paid.status === 'confirmed' ? { kind: 'confirmed', booking: paid } : { kind: 'declined' })
    } catch (e) {
      setError(messageOf(e))
    } finally {
      setBusy(false)
    }
  }
  const startAgain = () => {
    setStep({ kind: 'choose' })
    setPicked([])
    setError(null)
    reload()
  }

  return (
    <>
      <section className="relative isolate overflow-hidden bg-ink text-paper">
        <img src={photoFor(event, 1600)} alt="" className="absolute inset-0 -z-10 size-full object-cover opacity-45" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-t from-ink via-ink/40 to-transparent" />
        <div className="flex min-h-[60dvh] flex-col justify-end gap-6 px-6 pb-12 pt-24 md:px-10">
          <Link to="/" className="w-fit rounded-full border border-paper/50 px-4 py-1.5 text-sm hover:border-paper">
            ← All events
          </Link>
          <h1 className="max-w-[14ch] font-display text-[clamp(3.5rem,10vw,9rem)] leading-[0.85]">
            <span className="block overflow-hidden"><span className="animate-rise block">{event.name}</span></span>
          </h1>
          <dl className="flex flex-wrap items-end gap-x-10 gap-y-4">
            <Fact label="Venue">{event.venue}</Fact>
            <Fact label="When">{formatWhen(event.starts_at)}</Fact>
            <Fact label="Per ticket">{formatPrice(event.ticket_price)}</Fact>
            <Fact label="Availability">{soldOut ? 'No seats left' : `${event.seats_available} seats left`}</Fact>
          </dl>
        </div>
      </section>

      <section className="grid gap-10 px-6 py-14 md:px-10 lg:grid-cols-[1fr_24rem] lg:items-start">
        <Reveal className="min-w-0">
          <h2 className="mb-2 font-display text-5xl">Pick your seats</h2>
          <p className="mb-10 text-muted">
            {step.kind === 'choose'
              ? 'Tap seats to choose them, or skip this and we pick the best free seats for you.'
              : step.kind === 'held'
                ? 'Your seats are held for you while you pay.'
                : step.kind === 'confirmed'
                  ? 'These seats are yours. See you there.'
                  : 'Your seats went back on sale.'}
          </p>
          <SeatMap seats={event.seats} picked={picked} onToggle={toggleSeat} disabled={step.kind !== 'choose' || started} />
        </Reveal>

        <aside className="min-w-0 lg:sticky lg:top-6">
          <Reveal delay={120} className="rounded-card bg-ink p-7 text-paper md:p-8">
            {step.kind === 'choose' && (
              <ChoosePanel
                {...{ count, picked: picked.length, started, soldOut, busy, error, price: event.ticket_price }}
                max={event.seats_available}
                onCount={changeCount}
                onClear={() => setPicked([])}
                onHold={hold}
              />
            )}
            {step.kind === 'held' && (
              <HoldPanel booking={step.booking} busy={busy} error={error} onPay={(outcome) => pay(step.booking, outcome)} onStartAgain={startAgain} />
            )}
            {step.kind === 'confirmed' && <ConfirmedPanel booking={step.booking} />}
            {step.kind === 'declined' && (
              <div className="flex flex-col gap-5">
                <p role="alert" className="font-display text-4xl leading-none">
                  Payment declined.
                  <span className="mt-2 block font-sans text-base text-paper/70">Your seats were released. Nothing was charged.</span>
                </p>
                <Button tone="light" onClick={startAgain}>Choose seats again</Button>
              </div>
            )}
          </Reveal>
        </aside>
      </section>
    </>
  )
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-widest text-paper/60">{label}</dt>
      <dd className="font-display text-2xl md:text-3xl">{children}</dd>
    </div>
  )
}

function ChoosePanel({
  count,
  max,
  picked,
  price,
  started,
  soldOut,
  busy,
  error,
  onCount,
  onClear,
  onHold,
}: {
  count: number
  max: number
  picked: number
  price: string
  started: boolean
  soldOut: boolean
  busy: boolean
  error: string | null
  onCount(n: number): void
  onClear(): void
  onHold(): void
}) {
  if (started || soldOut)
    return (
      <p className="font-display text-4xl leading-none">
        {started ? 'This event has already started' : 'Sold out'}
        <span className="mt-2 block font-sans text-base text-paper/70">Booking is closed for this event.</span>
      </p>
    )

  const missing = picked > 0 ? count - picked : 0
  return (
    <div className="flex flex-col gap-6">
      <div>
        <p className="text-xs uppercase tracking-widest text-paper/60">Tickets</p>
        <div className="mt-2 flex items-center justify-between">
          <button
            type="button"
            aria-label="Fewer tickets"
            disabled={count <= 1}
            onClick={() => onCount(count - 1)}
            className="grid size-12 place-items-center rounded-full border border-paper/40 text-2xl hover:border-paper disabled:opacity-30"
          >
            −
          </button>
          <p data-testid="ticket-count" aria-live="polite" className="font-display text-7xl leading-none">
            {count}
          </p>
          <button
            type="button"
            aria-label="More tickets"
            disabled={count >= max}
            onClick={() => onCount(count + 1)}
            className="grid size-12 place-items-center rounded-full border border-paper/40 text-2xl hover:border-paper disabled:opacity-30"
          >
            +
          </button>
        </div>
      </div>

      <p className="text-sm text-paper/70">
        {missing > 0 ? (
          <>
            Pick {plural(missing, 'more seat')}, or{' '}
            <button type="button" onClick={onClear} className="underline hover:text-paper">clear your picks</button> to let us choose.
          </>
        ) : picked > 0 ? (
          <>
            All {plural(count, 'seat')} picked.{' '}
            <button type="button" onClick={onClear} className="underline hover:text-paper">Clear</button>
          </>
        ) : (
          'We will pick the best free seats together.'
        )}
      </p>

      {error && <p role="alert" className="rounded-2xl bg-failed/20 px-4 py-3 text-sm">{error}</p>}

      <Button tone="light" className="h-14 text-base" disabled={busy || missing > 0} onClick={onHold}>
        Hold {plural(count, 'seat')} · {formatPrice(String(Number(price) * count))}
      </Button>
      <p className="text-center text-xs text-paper/60">Seats are held for 5 minutes while you pay.</p>
    </div>
  )
}

function HoldPanel({
  booking,
  busy,
  error,
  onPay,
  onStartAgain,
}: {
  booking: Booking
  busy: boolean
  error: string | null
  onPay(outcome: PaymentOutcome): void
  onStartAgain(): void
}) {
  const secondsLeft = useSecondsLeft(booking.hold_expires_at)
  const expired = secondsLeft === 0

  return (
    <section aria-label="Your hold" className="flex flex-col gap-6">
      {expired ? (
        <div>
          <p className="font-display text-4xl leading-none">Your hold has expired</p>
          <p className="mt-2 text-sm text-paper/70">The seats went back on sale. Nothing was charged.</p>
        </div>
      ) : (
        <div className="flex items-end justify-between gap-4">
          <p className="text-sm text-paper/70">
            Seats held for
            <span role="timer" className={`block font-display text-7xl leading-none ${secondsLeft <= 60 ? 'text-lavender' : 'text-paper'}`}>
              {asClock(secondsLeft)}
            </span>
          </p>
          <span className="mb-2 rounded-full border border-paper/40 px-3 py-1 text-xs">Pending</span>
        </div>
      )}

      <dl className="grid grid-cols-2 gap-4 border-y border-paper/20 py-5 text-sm">
        <div>
          <dt className="text-paper/60">Seats</dt>
          <dd className="font-display text-2xl">{booking.seats.join(', ')}</dd>
        </div>
        <div className="text-right">
          <dt className="text-paper/60">Total</dt>
          <dd className="font-display text-2xl">{formatPrice(booking.total_price)}</dd>
        </div>
      </dl>

      {error && <p role="alert" className="rounded-2xl bg-failed/20 px-4 py-3 text-sm">{error}</p>}

      {expired ? (
        <Button tone="light" onClick={onStartAgain}>Choose seats again</Button>
      ) : (
        <>
          <Button tone="light" className="h-14 text-base" disabled={busy} onClick={() => onPay('success')}>
            Pay {formatPrice(booking.total_price)}
          </Button>
          <button type="button" disabled={busy} onClick={() => onPay('declined')} className="text-sm text-paper/70 underline hover:text-paper">
            Simulate a declined card
          </button>
          <p className="text-center text-xs text-paper/50">Demo payment: no card details needed.</p>
        </>
      )}
    </section>
  )
}

function ConfirmedPanel({ booking }: { booking: Booking }) {
  return (
    <div className="flex flex-col gap-6">
      <span className="w-fit rounded-full bg-lavender px-3 py-1 text-xs font-semibold text-ink">Confirmed</span>
      <h2 className="font-display text-6xl leading-[0.9]">You're going</h2>
      <dl className="grid grid-cols-2 gap-4 border-y border-paper/20 py-5 text-sm">
        <div>
          <dt className="text-paper/60">Seats</dt>
          <dd className="font-display text-2xl">{booking.seats.join(', ')}</dd>
        </div>
        <div className="text-right">
          <dt className="text-paper/60">Paid</dt>
          <dd className="font-display text-2xl">{formatPrice(booking.total_price)}</dd>
        </div>
      </dl>
      <Link
        to="/bookings"
        className="inline-flex h-12 items-center justify-center rounded-full bg-paper px-6 text-sm font-semibold text-ink hover:bg-paper/85"
      >
        See my bookings
      </Link>
    </div>
  )
}
