import { useState, type FormEvent, type ReactNode } from 'react'
import { messageOf } from '../api/errors'
import { Button } from '../ui/Button'
import { TextField } from '../ui/TextField'

interface Props {
  submitLabel: string
  onSubmit(email: string, password: string): Promise<void>
  /** Returns a message when the password is not acceptable. */
  checkPassword?(password: string): string | undefined
  footer: ReactNode
}

export function CredentialsForm({ submitLabel, onSubmit, checkPassword, footer }: Props) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [passwordError, setPasswordError] = useState<string>()
  const [error, setError] = useState<string>()
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const problem = checkPassword?.(password)
    setPasswordError(problem)
    if (problem) return
    setError(undefined)
    setSubmitting(true)
    try {
      await onSubmit(email, password)
    } catch (e) {
      setError(messageOf(e))
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-5" noValidate>
      <TextField label="Email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      <TextField
        label="Password"
        type="password"
        autoComplete={checkPassword ? 'new-password' : 'current-password'}
        required
        value={password}
        error={passwordError}
        onChange={(e) => setPassword(e.target.value)}
      />
      {error && (
        <p role="alert" className="rounded-full bg-failed/10 px-5 py-3 text-sm text-failed">
          {error}
        </p>
      )}
      <Button type="submit" disabled={submitting} className="mt-2">
        {submitLabel}
      </Button>
      <p className="text-center text-sm text-muted">{footer}</p>
    </form>
  )
}
