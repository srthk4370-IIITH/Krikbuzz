import { useQuery } from '@tanstack/react-query'
import type { Auth } from 'firebase/auth'
import { api, ApiError } from './api'
import { useSession } from './session'
import type { User } from './types'

// "Continue with Google":
//
//   1. the page opens     we load Firebase and its settings, before anybody clicks. A browser only
//                         allows a popup right after a click, so there is no time to load it then
//   2. the click          Google's own window. We never see the password
//   3. it closes          we get a token, of the same kind as after a login with a password
//   4. GET /api/me        the server checks the token, and makes the user if they are new
//
// Firebase is big, so it is only loaded on the login page: import() and not import.

type Settings = { apiKey: string | null; projectId: string | null }
type Google = { auth: Auth; open: () => Promise<string> } // open gives the token

async function load(): Promise<Google | null> {
  const { apiKey, projectId } = await api<Settings>('/api/auth/google')
  if (!apiKey || !projectId) return null // the server has no Firebase: no button
  const [{ initializeApp, getApps }, firebase] = await Promise.all([
    import('firebase/app'),
    import('firebase/auth'),
  ])
  const app = getApps()[0] ?? initializeApp({ apiKey, authDomain: `${projectId}.firebaseapp.com` })
  const auth = firebase.initializeAuth(app, {
    // Our own session keeps the token (session.ts). Firebase doesn't need to remember anything
    persistence: firebase.inMemoryPersistence,
    popupRedirectResolver: firebase.browserPopupRedirectResolver,
  })
  const provider = new firebase.GoogleAuthProvider()
  provider.setCustomParameters({ prompt: 'select_account' }) // else it takes the last one, unasked
  return {
    auth,
    open: async () => (await firebase.signInWithPopup(auth, provider)).user.getIdToken(),
  }
}

/** Google, ready for a click. Nothing while it loads, or if it can't be used here. */
export const useGoogle = () =>
  useQuery({ queryKey: ['google'], queryFn: load, staleTime: Infinity, gcTime: Infinity }).data

/** What we tell the fan. Null: they closed the window themselves, so there is nothing to say. */
export function problemWith(code: string | undefined): string | null {
  switch (code) {
    case 'auth/popup-closed-by-user':
    case 'auth/cancelled-popup-request':
    case 'auth/user-cancelled':
      return null
    case 'auth/popup-blocked':
      return 'Your browser blocked the Google window. Allow it, or log in with your email.'
    case 'auth/network-request-failed':
      return 'Google is not answering. Please try again.'
    default:
      return "Google login doesn't work right now. Please use your email."
  }
}

/** Opens Google's window and logs in. False if the fan closed it. */
export async function logInWithGoogle(google: Google): Promise<boolean> {
  let token: string
  try {
    token = await google.open()
  } catch (error) {
    const code = (error as { code?: string }).code
    console.warn('Google login', code)
    const problem = problemWith(code)
    if (problem) throw new ApiError(0, 'GOOGLE', problem)
    return false
  }
  const { logIn, logOut } = useSession.getState()
  useSession.setState({ token }) // api() sends the token of the session
  try {
    const { user } = await api<{ user: User }>('/api/me')
    logIn(token, user)
    return true
  } catch (error) {
    logOut()
    throw error
  }
}
