import { expect, test } from 'vitest'
import { moments, momentText } from './catchup'
import type { Ball } from './types'

const person = (name: string) => ({ id: 1, name })
const ball = (seq: number, events: string[] = [], more = {}) =>
  ({
    seq, events, loopNo: 3, innings: 1, batter: person('Arjun Rawat'), bowler: person('Bose'),
    runsBat: 0, wicket: null, ...more,
  }) as unknown as Ball
const seqs = (balls: Ball[]) => balls.map((one) => one.seq)

test('only the big moments, in their order', () => {
  expect(seqs(moments([ball(1), ball(2, ['six']), ball(3), ball(4, ['wicket'])]))).toEqual([2, 4])
})

test('too many: fours go first, and never the wickets', () => {
  const fours = Array.from({ length: 20 }, (_, place) => ball(place + 2, ['four']))
  const found = seqs(moments([ball(1, ['wicket']), ...fours, ball(30, ['innings_end'])]))
  expect(found).toHaveLength(12)
  expect([found[0], found.at(-1)]).toEqual([1, 30])
  expect(found[1]).toBe(12) // the newest fours stay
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
  expect(momentText(ball(1, ['six', 'match_end']))).toBe('Match 3 is over')
})
