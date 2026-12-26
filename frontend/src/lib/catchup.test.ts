import { expect, test } from 'vitest'
import { ENOUGH, moments, momentText, MOST } from './catchup'
import type { Ball } from './types'

const person = (name: string) => ({ id: 1, name })
const ball = (seq: number, events: string[] = [], more = {}) =>
  ({
    seq, events, loopNo: 3, innings: 1, batter: person('Arjun Rawat'), bowler: person('Bose'),
    runsBat: 0, extras: 0, wicket: null, ...more,
  }) as unknown as Ball
const seqs = (balls: Ball[]) => balls.map((one) => one.seq)

test('only the big moments, in their order', () => {
  expect(seqs(moments([ball(1), ball(2, ['six']), ball(3), ball(4, ['wicket'])]))).toEqual([2, 4])
})

const many = (from: number, count: number, event: string) =>
  Array.from({ length: count }, (_, place) => ball(from + place, [event]))
const count = (balls: Ball[], event: string) =>
  balls.filter((one) => one.events.includes(event)).length

test('step 1: a long break has sixes and fours too, not only wickets', () => {
  const missed = [
    ...many(1, 20, 'six'), ...many(21, 20, 'four'), ball(41, ['fifty']), ...many(42, 15, 'wicket'),
    ball(57, ['innings_end']), ball(58, ['match_end']),
  ]
  const found = moments(missed)
  expect(found).toHaveLength(MOST)
  expect(['wicket', 'fifty', 'six', 'four'].map((event) => count(found, event))).toEqual([4, 1, 3, 2])
  expect(seqs(found).slice(0, 3)).toEqual([18, 19, 20]) // the newest of them, oldest first
})

test('step 2: free places go to other big balls', () => {
  const found = moments([ball(1, ['wicket']), ...many(2, 20, 'four'), ball(30, ['innings_end'])])
  expect(found).toHaveLength(MOST)
  expect(count(found, 'four')).toBe(10)
  expect(seqs(found)[1]).toBe(12) // the newest fours
})

test('step 3: a quiet spell gets some runs, and never a dot ball', () => {
  const quiet = Array.from({ length: 20 }, (_, place) => ball(place + 2, [], { runsBat: place % 2 }))
  const found = moments([ball(1, ['wicket']), ...quiet])
  expect(found).toHaveLength(ENOUGH)
  expect(found[0].seq).toBe(1)
  expect(found.slice(1).every((one) => one.runsBat === 1)).toBe(true)
  expect(seqs(moments([ball(1), ball(2, [], { extras: 1 })]))).toEqual([2]) // a wide counts
})

test('nothing big: the last six', () => {
  const quiet = Array.from({ length: 9 }, (_, place) => ball(place + 1))
  expect(seqs(moments(quiet))).toEqual([4, 5, 6, 7, 8, 9])
  expect(moments([])).toEqual([])
})

test('in words', () => {
  expect(momentText(ball(1, ['six'], { runsBat: 6 }))).toBe('Rawat hits a six')
  expect(momentText(ball(1, ['wicket'], { wicket: { playerOut: person('Imran Qureshi') } }))).toBe(
    'Qureshi is out',
  )
  expect(momentText(ball(1, [], { runsBat: 1 }))).toBe('Rawat takes a single')
  expect(momentText(ball(1, [], { extras: 1, extraType: 'wide' }))).toBe('A wide from Bose')
  expect(momentText(ball(1, ['six', 'match_end']))).toBe('Match 3 is over')
})
