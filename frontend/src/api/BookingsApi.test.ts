import { BookingsApi } from './BookingsApi'
import { HttpClient } from './HttpClient'
import { TokenStore } from './TokenStore'

function api() {
  const fetchFn = vi.fn().mockResolvedValue(Response.json({}))
  return { bookings: new BookingsApi(new HttpClient(new TokenStore(), fetchFn)), fetchFn }
}

const call = (fetchFn: ReturnType<typeof vi.fn>) => {
  const [path, init] = fetchFn.mock.calls[0]
  return { path, method: init.method, body: init.body && JSON.parse(init.body) }
}

test('holding lets the server pick seats when none are chosen', async () => {
  const { bookings, fetchFn } = api()

  await bookings.hold('e1', 3)

  expect(call(fetchFn)).toEqual({ path: '/api/events/e1/book', method: 'POST', body: { tickets: 3 } })
})

test('holding sends the chosen seats', async () => {
  const { bookings, fetchFn } = api()

  await bookings.hold('e1', 2, ['s1', 's2'])

  expect(call(fetchFn).body).toEqual({ tickets: 2, seat_ids: ['s1', 's2'] })
})

test('pays with the chosen demo outcome', async () => {
  const { bookings, fetchFn } = api()

  await bookings.pay('b1', 'declined')

  expect(call(fetchFn)).toEqual({ path: '/api/bookings/b1/pay', method: 'POST', body: { outcome: 'declined' } })
})

test('lists my bookings and cancels one', async () => {
  const { bookings, fetchFn } = api()
  fetchFn.mockResolvedValueOnce(Response.json([])).mockResolvedValueOnce(Response.json({}))

  await bookings.mine()
  await bookings.cancel('b1')

  expect(fetchFn.mock.calls[0][0]).toBe('/api/bookings/me')
  expect(fetchFn.mock.calls[1][0]).toBe('/api/bookings/b1/cancel')
  expect(fetchFn.mock.calls[1][1].method).toBe('POST')
})
