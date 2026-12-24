import { type FormEvent, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { Button, FIELD, Mark, Problem } from '../components'
import { api } from '../lib/api'
import { useSession } from '../lib/session'
import type { User } from '../lib/types'

/** Log in and sign up: the same form, but signing up also asks for a name. */
export default function AuthPage({ mode }: { mode: 'login' | 'signup' }) {
  const isSignup = mode === 'signup'
  const user = useSession((session) => session.user)
  const logIn = useSession((session) => session.logIn)
  const navigate = useNavigate()
  const [error, setError] = useState<Error | null>(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/match/demo" replace />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget)) // { email, password, name }
    setBusy(true)
    setError(null)
    try {
      const answer = await api<{ token: string; user: User }>(`/api/auth/${mode}`, body)
      logIn(answer.token, answer.user)
      navigate('/match/demo')
    } catch (problem) {
      setError(problem as Error)
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="mx-auto grid max-w-sm animate-arrive gap-4 px-5 pt-[9vh] pb-10">
      <div className="mb-3 grid justify-items-center gap-4 text-center">
        <Mark className="size-10" />
        <h1 className="text-2xl font-semibold tracking-tight">
          {isSignup ? 'Join the stands' : 'Welcome back'}
        </h1>
      </div>
      {isSignup && (
        <Field label="Name" name="name" autoComplete="nickname" minLength={2} maxLength={40} />
      )}
      <Field label="Email" name="email" type="email" autoComplete="email" />
      <Field
        label="Password"
        name="password"
        type="password"
        autoComplete={isSignup ? 'new-password' : 'current-password'}
        minLength={isSignup ? 6 : undefined}
      />
      <Button disabled={busy} className="mt-2">
        {busy ? 'One moment…' : isSignup ? 'Sign up' : 'Log in'}
      </Button>
      <Problem error={error} />
      <p className="text-center text-sm text-soft">
        {isSignup ? 'Already have an account? ' : 'New here? '}
        <Link
          to={isSignup ? '/login' : '/signup'}
          className="font-semibold text-ink underline underline-offset-4"
        >
          {isSignup ? 'Log in' : 'Sign up'}
        </Link>
      </p>
    </form>
  )
}

function Field({ label, ...input }: { label: string } & React.ComponentProps<'input'>) {
  return (
    <label className="grid gap-1.5 text-sm text-soft">
      {label}
      <input required className={`${FIELD} text-[0.9375rem]`} {...input} />
    </label>
  )
}
