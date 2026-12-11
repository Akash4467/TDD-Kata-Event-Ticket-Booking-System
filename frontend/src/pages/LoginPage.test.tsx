import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { ApiError } from '../api/HttpClient'
import { TokenStore } from '../api/TokenStore'
import { AuthProvider } from '../auth/AuthProvider'
import { fakeAuthApi } from '../test/fakes'
import { LoginPage } from './LoginPage'

function renderLogin(api = fakeAuthApi(), from?: string) {
  render(
    <AuthProvider api={api} tokens={new TokenStore()}>
      <MemoryRouter initialEntries={[{ pathname: '/login', state: from ? { from } : undefined }]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<p>events page</p>} />
          <Route path="/bookings" element={<p>bookings page</p>} />
          <Route path="/register" element={<p>register page</p>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  )
  return api
}

async function fillAndSubmit(email = 'alice@example.com', password = 's3cret-pass') {
  const user = userEvent.setup()
  await user.type(await screen.findByLabelText('Email'), email)
  await user.type(screen.getByLabelText('Password'), password)
  await user.click(screen.getByRole('button', { name: 'Log in' }))
}

test('logging in opens the events page', async () => {
  const api = renderLogin()

  await fillAndSubmit()

  expect(await screen.findByText('events page')).toBeInTheDocument()
  expect(api.login).toHaveBeenCalledWith('alice@example.com', 's3cret-pass')
})

test('returns to the page the visitor was sent away from', async () => {
  renderLogin(fakeAuthApi(), '/bookings')

  await fillAndSubmit()

  expect(await screen.findByText('bookings page')).toBeInTheDocument()
})

test('wrong credentials show the server message and stay on the page', async () => {
  renderLogin(fakeAuthApi({ login: vi.fn().mockRejectedValue(new ApiError(401, 'Invalid email or password')) }))

  await fillAndSubmit()

  expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password')
  expect(screen.getByRole('button', { name: 'Log in' })).toBeEnabled()
})

test('links to registration', async () => {
  renderLogin()

  await userEvent.click(await screen.findByRole('link', { name: 'Create an account' }))

  expect(screen.getByText('register page')).toBeInTheDocument()
})
