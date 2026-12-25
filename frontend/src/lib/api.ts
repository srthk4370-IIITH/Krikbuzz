import { useSession } from './session'

// Every request to the backend goes through here:
//
//   await api<Leaderboard>('/api/matches/demo/leaderboard')         GET
//   await api('/api/auth/login', { email, password })               POST, because there is a body
//
// It adds the token, and turns every failure into an ApiError with a message we can show.

export class ApiError extends Error {
  status: number // 409, or 0 if there was no answer at all
  code: string // "OVER_LOCKED"

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

export async function api<Answer>(
  path: string,
  body?: object,
  patience = 10_000,
  method = body ? 'POST' : 'GET',
): Promise<Answer> {
  const { token, logOut } = useSession.getState()
  const headers: Record<string, string> = {}
  if (token) headers.Authorization = `Bearer ${token}`
  if (body) headers['Content-Type'] = 'application/json'

  let response: Response
  let data
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body && JSON.stringify(body),
      signal: AbortSignal.timeout(patience),
    })
    data = await response.json()
  } catch {
    // No network, no answer in time, or an answer that isn't JSON: Vite sends an empty one
    // when the backend isn't running
    throw new ApiError(0, 'NO_ANSWER', 'The server is not answering. Please try again.')
  }
  if (response.ok) return data

  const { code, message } = data.error ?? { code: 'UNKNOWN', message: 'Something went wrong.' }
  if (code === 'NOT_LOGGED_IN') logOut() // our token is older than an hour
  throw new ApiError(response.status, code, message)
}
