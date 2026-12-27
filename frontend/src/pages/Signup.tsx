import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { ApiError } from '../api/client'
import type { Role } from '../api/types'
import { useAuth } from '../auth/auth-context'
import { Button, ErrorNotice, Sheet, TextField } from '../components/ui'

const ROLE_CHOICES: { value: Role; label: string }[] = [
  { value: 'candidate', label: "I'm applying for jobs" },
  { value: 'recruiter', label: "I'm hiring" },
]

export function Signup() {
  const { signup } = useAuth()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<Role>('candidate')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setFieldErrors({})
    try {
      await signup({ email: email.trim(), password, full_name: fullName.trim(), role })
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setFieldErrors(caught.fieldErrors)
      } else {
        setError('Something went wrong. Please try again.')
      }
      setBusy(false)
    }
  }

  return (
    <Sheet className="mx-auto max-w-md p-6">
      <h1 className="font-display text-3xl">Create an account</h1>
      <form onSubmit={onSubmit} noValidate className="mt-6 space-y-4">
        <TextField label="Full name" name="full_name" autoComplete="name" maxLength={255} value={fullName} onChange={setFullName} error={fieldErrors.full_name} />
        <TextField label="Email" name="email" type="email" autoComplete="email" value={email} onChange={setEmail} error={fieldErrors.email} />
        <TextField
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          hint="8 to 128 characters"
          maxLength={128}
          value={password}
          onChange={setPassword}
          error={fieldErrors.password}
        />
        <fieldset>
          <legend className="text-sm font-medium">Account type</legend>
          <div className="mt-1 space-y-2">
            {ROLE_CHOICES.map((choice) => (
              <label key={choice.value} className="flex items-center gap-2">
                <input
                  type="radio"
                  name="role"
                  value={choice.value}
                  checked={role === choice.value}
                  onChange={() => setRole(choice.value)}
                />
                {choice.label}
              </label>
            ))}
          </div>
          {fieldErrors.role ? <p className="mt-1 text-sm text-redpen">{fieldErrors.role}</p> : null}
        </fieldset>
        {error ? <ErrorNotice>{error}</ErrorNotice> : null}
        <Button type="submit" disabled={busy} className="w-full">
          {busy ? 'Creating account…' : 'Create account'}
        </Button>
      </form>
      <p className="mt-6 text-sm text-muted">
        Already registered?{' '}
        <Link to="/login" className="text-ink underline">
          Sign in
        </Link>
      </p>
    </Sheet>
  )
}
