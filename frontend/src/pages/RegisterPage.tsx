import { Link, useNavigate } from 'react-router'
import { useAuth } from '../auth/AuthProvider'
import { useTitle } from '../ui/useTitle'
import { AuthLayout } from './AuthLayout'
import { CredentialsForm } from './CredentialsForm'

// Matches the backend rule; bcrypt's 72-byte limit is enforced there.
const checkPassword = (password: string) => (password.length < 8 ? 'Use at least 8 characters' : undefined)

export function RegisterPage() {
  const { register } = useAuth()
  useTitle('Create account')
  const navigate = useNavigate()

  return (
    <AuthLayout title="Create account">
      <CredentialsForm
        submitLabel="Create account"
        checkPassword={checkPassword}
        onSubmit={async (email, password) => {
          await register(email, password)
          navigate('/', { replace: true })
        }}
        footer={
          <>
            Already have an account?{' '}
            <Link to="/login" className="font-semibold text-ink underline underline-offset-4">
              Log in
            </Link>
          </>
        }
      />
    </AuthLayout>
  )
}
