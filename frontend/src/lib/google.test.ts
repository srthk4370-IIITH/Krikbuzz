import { afterEach, expect, test, vi } from 'vitest'

vi.stubGlobal('sessionStorage', { getItem: () => null, setItem: vi.fn(), removeItem: vi.fn() })
const { logInWithGoogle, problemWith } = await import('./google')
const { useSession } = await import('./session')

const server = vi.fn<(path: string, init: RequestInit) => Promise<Response>>()
vi.stubGlobal('fetch', server)
afterEach(() => {
  server.mockReset()
  useSession.getState().logOut()
})

const google = (open: () => Promise<string>) => ({ auth: {} as never, open })

test('the token goes to our server, and its answer is who is logged in', async () => {
  const user = { id: 'x7Kp', name: 'Meera', email: 'meera@example.com', role: 'fan' }
  server.mockResolvedValue(Response.json({ user }))
  expect(await logInWithGoogle(google(async () => 'google-token'))).toBe(true)
  const [path, init] = server.mock.calls[0]
  expect(path).toBe('/api/me')
  expect(init.headers).toMatchObject({ Authorization: 'Bearer google-token' })
  expect(useSession.getState()).toMatchObject({ token: 'google-token', user })
})

test('a closed window is no error, a blocked one is', async () => {
  const fails = (code: string) => google(() => Promise.reject({ code }))
  expect(await logInWithGoogle(fails('auth/popup-closed-by-user'))).toBe(false)
  await expect(logInWithGoogle(fails('auth/popup-blocked'))).rejects.toThrow('blocked')
  expect(server).not.toHaveBeenCalled()
  expect(problemWith(undefined)).toContain('email')
})

test('if our server refuses, nobody is logged in', async () => {
  server.mockResolvedValue(Response.json({ error: { code: 'X', message: 'No' } }, { status: 503 }))
  await expect(logInWithGoogle(google(async () => 't'))).rejects.toThrow('No')
  expect(useSession.getState()).toMatchObject({ token: null, user: null })
})
