import { type FormEvent, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { api } from '../lib/api'
import { useSession } from '../lib/session'
import type { User } from '../lib/types'

/** Log in and sign up: the same form, but signing up also asks for a name. */
export default function AuthPage({ mode }: { mode: 'login' | 'signup' }) {
  const isSignup = mode === 'signup'
  const title = isSignup ? 'Sign up' : 'Log in'
  const user = useSession((session) => session.user)
  const logIn = useSession((session) => session.logIn)
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/match/demo" replace />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget)) // { email, password, name }
    setBusy(true)
    setError('')
    try {
      const answer = await api<{ token: string; user: User }>(`/api/auth/${mode}`, body)
      logIn(answer.token, answer.user)
      navigate('/match/demo')
    } catch (problem) {
      setError((problem as Error).message)
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="mx-auto mt-8 grid max-w-sm gap-4 rounded bg-white p-6">
      <h1 className="text-xl font-bold">{title}</h1>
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
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
      <button
        disabled={busy}
        className="min-h-11 cursor-pointer rounded bg-green-900 text-white disabled:opacity-60"
      >
        {busy ? 'Please wait…' : title}
      </button>
      <p>
        {isSignup ? 'Already have an account? ' : 'New here? '}
        <Link to={isSignup ? '/login' : '/signup'} className="underline">
          {isSignup ? 'Log in' : 'Sign up'}
        </Link>
      </p>
    </form>
  )
}

function Field({ label, ...input }: { label: string } & React.ComponentProps<'input'>) {
  return (
    <label className="grid gap-1">
      {label}
      <input required className="min-h-11 rounded border border-stone-400 px-3" {...input} />
    </label>
  )
}
