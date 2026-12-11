import { Link, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../auth/AuthProvider'
import { AuthLayout } from './AuthLayout'
import { CredentialsForm } from './CredentialsForm'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/'

  return (
    <AuthLayout title="Log in">
      <CredentialsForm
        submitLabel="Log in"
        onSubmit={async (email, password) => {
          await login(email, password)
          navigate(from, { replace: true })
        }}
        footer={
          <>
            New here?{' '}
            <Link to="/register" className="font-semibold text-ink underline underline-offset-4">
              Create an account
            </Link>
          </>
        }
      />
    </AuthLayout>
  )
}
