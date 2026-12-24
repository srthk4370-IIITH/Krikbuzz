import { expect, test } from 'vitest'
import { shotOf } from './shots'
import { ballsLeft, batting, bowling, inningsBalls } from './stats'
import type { Ball } from './types'

const person = (id: number) => ({ id, name: `P${id}` })
/** Newest first in the store, so the tests turn this around. */
const over = [
  { runsBat: 4 },
  { extras: 1, extraType: 'wide' },
  { runsBat: 1, extras: 1, extraType: 'noball' },
  { wicket: { type: 'runout' } },
  { wicket: { type: 'bowled' } },
].map(
  (more, place) =>
    ({
      seq: 100 + place, loopNo: 3, innings: 1, over: 1, ball: place + 1,
      batter: person(1), bowler: person(9), runsBat: 0, extras: 0, extraType: null, wicket: null,
      zone: null, ...more,
    }) as unknown as Ball,
)
const feed = over.toReversed()

test('batting: a wide is not faced, a no-ball is', () => {
  expect(batting(over, 1)).toEqual({ runs: 5, balls: 4 })
})

test('bowling: extras count against the bowler, a run out is not theirs', () => {
  expect(bowling(over, 9)).toEqual({ runs: 7, wickets: 1, overs: '0.3' })
})

test('without the first ball, or with a hole, we do not count', () => {
  expect(inningsBalls(feed, 3, 1)).toEqual(over)
  expect(inningsBalls(feed.slice(0, 3), 3, 1)).toBeNull()
  expect(inningsBalls(feed.filter((ball) => ball.seq !== 102), 3, 1)).toBeNull()
  expect(inningsBalls(feed, 3, 2)).toBeNull()
})

test('balls left', () => {
  expect([ballsLeft('0.0'), ballsLeft('12.3'), ballsLeft('20.0')]).toEqual([120, 45, 0])
})

test('shots: a six lands behind the boundary, a four on it, and always at the same place', () => {
  const far = (more: object) => {
    const { x, y } = shotOf({ ...over[0], ...more } as Ball)
    return Math.hypot(x, y)
  }
  expect(far({ zone: 3, runsBat: 6 })).toBeGreaterThan(1.1)
  expect(far({ zone: 3, runsBat: 4 })).toBeCloseTo(1)
  expect(shotOf({ ...over[0], zone: 5 })).toEqual(shotOf({ ...over[0], zone: 5 }))
  expect(shotOf(over[4])).toMatchObject({ kind: 'wicket', region: null })
})
