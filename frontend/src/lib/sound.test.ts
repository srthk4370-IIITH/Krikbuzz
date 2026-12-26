import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { shout, shoutFor, useSound, voiceArrived } from './sound'
import type { Ball } from './types'

const ball = (seq: number, events: string[], type?: string) =>
  ({ seq, events, wicket: type ? { type } : null }) as unknown as Ball

const recorded = Object.keys(import.meta.glob('/public/shouts/*.mp3', { query: '?url' }))

test('which shout', () => {
  expect(shoutFor(ball(1, []))).toBeNull()
  expect(shoutFor(ball(6, ['six']))).toBe('/shouts/six-1.mp3')
  expect(shoutFor(ball(6, ['six', 'fifty']))).toBe('/shouts/fifty-1.mp3')
  expect(shoutFor(ball(7, ['wicket'], 'runout'))).toBe('/shouts/runout-2.mp3')
})

test('every shout has its file', () => {
  const kinds = ['bowled', 'caught', 'lbw', 'runout', 'stumped'].map((type) => [type, ['wicket']] as const)
  for (let seq = 0; seq < 12; seq++) {
    const files = [
      ...kinds.map(([type, events]) => shoutFor(ball(seq, [...events], type))),
      ...['hundred', 'fifty', 'six', 'four'].map((event) => shoutFor(ball(seq, [event]))),
    ]
    for (const file of files) expect(recorded).toContain(`/public${file}`)
  }
})

// ---------- Live or recorded ----------

const played: string[] = []
let page = { visibilityState: 'visible' }

beforeEach(async () => {
  vi.useFakeTimers()
  page = { visibilityState: 'visible' }
  vi.stubGlobal('document', page)
  vi.stubGlobal('fetch', async (file: string) => ({ ok: file !== broken, blob: async () => file }))
  vi.spyOn(URL, 'createObjectURL').mockImplementation((blob) => blob as unknown as string)
  vi.stubGlobal('Audio', class {
    src = ''
    paused = true
    play = async () => void played.push(this.src)
    pause() {}
  })
  useSound.setState({ on: false })
  useSound.getState().toggle()
  await vi.advanceTimersByTimeAsync(0)
  played.length = 0
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})
const wait = (ms = 0) => vi.advanceTimersByTimeAsync(ms)
const broken = '/api/matches/demo/voice/99'

test('the live shout, when it comes', async () => {
  shout(ball(100, ['six']), false)
  await wait()
  expect(played).toEqual([])
  voiceArrived(100, 17)
  await wait(5000)
  expect(played).toEqual(['/api/matches/demo/voice/17'])
})

test('it can be here before the ball', async () => {
  voiceArrived(101, 18)
  shout(ball(101, ['six']), false)
  await wait()
  expect(played).toEqual(['/api/matches/demo/voice/18'])
})

test('a recording at once if the server has none, and later if it says nothing', async () => {
  shout(ball(102, ['six']), false)
  voiceArrived(102, null)
  await wait()
  expect(played).toEqual(['/shouts/six-1.mp3'])
  shout(ball(103, ['four']), false)
  await wait(3400)
  expect(played).toHaveLength(1)
  await wait(200)
  expect(played[1]).toBe('/shouts/four-2.mp3')
})

test('a live shout that does not load: the recording', async () => {
  shout(ball(106, ['four']), false)
  voiceArrived(106, 99)
  await wait()
  expect(played).toEqual(['/shouts/four-5.mp3'])
})

test('a hidden tab does not wait, a replay finds the live shout again, and off is off', async () => {
  page.visibilityState = 'hidden'
  shout(ball(104, ['four']), false)
  await wait()
  expect(played).toEqual(['/shouts/four-3.mp3'])
  shout(ball(100, ['six']), true)
  await wait()
  expect(played[1]).toBe('/api/matches/demo/voice/17')
  useSound.setState({ on: false })
  shout(ball(105, ['six']), false)
  await wait()
  expect(played).toHaveLength(2)
})
