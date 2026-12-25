import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { watchFan } from './watching'

const MINUTE = 60_000
const changed = vi.fn()
let page: EventTarget & { visibilityState: string }
let stop: () => void

function show(state: 'visible' | 'hidden') {
  page.visibilityState = state
  page.dispatchEvent(new Event('visibilitychange'))
}
const move = () => window.dispatchEvent(new Event('pointermove'))

beforeEach(() => {
  vi.useFakeTimers()
  vi.stubGlobal('window', new EventTarget())
  page = Object.assign(new EventTarget(), { visibilityState: 'visible' })
  vi.stubGlobal('document', page)
  changed.mockClear()
  stop = watchFan(changed)
})

afterEach(() => {
  stop()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

test('a hidden tab stops counting at once, and counts again when it is back', () => {
  show('hidden')
  expect(changed.mock.calls).toEqual([[false]])
  show('visible')
  expect(changed.mock.calls).toEqual([[false], [true]])
})

test('10 minutes without a touch, then one move', () => {
  vi.advanceTimersByTime(9 * MINUTE)
  move() // the 10 minutes begin again
  vi.advanceTimersByTime(9 * MINUTE)
  expect(changed).not.toHaveBeenCalled()
  vi.advanceTimersByTime(MINUTE)
  expect(changed.mock.calls).toEqual([[false]])
  move()
  move()
  expect(changed.mock.calls).toEqual([[false], [true]])
  vi.advanceTimersByTime(10 * MINUTE)
  expect(changed).toHaveBeenLastCalledWith(false) // idle a second time
})

test('a long time in a hidden tab, then back: the full 10 minutes again', () => {
  show('hidden')
  vi.advanceTimersByTime(30 * MINUTE)
  show('visible')
  vi.advanceTimersByTime(9 * MINUTE)
  expect(changed.mock.calls).toEqual([[false], [true]])
})

test('after stop, nothing is reported', () => {
  stop()
  show('hidden')
  vi.advanceTimersByTime(20 * MINUTE)
  expect(changed).not.toHaveBeenCalled()
})
