import { EventsApi } from './EventsApi'
import { HttpClient } from './HttpClient'
import { TokenStore } from './TokenStore'

function api() {
  const fetchFn = vi.fn().mockResolvedValue(Response.json([]))
  return { events: new EventsApi(new HttpClient(new TokenStore(), fetchFn)), fetchFn }
}

const urlOf = (fetchFn: ReturnType<typeof vi.fn>) => new URL(fetchFn.mock.calls[0][0], 'http://x')

test('lists upcoming events', async () => {
  const { events, fetchFn } = api()

  await events.upcoming()

  expect(fetchFn.mock.calls[0][0]).toBe('/api/events')
})

test('search sends only the filters that are set', async () => {
  const { events, fetchFn } = api()

  await events.search({ query: 'rock', category: 'concert', priceMax: '2000' })

  const url = urlOf(fetchFn)
  expect(url.pathname).toBe('/api/events/search')
  expect(Object.fromEntries(url.searchParams)).toEqual({ q: 'rock', category: 'concert', price_max: '2000' })
})

test('dates become whole local days with a timezone, as the API requires', async () => {
  const { events, fetchFn } = api()

  await events.search({ dateFrom: '2027-01-10', dateTo: '2027-01-12' })

  const params = urlOf(fetchFn).searchParams
  expect(new Date(params.get('date_from')!).getTime()).toBe(new Date(2027, 0, 10, 0, 0, 0).getTime())
  expect(new Date(params.get('date_to')!).getTime()).toBe(new Date(2027, 0, 12, 23, 59, 59, 999).getTime())
  expect(params.get('date_from')).toMatch(/Z$/)
})

test('fetches one event with its seats', async () => {
  const { events, fetchFn } = api()

  await events.get('e1')

  expect(fetchFn.mock.calls[0][0]).toBe('/api/events/e1')
})

const sent = (fetchFn: ReturnType<typeof vi.fn>) => {
  const [path, init] = fetchFn.mock.calls[0]
  return { path, method: init.method, body: init.body && JSON.parse(init.body) }
}

const details = {
  code: 'JAZZ',
  name: 'Jazz Evening',
  venue: 'Blue Hall',
  category: 'concert' as const,
  starts_at: '2027-03-01T14:30:00.000Z',
  ticket_price: '799.00',
}

test('an admin creates an event with its first seats', async () => {
  const { events, fetchFn } = api()

  await events.create({ ...details, total_seats: 120 })

  expect(sent(fetchFn)).toEqual({ path: '/api/events', method: 'POST', body: { ...details, total_seats: 120 } })
})

test('an admin updates an event', async () => {
  const { events, fetchFn } = api()

  await events.update('e1', details)

  expect(sent(fetchFn)).toEqual({ path: '/api/events/e1', method: 'PUT', body: details })
})

test('an admin adds seats', async () => {
  const { events, fetchFn } = api()

  await events.addSeats('e1', 50)

  expect(sent(fetchFn)).toEqual({ path: '/api/events/e1/add-seats', method: 'POST', body: { seats: 50 } })
})

test('an admin deletes an event', async () => {
  const fetchFn = vi.fn().mockResolvedValue(new Response(null, { status: 204 }))
  const events = new EventsApi(new HttpClient(new TokenStore(), fetchFn))

  await events.remove('e1')

  expect(fetchFn.mock.calls[0][0]).toBe('/api/events/e1')
  expect(fetchFn.mock.calls[0][1].method).toBe('DELETE')
})
