import { ApiError, HttpClient } from './HttpClient'
import { TokenStore } from './TokenStore'

function respond(status: number, body?: unknown) {
  return vi.fn().mockResolvedValue(
    new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  )
}

test('sends JSON with the stored bearer token and returns the parsed body', async () => {
  const tokens = new TokenStore()
  tokens.set('abc')
  const fetchFn = respond(200, { ok: true })
  const http = new HttpClient(tokens, fetchFn)

  const result = await http.post('/api/things', { a: 1 })

  expect(result).toEqual({ ok: true })
  const [url, init] = fetchFn.mock.calls[0]
  expect(url).toBe('/api/things')
  expect(init.method).toBe('POST')
  expect(init.body).toBe('{"a":1}')
  expect(init.headers).toMatchObject({ Authorization: 'Bearer abc', 'Content-Type': 'application/json' })
})

test('no token means no Authorization header', async () => {
  const fetchFn = respond(200, [])
  await new HttpClient(new TokenStore(), fetchFn).get('/api/events')

  expect(fetchFn.mock.calls[0][1].headers).not.toHaveProperty('Authorization')
})

test('error responses become ApiError with the server message', async () => {
  const http = new HttpClient(new TokenStore(), respond(409, { detail: 'Email is already registered' }))

  const error = (await http.post('/api/auth/register', {}).catch((e) => e)) as ApiError

  expect(error).toBeInstanceOf(ApiError)
  expect(error.status).toBe(409)
  expect(error.message).toBe('Email is already registered')
})

test('204 resolves to undefined', async () => {
  const http = new HttpClient(new TokenStore(), respond(204))

  await expect(http.delete('/api/events/1')).resolves.toBeUndefined()
})

test('a 401 tells the listener so the app can sign out', async () => {
  const onUnauthorized = vi.fn()
  const tokens = new TokenStore()
  tokens.set('old')
  const http = new HttpClient(tokens, respond(401, { detail: 'Token has expired' }), onUnauthorized)

  await http.get('/api/auth/me').catch(() => {})

  expect(onUnauthorized).toHaveBeenCalledOnce()
})

test('network failure becomes a readable ApiError', async () => {
  const http = new HttpClient(new TokenStore(), vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

  const error = (await http.get('/api/events').catch((e) => e)) as ApiError

  expect(error).toBeInstanceOf(ApiError)
  expect(error.message).toBe('Cannot reach the server. Check your connection and try again.')
})

test('a 401 without a token (wrong password on login) is not a sign-out', async () => {
  const onUnauthorized = vi.fn()
  const http = new HttpClient(new TokenStore(), respond(401, { detail: 'Invalid email or password' }), onUnauthorized)

  await http.post('/api/auth/login', {}).catch(() => {})

  expect(onUnauthorized).not.toHaveBeenCalled()
})
