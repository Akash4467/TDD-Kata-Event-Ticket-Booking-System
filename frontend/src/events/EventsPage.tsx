import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useApis } from '../api/ApisProvider'
import { messageOf } from '../api/errors'
import { CATEGORIES, type Category, type EventFilters, type EventSummary } from '../api/types'
import { Button } from '../ui/Button'
import { formatPrice, formatWhen } from '../ui/format'
import { Reveal } from '../ui/Reveal'
import { TextField } from '../ui/TextField'
import { useTitle } from '../ui/useTitle'
import { photoFor, SEATS_PHOTO, unsplash } from './photos'

const TicketScene = lazy(() => import('../ui/TicketScene'))

const CATEGORY_LABELS: Record<Category, string> = {
  concert: 'Concerts',
  conference: 'Conferences',
  sports: 'Sports',
  theatre: 'Theatre',
}

const hasFilters = (f: EventFilters) => Object.values(f).some((value) => value?.trim())

type Load = { state: 'loading' } | { state: 'ready'; events: EventSummary[] } | { state: 'failed'; message: string }

export function EventsPage() {
  const { events: api } = useApis()
  const [draft, setDraft] = useState<EventFilters>({})
  const [applied, setApplied] = useState<EventFilters>({})
  const [attempt, setAttempt] = useState(0)
  const [load, setLoad] = useState<Load>({ state: 'loading' })
  useTitle('Upcoming events')

  useEffect(() => {
    let current = true
    setLoad({ state: 'loading' })
    ;(hasFilters(applied) ? api.search(applied) : api.upcoming())
      .then((events) => current && setLoad({ state: 'ready', events }))
      .catch((error) => current && setLoad({ state: 'failed', message: messageOf(error) }))
    return () => {
      current = false
    }
  }, [api, applied, attempt])

  const toggleCategory = (category: Category) => {
    const next = { ...draft, category: draft.category === category ? undefined : category }
    setDraft(next)
    setApplied(next)
  }
  const search = (event: FormEvent) => {
    event.preventDefault()
    setApplied(draft)
  }
  const clear = () => {
    setDraft({})
    setApplied({})
  }
  const field = (key: keyof EventFilters) => ({
    value: draft[key] ?? '',
    onChange: (e: { target: { value: string } }) => setDraft({ ...draft, [key]: e.target.value }),
  })

  const events = load.state === 'ready' ? load.events : []
  const next = [...events].sort((a, b) => a.starts_at.localeCompare(b.starts_at))[0]

  return (
    <>
      <Hero count={events.length} next={next} active={draft.category} onCategory={toggleCategory} />

      <section className="relative px-6 py-20 md:px-10 md:py-28">
        <img
          src={unsplash('photo-1603910234616-3b5f4a6be2b4', 400)}
          alt=""
          className="absolute left-16 top-16 hidden w-44 -rotate-6 rounded-card object-cover shadow-xl xl:block"
        />
        <img
          src={unsplash('photo-1512719994953-eabf50895df7', 400)}
          alt=""
          className="absolute bottom-16 right-16 hidden w-44 rotate-6 rounded-card object-cover shadow-xl xl:block"
        />
        <Reveal className="mx-auto max-w-3xl text-center">
          <h2 className="font-display text-6xl leading-none md:text-8xl">Find your event</h2>
          <p className="mx-auto mt-4 max-w-md text-muted">
            Search by name or venue, then narrow it down by date and price.
          </p>
        </Reveal>
        <Reveal delay={120}>
          <form role="search" onSubmit={search} className="mx-auto mt-10 flex max-w-3xl flex-col gap-4">
            <div className="flex gap-2">
              <label htmlFor="q" className="sr-only">
                Search events
              </label>
              <input
                id="q"
                type="search"
                placeholder="Rock night, City Arena…"
                className="h-14 min-w-0 flex-1 rounded-full border border-ink/25 px-6 text-base outline-none focus:border-ink"
                {...field('query')}
              />
              <Button type="submit" className="h-14 px-8">
                Search
              </Button>
            </div>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <TextField label="From" type="date" {...field('dateFrom')} />
              <TextField label="To" type="date" {...field('dateTo')} />
              <TextField label="Min price" type="number" min={0} inputMode="numeric" placeholder="₹" {...field('priceMin')} />
              <TextField label="Max price" type="number" min={0} inputMode="numeric" placeholder="₹" {...field('priceMax')} />
            </div>
          </form>
        </Reveal>
      </section>

      <section>
        {load.state === 'loading' && <p role="status" className="px-6 py-16 text-center font-display text-3xl text-muted">Loading events</p>}
        {load.state === 'failed' && (
          <div role="alert" className="mx-auto flex max-w-md flex-col items-center gap-4 py-16 text-center">
            <p>{load.message}</p>
            <Button onClick={() => setAttempt((n) => n + 1)}>Try again</Button>
          </div>
        )}
        {load.state === 'ready' && events.length === 0 && (
          <div role="status" className="mx-auto flex max-w-md flex-col items-center gap-4 py-16 text-center">
            <p className="font-display text-4xl">
              {hasFilters(applied) ? 'No events match your search.' : 'No upcoming events yet.'}
            </p>
            {hasFilters(applied) && <Button onClick={clear}>Clear filters</Button>}
          </div>
        )}
        {events.length > 0 && <EventStage events={events} />}
      </section>

    </>
  )
}

