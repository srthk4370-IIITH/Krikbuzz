import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { connect } from './socket'

/** A WebSocket we control. */
class FakeSocket {
  static all: FakeSocket[] = []
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  url: string
  closed = false
  constructor(url: string) {
    this.url = url
    FakeSocket.all.push(this)
  }
  close() {
    this.closed = true
  }
  send(message: object) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }
}

let seq: number | null
let stop: () => void
const connection = vi.fn()
const newest = () => FakeSocket.all.at(-1)!

beforeEach(() => {
  vi.useFakeTimers()
  vi.spyOn(Math, 'random').mockReturnValue(0.5) // the wait is then exactly 1, 2, 4... seconds
  vi.stubGlobal('WebSocket', FakeSocket)
  vi.stubGlobal('location', { protocol: 'http:', host: 'test' })
  vi.stubGlobal('window', new EventTarget())
  vi.stubGlobal('document', Object.assign(new EventTarget(), { visibilityState: 'visible' }))
  FakeSocket.all = []
  connection.mockClear()
  seq = null
  stop = connect({ lastSeq: () => seq, onMessage: () => {}, onConnection: connection })
})

afterEach(() => {
  stop()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

test('the first time without since, after a break with it', () => {
  expect(newest().url).toBe('ws://test/ws?matchId=demo')
  seq = 812
  newest().onclose!()
  expect(connection).toHaveBeenLastCalledWith(false)
  vi.advanceTimersByTime(1000)
  expect(newest().url).toBe('ws://test/ws?matchId=demo&since=812')
})

test('waits longer each time, at most 15 seconds, and starts again after a good connection', () => {
  for (const wait of [1000, 2000, 4000, 8000, 15000, 15000]) {
    const count = FakeSocket.all.length
    newest().onclose!()
    vi.advanceTimersByTime(wait - 1)
    expect(FakeSocket.all).toHaveLength(count)
    vi.advanceTimersByTime(1)
    expect(FakeSocket.all).toHaveLength(count + 1)
  }
  newest().send({ type: 'status', status: 'live' })
  const count = FakeSocket.all.length
  newest().onclose!()
  vi.advanceTimersByTime(1000)
  expect(FakeSocket.all).toHaveLength(count + 1)
})

test('10 seconds of silence means the connection is dead', () => {
  newest().send({ type: 'heartbeat', latestSeq: 0 })
  vi.advanceTimersByTime(9_999)
  expect(newest().closed).toBe(false)
  vi.advanceTimersByTime(1)
  expect(FakeSocket.all[0].closed).toBe(true)
})

test('a heartbeat that is ahead of us makes us ask for the missing balls', () => {
  seq = 812
  newest().send({ type: 'heartbeat', latestSeq: 812 })
  expect(FakeSocket.all).toHaveLength(1)
  newest().send({ type: 'heartbeat', latestSeq: 813 })
  expect(newest().url).toContain('since=812')
})

test('back online: reconnects at once', () => {
  newest().onclose!()
  window.dispatchEvent(new Event('online'))
  expect(FakeSocket.all).toHaveLength(2)
})

test('after stop, nothing happens any more', () => {
  stop()
  vi.advanceTimersByTime(60_000)
  expect(FakeSocket.all).toHaveLength(1)
})
