import { AuthApi } from './AuthApi'
import { HttpClient } from './HttpClient'
import { TokenStore } from './TokenStore'

test('calls the auth endpoints and unwraps the token', async () => {
  const fetchFn = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ id: '1', email: 'a@b.co', role: 'user' }, { status: 201 }))
    .mockResolvedValueOnce(Response.json({ access_token: 'jwt', token_type: 'bearer' }))
    .mockResolvedValueOnce(Response.json({ id: '1', email: 'a@b.co', role: 'user' }))
  const api = new AuthApi(new HttpClient(new TokenStore(), fetchFn))

  await api.register('a@b.co', 's3cret-pass')
  const token = await api.login('a@b.co', 's3cret-pass')
  const me = await api.me()

  expect(token).toBe('jwt')
  expect(me.role).toBe('user')
  expect(fetchFn.mock.calls.map(([url, init]) => `${init.method} ${url}`)).toEqual([
    'POST /api/auth/register',
    'POST /api/auth/login',
    'GET /api/auth/me',
  ])
})
