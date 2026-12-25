import { expect, test, vi } from 'vitest'

// public/push.js runs in the background of the browser, not in our website. Here we give it a
// pretend background ("self"), send it a push message, and look at what it shows

test('step5: a push message becomes a notification', async () => {
  const listeners: Record<string, (event: object) => void> = {}
  const showNotification = vi.fn(async () => {})
  vi.stubGlobal('self', {
    addEventListener: (name: string, run: () => void) => (listeners[name] = run),
    registration: { showNotification },
  })
  const file = '../../public/push.js'
  await import(/* @vite-ignore */ file)

  let waitedFor: unknown
  listeners.push({
    data: { json: () => ({ title: 'WICKET! Rawat 45 (30)', body: 'b Menon' }) },
    waitUntil: (promise: unknown) => (waitedFor = promise),
  })
  expect(showNotification).toHaveBeenCalledWith(
    'WICKET! Rawat 45 (30)',
    expect.objectContaining({ body: 'b Menon', tag: 'wicket' }),
  )
  expect(waitedFor, 'return the promise, or the browser may stop too early').toBeInstanceOf(Promise)
})