function Hero({
  count,
  next,
  active,
  onCategory,
}: {
  count: number
  next?: EventSummary
  active?: Category
  onCategory(category: Category): void
}) {
  return (
    <section className="relative isolate flex min-h-[calc(100dvh-4.25rem)] flex-col justify-between overflow-hidden bg-ink px-6 py-10 text-paper md:px-10">
      <h1 className="relative z-10 font-display text-[clamp(4.5rem,13vw,11.5rem)] leading-[0.86] mix-blend-difference">
        <span className="block overflow-hidden">
          <span className="animate-rise block">Upcoming</span>
        </span>{' '}
        <span className="block overflow-hidden">
          <span className="animate-rise block [animation-delay:120ms]">events</span>
        </span>
      </h1>

      <div
        aria-hidden
        className="animate-grow relative mx-auto mt-8 size-[78vw] rounded-full bg-paper sm:absolute sm:right-[-10%] sm:top-1/2 sm:mt-0 sm:size-[34rem] sm:-translate-y-1/2 lg:right-[8%] lg:size-[38rem]"
      >
        <Suspense fallback={null}>
          <div className="absolute -inset-[12%]">
            <TicketScene />
          </div>
        </Suspense>
      </div>

      <div className="relative z-10 mt-10 flex max-w-sm flex-wrap gap-2">
        {CATEGORIES.map((category) => (
          <button
            key={category}
            type="button"
            aria-pressed={active === category}
            onClick={() => onCategory(category)}
            className="rounded-full border border-paper/50 px-4 py-1.5 text-sm transition-colors hover:border-paper aria-pressed:bg-paper aria-pressed:text-ink"
          >
            {CATEGORY_LABELS[category]}
          </button>
        ))}
      </div>

      <div className="relative z-10 mt-10 flex items-end justify-between gap-6">
        <p className="flex items-end gap-3">
          <span data-testid="event-count" className="font-display text-8xl leading-[0.8] md:text-9xl">
            {count}
          </span>
          <span className="pb-1 text-sm leading-tight">
            upcoming
            <br />
            events
          </span>
        </p>
        {next && (
          <p className="max-w-[14rem] text-right text-sm text-paper md:mix-blend-difference">
            <span className="block text-paper/70">Next up</span>
            <span className="font-display text-3xl leading-none">{next.name}</span>
            <span className="block">{formatWhen(next.starts_at)}</span>
          </p>
        )}
      </div>
    </section>
  )
}

/**
 * Scrollytelling list: a full-screen photo stays pinned while the cards scroll over it,
 * crossfading to the photo of whichever slide is crossing the middle of the screen.
 * The closing call to action is the last slide, so the page ends on the same moving backdrop.
 */
