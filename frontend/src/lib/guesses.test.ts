import { expect, test } from 'vitest'
import { bucketOf, guessText, overSoFar, pastOvers, streak } from './guesses'
import type { Ball, Prediction } from './types'

/** One over, newest first, as in the store. */
const over = (number: number, runs: number[], ended = true) =>
  runs
    .map((runsBat, place) => ({
      loopNo: 1, innings: 1, over: number, ball: place + 1, runsBat, extras: 0,
      events: ended && place === runs.length - 1 ? ['over_end'] : [],
    }))
    .reverse() as unknown as Ball[]
const feed = [...over(3, [4, 0], false), ...over(2, [6, 6, 0, 0, 0, 0]), ...over(1, [1, 0, 0, 0, 0, 0])]

test('the groups', () => {
  expect([0, 5, 6, 10, 11, 30].map(bucketOf)).toEqual(['0-5', '0-5', '6-10', '6-10', '11+', '11+'])
})

test('an over: so far, ended, and with its beginning missing', () => {
  expect(overSoFar(feed, 1, 1, 3)).toEqual({ runs: 4, ended: false })
  expect(overSoFar(feed, 1, 1, 2)).toEqual({ runs: 12, ended: true })
  expect(overSoFar(feed.slice(0, 4), 1, 1, 2)).toBeNull()
  expect(overSoFar(feed, 1, 1, 9)).toBeNull()
})

test('the overs before this one', () => {
  expect(pastOvers(feed, 1)).toEqual({ '0-5': 1, '6-10': 0, '11+': 1 })
  expect(pastOvers(feed, 2)).toEqual({ '0-5': 0, '6-10': 0, '11+': 0 })
})

test('is my guess still right?', () => {
  expect(guessText('6-10', 4)).toEqual({ text: '2 more and you are there', good: false })
  expect(guessText('6-10', 7)).toEqual({ text: 'Right so far. At most 3 more', good: true })
  expect(guessText('6-10', 11).text).toBe('Gone past your guess')
  expect(guessText('11+', 25).good).toBe(true)
})

test('right ones in a row, from the newest. Waiting and void ones are skipped', () => {
  const rows = (...points: (number | null)[]) =>
    points.map((one) => ({ status: one === null ? 'pending' : 'scored', points: one })) as Prediction[]
  expect(streak(rows(null, 10, 10, 3, 10))).toBe(2)
  expect(streak(rows(0, 10))).toBe(0)
  expect(streak(rows(10, 10))).toBe(2)
  expect(streak([])).toBe(0)
})
