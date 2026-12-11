import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { ApiError } from '../api/HttpClient'
import { TokenStore } from '../api/TokenStore'
import { AuthProvider } from '../auth/AuthProvider'
import { fakeAuthApi } from '../test/fakes'
import { RegisterPage } from './RegisterPage'

function renderRegister(api = fakeAuthApi()) {
  render(
    <AuthProvider api={api} tokens={new TokenStore()}>
      <MemoryRouter initialEntries={['/register']}>
        <Routes>
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/" element={<p>events page</p>} />
          <Route path="/login" element={<p>login page</p>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  )
  return api
}

async function submit(email: string, password: string) {
  const user = userEvent.setup()
  await user.type(await screen.findByLabelText('Email'), email)
  await user.type(screen.getByLabelText('Password'), password)
  await user.click(screen.getByRole('button', { name: 'Create account' }))
}

test('creating an account signs in and opens the events page', async () => {
  const api = renderRegister()

  await submit('alice@example.com', 's3cret-pass')

  expect(await screen.findByText('events page')).toBeInTheDocument()
  expect(api.register).toHaveBeenCalledWith('alice@example.com', 's3cret-pass')
})

test('a short password is caught before calling the server', async () => {
  const api = renderRegister()

  await submit('alice@example.com', 'short')

  expect(screen.getByLabelText('Password')).toHaveAccessibleDescription('Use at least 8 characters')
  expect(api.register).not.toHaveBeenCalled()
})

test('a taken email shows the server message', async () => {
  renderRegister(fakeAuthApi({ register: vi.fn().mockRejectedValue(new ApiError(409, 'Email is already registered')) }))

  await submit('alice@example.com', 's3cret-pass')

  expect(await screen.findByRole('alert')).toHaveTextContent('Email is already registered')
})

test('links to log in', async () => {
  renderRegister()

  await userEvent.click(await screen.findByRole('link', { name: 'Log in' }))

  expect(screen.getByText('login page')).toBeInTheDocument()
})