function EventStage({ events }: { events: EventSummary[] }) {
  const [active, setActive] = useState(0)
  const stage = useRef<HTMLDivElement>(null)
  const current = Math.min(active, events.length) // a new search may return fewer events
  const closing = current === events.length

  useEffect(() => {
    const items = [...(stage.current?.querySelectorAll('[data-slide]') ?? [])]
    if (!('IntersectionObserver' in window)) return
    const observer = new IntersectionObserver(
      (entries) => entries.forEach((entry) => entry.isIntersecting && setActive(items.indexOf(entry.target))),
      { rootMargin: '-45% 0px -45% 0px' }, // a thin band across the middle of the screen
    )
    items.forEach((item) => observer.observe(item))
    return () => observer.disconnect()
  }, [events])

  return (
    <div ref={stage} className="relative isolate bg-ink">
      <div aria-hidden className="sticky top-0 -z-10 -mb-[100dvh] h-dvh overflow-hidden">
        {events.map((event, i) => (
          <img
            key={event.id}
            data-testid={`backdrop-${event.id}`}
            data-active={i === current}
            src={photoFor(event, 1600)}
            alt=""
            className="absolute inset-0 size-full scale-110 object-cover opacity-0 transition-[opacity,scale] duration-1000 ease-out data-[active=true]:scale-100 data-[active=true]:opacity-100 motion-reduce:transition-none"
          />
        ))}
        <div
          data-testid="backdrop-closing"
          data-active={closing}
          className="absolute inset-0 overflow-hidden bg-ink opacity-0 transition-opacity duration-1000 ease-out data-[active=true]:opacity-100 motion-reduce:transition-none"
        >
          <img
            src={unsplash(SEATS_PHOTO, 1800)}
            alt=""
            className="animate-drift size-full object-cover grayscale"
          />
          {/* a soft dark pool behind the headline so it stays readable over the seats */}
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_45%_30%_at_center,rgba(0,0,0,0.85),transparent)]" />
        </div>
        <div className={`absolute inset-0 transition-colors duration-1000 ${closing ? 'bg-ink/45' : 'bg-ink/35'}`} />
        <p
          className={`absolute bottom-6 right-6 transition-opacity duration-700 ${closing ? 'opacity-0' : ''} font-display text-[clamp(5rem,14vw,12rem)] leading-[0.8] text-paper/90 md:bottom-10 md:right-10`}>
          {String(Math.min(current + 1, events.length)).padStart(2, '0')}
          <span className="text-[0.35em] text-paper/60"> / {String(events.length).padStart(2, '0')}</span>
        </p>
      </div>

      <ul aria-label="Events">
        {events.map((event, i) => (
          <li
            key={event.id}
            data-slide
            className={`flex min-h-dvh items-center px-6 py-24 md:px-16 ${i % 2 ? 'md:justify-end' : ''}`}
          >
            <EventCard event={event} />
          </li>
        ))}
      </ul>

      <div data-slide className="flex min-h-dvh items-center justify-center px-6 py-24">
        <Reveal className="flex flex-col items-center gap-6 text-center text-paper">
          <h2 className="max-w-[14ch] font-display text-6xl leading-[0.9] md:text-8xl">Your seats are waiting</h2>
          <Link
            to="/bookings"
            className="inline-flex h-11 items-center rounded-full bg-paper px-6 text-sm font-semibold text-ink transition-colors hover:bg-paper/85"
          >
            See my bookings
          </Link>
        </Reveal>
      </div>
    </div>
  )
}

function EventCard({ event }: { event: EventSummary }) {
  const soldOut = event.seats_available === 0
  const started = new Date(event.starts_at) <= new Date() // the list can outlive an event's start time
  return (
    <Reveal className="flex w-full max-w-md flex-col gap-5 rounded-card bg-paper p-7 shadow-2xl md:p-9">
      <div className="flex items-start justify-between gap-4">
        <h3 className="font-display text-5xl leading-[0.9]">{event.name}</h3>
        <span className="shrink-0 rounded-full border border-ink/25 px-3 py-1 text-xs">
          {CATEGORY_LABELS[event.category]}
        </span>
      </div>
      <dl className="grid grid-cols-2 gap-y-1 text-sm">
        <dt className="sr-only">Venue</dt>
        <dd className="col-span-2 font-semibold">{event.venue}</dd>
        <dt className="sr-only">When</dt>
        <dd className="col-span-2 text-muted">{formatWhen(event.starts_at)}</dd>
      </dl>
      <div className="flex items-center justify-between gap-4 border-t border-line pt-5">
        <p>
          <span className="font-display text-4xl">{formatPrice(event.ticket_price)}</span>
          <span className="block text-xs text-muted">{soldOut ? 'No seats left' : `${event.seats_available} seats left`}</span>
        </p>
        {started || soldOut ? (
          <Button disabled>{started ? 'Started' : 'Sold out'}</Button>
        ) : (
          <Link
            to={`/events/${event.id}`}
            aria-label={`Book ${event.name}`}
            className="inline-flex h-11 items-center rounded-full bg-ink px-6 text-sm font-semibold text-paper transition-colors hover:bg-ink/85"
          >
            Book
          </Link>
        )}
      </div>
    </Reveal>
  )
}
