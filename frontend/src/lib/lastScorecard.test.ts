import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { api } from './api'
import { lastScorecard, liveScorecard, timeText } from './lastScorecard'

vi.mock('./api', () => ({ api: vi.fn() }))
const store = new Map<string, string>()

beforeEach(() => {
  store.clear()
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => store.get(key) ?? null,
    setItem: (key: string, text: string) => store.set(key, text),
  })
})
afterEach(() => vi.unstubAllGlobals())

test('the scorecard is there later, with its time', async () => {
  expect(lastScorecard()).toBeNull()
  const card = { innings: [{ number: 1 }] }
  vi.mocked(api).mockResolvedValue(card)
  expect(await liveScorecard()).toBe(card)
  expect(lastScorecard()?.card).toEqual(card)
  expect(Date.now() - lastScorecard()!.at).toBeLessThan(1000)
})

test('no network: the error stays, and so does the last scorecard', async () => {
  store.set('krikbuzz-scorecard', JSON.stringify({ card: { innings: [1] }, at: 5 }))
  vi.mocked(api).mockRejectedValue(new Error('no network'))
  await expect(liveScorecard()).rejects.toThrow()
  expect(lastScorecard()?.at).toBe(5)
})

test('a broken or empty one is not shown', () => {
  for (const text of ['x', '{}', '{"card":{"innings":[]},"at":5}']) {
    store.set('krikbuzz-scorecard', text)
    expect(lastScorecard()).toBeNull()
  }
})

test('the time, and the day if it was not today', () => {
  const at = new Date(2026, 11, 25, 16, 32).getTime()
  expect(timeText(at, at + 60_000)).toBe('4:32 PM')
  expect(timeText(at, at + 86_400_000)).toBe('25 Dec, 4:32 PM')
})
