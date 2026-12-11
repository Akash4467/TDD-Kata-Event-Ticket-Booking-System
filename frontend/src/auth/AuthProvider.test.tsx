import { act, render, screen, waitFor } from '@testing-library/react'
import type { AuthApi } from '../api/AuthApi'
import { ApiError } from '../api/HttpClient'
import { TokenStore } from '../api/TokenStore'
import type { User } from '../api/types'
import { AuthProvider, useAuth } from './AuthProvider'

const alice: User = { id: '1', email: 'alice@example.com', role: 'user' }

function fakeApi(overrides: Partial<AuthApi> = {}): AuthApi {
  return {
    register: vi.fn().mockResolvedValue(alice),
    login: vi.fn().mockResolvedValue('jwt'),
    me: vi.fn().mockResolvedValue(alice),
    ...overrides,
  } as unknown as AuthApi
}

let auth: ReturnType<typeof useAuth>
function Probe() {
  auth = useAuth()
  return <p>{auth.status === 'loading' ? 'loading' : (auth.user?.email ?? 'signed out')}</p>
}

function renderWith(api: AuthApi, tokens = new TokenStore()) {
  render(
    <AuthProvider api={api} tokens={tokens}>
      <Probe />
    </AuthProvider>,
  )
  return tokens
}

test('without a stored token the visitor is signed out', async () => {
  renderWith(fakeApi())

  expect(await screen.findByText('signed out')).toBeInTheDocument()
})

test('a stored token restores the session', async () => {
  const tokens = new TokenStore()
  tokens.set('jwt')

  renderWith(fakeApi(), tokens)

  expect(await screen.findByText('alice@example.com')).toBeInTheDocument()
})

test('a stored token the server rejects is dropped', async () => {
  const tokens = new TokenStore()
  tokens.set('old')

  renderWith(fakeApi({ me: vi.fn().mockRejectedValue(new ApiError(401, 'Token has expired')) }), tokens)

  expect(await screen.findByText('signed out')).toBeInTheDocument()
  expect(tokens.get()).toBeNull()
})

test('login stores the token and loads the user', async () => {
  const tokens = renderWith(fakeApi())
  await screen.findByText('signed out')

  await act(() => auth.login('alice@example.com', 's3cret-pass'))

  expect(screen.getByText('alice@example.com')).toBeInTheDocument()
  expect(tokens.get()).toBe('jwt')
})

test('register creates the account and signs straight in', async () => {
  const api = fakeApi()
  renderWith(api)
  await screen.findByText('signed out')

  await act(() => auth.register('alice@example.com', 's3cret-pass'))

  expect(api.register).toHaveBeenCalledWith('alice@example.com', 's3cret-pass')
  expect(screen.getByText('alice@example.com')).toBeInTheDocument()
})

test('logout forgets the user and the token', async () => {
  const tokens = new TokenStore()
  tokens.set('jwt')
  renderWith(fakeApi(), tokens)
  await screen.findByText('alice@example.com')

  act(() => auth.logout())

  await waitFor(() => expect(screen.getByText('signed out')).toBeInTheDocument())
  expect(tokens.get()).toBeNull()
})
