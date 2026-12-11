import { Link, useLocation, useNavigate } from 'react-router'
import type { AdminServices } from '../admin/AdminApp'
import { useAuth } from '../auth/AuthProvider'
import { useTitle } from '../ui/useTitle'
import { AuthLayout } from './AuthLayout'
import { CredentialsForm } from './CredentialsForm'

/** The one sign-in page: admin accounts are handed to the console, everyone else stays on the site. */
export function LoginPage({ admin }: { admin: AdminServices }) {
  const { login, logout } = useAuth()
  useTitle('Log in')
  const navigate = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/'

  return (
    <AuthLayout title="Log in">
      <CredentialsForm
        submitLabel="Log in"
        onSubmit={async (email, password) => {
          const me = await login(email, password)
          if (me.role === 'admin') {
            // Admins get a console session instead of a site one, so the two never mix.
            admin.tokens.set(await admin.auth.login(email, password))
            logout()
            navigate('/admin', { replace: true })
            return
          }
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
