import { type FormEvent, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { Button, FIELD, Mark, Problem } from '../components'
import { api } from '../lib/api'
import { logInWithGoogle, useGoogle } from '../lib/google'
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
  const google = useGoogle()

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

  async function withGoogle() {
    if (!google) return
    setBusy(true)
    setError(null)
    try {
      if (await logInWithGoogle(google)) return navigate('/match/demo')
    } catch (problem) {
      setError(problem as Error)
    }
    setBusy(false)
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
      {google && (
        <>
          <p className="flex items-center gap-3 text-sm text-soft before:h-px before:flex-1 before:bg-line after:h-px after:flex-1 after:bg-line">
            or
          </p>
          <button
            type="button"
            disabled={busy}
            onClick={withGoogle}
            className="press flex min-h-11 items-center justify-center gap-3 rounded-full border border-line px-5 font-semibold hover:bg-fill disabled:opacity-60"
          >
            <GoogleMark />
            Continue with Google
          </button>
          <p className="-mt-1 text-center text-sm text-soft">Other fans will see your Google name.</p>
        </>
      )}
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

/** Google's own logo. Its colours are part of it, and Google asks for them. */
function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="size-5" aria-hidden>
      <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
      <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
      <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
      <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
    </svg>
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
