import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { chatReply, connectionLost, sendChat } from './chat'
import { sendToServer } from './socket'

vi.mock('./socket', () => ({ sendToServer: vi.fn(() => true) }))
const send = vi.mocked(sendToServer)
const message = { id: 991, user: 'Asha', text: 'Six!', at: '' }
const post = vi.fn(async () => new Response(JSON.stringify({ message }), { status: 201 }))
const lastRef = () => (send.mock.lastCall![0] as { ref: number }).ref

beforeEach(() => {
  vi.useFakeTimers()
  vi.stubGlobal('fetch', post)
  send.mockClear().mockReturnValue(true)
  post.mockClear()
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

test('through the socket, and each answer finds its own message', async () => {
  const first = sendChat('Six!')
  const ref = lastRef()
  const second = sendChat('Rude')
  chatReply({ type: 'chat_error', ref: lastRef(), status: 422, code: 'ABUSIVE_CONTENT', message: 'No.' })
  chatReply({ type: 'chat_sent', ref, message })
  await expect(first).resolves.toEqual(message)
  await expect(second).rejects.toMatchObject({ status: 422, message: 'No.' })
  expect(post).not.toHaveBeenCalled()
})

test('a closed socket: with a POST', async () => {
  send.mockReturnValue(false)
  await expect(sendChat('Six!')).resolves.toEqual(message)
  expect(post).toHaveBeenCalledOnce()
})

test('the connection breaks before the answer: no second try, or it could be there twice', async () => {
  const sent = sendChat('Six!')
  connectionLost()
  await expect(sent).rejects.toMatchObject({ code: 'NO_ANSWER' })
  expect(post).not.toHaveBeenCalled()
})

test('no answer in 8 seconds', async () => {
  const sent = expect(sendChat('Six!')).rejects.toMatchObject({ code: 'NO_ANSWER' })
  await vi.advanceTimersByTimeAsync(8_000)
  await sent
})
