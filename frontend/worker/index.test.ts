import { afterEach, expect, test, vi } from 'vitest'
import worker, { type Env } from './index.ts'

const keys: string[] = []
let allowed = true
const env = {
  BACKEND_URL: 'https://server.test',
  EDGE_KEY: 'secret',
  FLOOD: {
    limit: async ({ key }: { key: string }) => {
      keys.push(key)
      return { success: allowed }
    },
  },
} as Env

const server = vi.fn<(request: Request) => Promise<Response>>()
vi.stubGlobal('fetch', server)

afterEach(() => {
  server.mockReset()
  allowed = true
  keys.length = 0
})

const ask = (path: string, init?: RequestInit) =>
  worker.fetch(new Request(`https://krikbuzz.test${path}`, init), env)

test('passes a request on, with our secret instead of a faked one', async () => {
  server.mockResolvedValue(new Response('fine', { status: 201 }))
  const reply = await ask('/api/matches/demo/chat?limit=5', {
    method: 'POST',
    body: '{"text":"hi"}',
    headers: { 'X-Edge-Key': 'fake', Authorization: 'Bearer abc', 'cf-connecting-ip': '1.2.3.4' },
  })
  expect(reply.status).toBe(201)
  const sent = server.mock.calls[0][0]
  expect(sent.url).toBe('https://server.test/api/matches/demo/chat?limit=5')
  expect(sent.method).toBe('POST')
  expect(await sent.text()).toBe('{"text":"hi"}')
  expect(sent.headers.get('X-Edge-Key')).toBe('secret')
  expect(sent.headers.get('Authorization')).toBe('Bearer abc')
  expect(keys).toEqual(['1.2.3.4'])
})

test('never passes on /internal', async () => {
  expect((await ask('/internal/balls', { method: 'POST' })).status).toBe(404)
  expect(server).not.toHaveBeenCalled()
})

test('stops a flood before it reaches our server', async () => {
  allowed = false
  const reply = await ask('/api/matches')
  expect(reply.status).toBe(429)
  expect(reply.headers.get('Retry-After')).toBe('60')
  expect(server).not.toHaveBeenCalled()
})

test('an error from our server stays as it is', async () => {
  server.mockResolvedValue(new Response('{}', { status: 422 }))
  expect((await ask('/api/matches/demo/chat')).status).toBe(422)
})

test('gives our own error when the server is away', async () => {
  server.mockResolvedValueOnce(new Response('<html>', { status: 521 }))
  server.mockRejectedValueOnce(new TypeError('no connection'))
  for (let i = 0; i < 2; i++) {
    const reply = await ask('/api/matches')
    expect(reply.status).toBe(503)
    expect((await reply.json()).error.code).toBe('MATCH_PAUSED')
  }
})
