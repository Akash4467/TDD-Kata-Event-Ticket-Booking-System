import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import type { AuthApi } from './api/AuthApi'
import { TokenStore } from './api/TokenStore'
import { ApisProvider } from './api/ApisProvider'
import { AppRoutes } from './App'
import { ADMIN_SESSION_EXPIRED, AuthProvider, SESSION_EXPIRED } from './auth/AuthProvider'
import { admin, fakeAdminServices, fakeApis, fakeAuthApi } from './test/fakes'

function renderAt(
  path: string,
  { api = fakeAuthApi(), signedIn = false, adminSignedIn = false }: { api?: AuthApi; signedIn?: boolean; adminSignedIn?: boolean } = {},
) {
  const tokens = new TokenStore()
  if (signedIn) tokens.set('jwt')
  const adminServices = fakeAdminServices({ signedIn: adminSignedIn })
  render(
    <AuthProvider api={api} tokens={tokens}>
      <ApisProvider apis={fakeApis()}>
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes admin={adminServices} />
        </MemoryRouter>
      </ApisProvider>
    </AuthProvider>,
  )
  return { tokens, adminTokens: adminServices.tokens }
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

test('the customer site has no admin link, even for an admin account', async () => {
  renderAt('/', { signedIn: true, api: fakeAuthApi({ me: vi.fn().mockResolvedValue(admin) }) })

  expect(await screen.findByRole('heading', { name: 'Upcoming events' })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /admin/i })).not.toBeInTheDocument()
})

test('the console sends visitors without an admin session to the shared log in page', async () => {
  renderAt('/admin')

  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
})

test('the old admin sign-in address goes to the shared log in page', async () => {
  renderAt('/admin/login')

  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
})

test('a signed-in customer cannot open the console', async () => {
  renderAt('/admin', { signedIn: true })

  expect(await screen.findByRole('heading', { name: 'Upcoming events' })).toBeInTheDocument()
})

test('an admin logging in on the shared page lands on the console dashboard', async () => {
  renderAt('/login', { api: fakeAuthApi({ me: vi.fn().mockResolvedValue(admin) }) })
  const user = userEvent.setup()

  await user.type(await screen.findByLabelText('Email'), 'admin@example.com')
  await user.type(screen.getByLabelText('Password'), 's3cret-pass')
  await user.click(screen.getByRole('button', { name: 'Log in' }))

  expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
})

test('an admin session opens the console dashboard', async () => {
  renderAt('/admin', { adminSignedIn: true })

  expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
})

test('logging out of the console keeps the customer session', async () => {
  const { tokens, adminTokens } = renderAt('/admin', { signedIn: true, adminSignedIn: true })

  await userEvent.click(await screen.findByRole('button', { name: 'Log out' }))

  expect(await screen.findByRole('heading', { name: 'Upcoming events' })).toBeInTheDocument() // still signed in on the site
  expect(adminTokens.get()).toBeNull()
  expect(tokens.get()).toBe('jwt')
})

test('an expired admin session signs out of the console only', async () => {
  const { tokens } = renderAt('/admin', { signedIn: true, adminSignedIn: true })
  await screen.findByRole('heading', { name: 'Dashboard' })

  act(() => {
    window.dispatchEvent(new Event(ADMIN_SESSION_EXPIRED))
  })

  expect(await screen.findByRole('heading', { name: 'Upcoming events' })).toBeInTheDocument()
  expect(tokens.get()).toBe('jwt')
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

test('keyboard users can skip straight to the page content', async () => {
  renderAt('/', { signedIn: true })

  const skip = await screen.findByRole('link', { name: 'Skip to content' })
  expect(skip).toHaveAttribute('href', '#content')
  expect(document.getElementById('content')?.tagName).toBe('MAIN')
})
