import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import type { AuthApi } from './api/AuthApi'
import { TokenStore } from './api/TokenStore'
import { ApisProvider } from './api/ApisProvider'
import { AppRoutes } from './App'
import { AuthProvider, SESSION_EXPIRED } from './auth/AuthProvider'
import { admin, fakeAuthApi, fakeEventsApi } from './test/fakes'

function renderAt(path: string, { api = fakeAuthApi(), signedIn = false }: { api?: AuthApi; signedIn?: boolean } = {}) {
  const tokens = new TokenStore()
  if (signedIn) tokens.set('jwt')
  render(
    <AuthProvider api={api} tokens={tokens}>
      <ApisProvider apis={{ events: fakeEventsApi() }}>
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>
      </ApisProvider>
    </AuthProvider>,
  )
}

test('a signed-out visitor is sent to log in, then back to where they were going', async () => {
  renderAt('/bookings')

  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
  const user = userEvent.setup()
  await user.type(screen.getByLabelText('Email'), 'alice@example.com')
  await user.type(screen.getByLabelText('Password'), 's3cret-pass')
  await user.click(screen.getByRole('button', { name: 'Log in' }))

  expect(await screen.findByRole('heading', { name: 'My bookings' })).toBeInTheDocument()
})

test('a signed-in visitor skips the log in page', async () => {
  renderAt('/login', { signedIn: true })

  expect(await screen.findByRole('heading', { name: 'Upcoming events' })).toBeInTheDocument()
})

test('the admin area and its link are for admins only', async () => {
  renderAt('/admin', { signedIn: true })

  expect(await screen.findByRole('heading', { name: 'Upcoming events' })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Admin' })).not.toBeInTheDocument()
})

test('an admin can open the admin area', async () => {
  renderAt('/admin', { signedIn: true, api: fakeAuthApi({ me: vi.fn().mockResolvedValue(admin) }) })

  expect(await screen.findByRole('heading', { name: 'Manage events' })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Admin' })).toBeInTheDocument()
})

test('log out returns to the log in page', async () => {
  renderAt('/', { signedIn: true })

  await userEvent.click(await screen.findByRole('button', { name: 'Log out' }))

  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
})

test('an expired session signs the visitor out', async () => {
  renderAt('/', { signedIn: true })
  await screen.findByRole('heading', { name: 'Upcoming events' })

  act(() => {
    window.dispatchEvent(new Event(SESSION_EXPIRED))
  })

  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
})
