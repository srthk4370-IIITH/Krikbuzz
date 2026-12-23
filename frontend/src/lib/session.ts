import { create } from 'zustand'
import type { User } from './types'

// Who is logged in. Kept in sessionStorage: it survives a reload, and is gone when the tab closes.
//
// Simple on purpose. The token is valid for one hour, then you have to log in again. With the
// Google button we switch to the Firebase package, which renews it by itself (PRD 14.4)

type Session = {
  token: string | null
  user: User | null
  logIn: (token: string, user: User) => void
  logOut: () => void
}

const KEY = 'krikbuzz-session'

function saved(): Pick<Session, 'token' | 'user'> {
  try {
    const { token, user } = JSON.parse(sessionStorage.getItem(KEY) ?? '')
    if (token && user) return { token, user }
  } catch {
    // Nothing saved, or not readable: a guest
  }
  return { token: null, user: null }
}

export const useSession = create<Session>((set) => ({
  ...saved(),
  logIn: (token, user) => {
    sessionStorage.setItem(KEY, JSON.stringify({ token, user }))
    set({ token, user })
  },
  logOut: () => {
    sessionStorage.removeItem(KEY)
    set({ token: null, user: null })
  },
}))
