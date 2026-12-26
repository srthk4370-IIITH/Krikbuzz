import { expect, test } from 'vitest'
import { ballText, floatingNow } from './floating'
import { wordsOf } from './language'
import type { Ball, Commentary, Score } from './types'

const rawat = { id: 1, name: 'Arjun Rawat' }
const bose = { id: 2, name: 'Ishaan Bose' }
const score = { battingTeam: 'CTC', runs: 7, wickets: 0, overs: '0.3', runRate: 14, target: null, requiredRate: null } as Score
const ball = (seq: number, more = {}) =>
  ({
    seq, loopNo: 3, innings: 1, over: 1, ball: seq, batter: rawat, nonStriker: bose, bowler: bose,
    runsBat: 1, extras: 0, extraType: null, wicket: null, events: [], ...more,
  }) as unknown as Ball

test('what floats: score, batters, this over, and a word for a big ball', () => {
  const balls = [ball(3, { runsBat: 4 }), ball(2, { batter: bose, runsBat: 2 }), ball(1)]
  expect(floatingNow({ score, balls, batters: [bose, rawat] })).toEqual({
    title: 'CTC 7/0', overs: '0.3', situation: 'Run rate 14.00',
    batters: [{ name: 'Rawat', runs: 5, balls: 2 }, { name: 'Bose', runs: 2, balls: 1 }],
    over: [{ text: '1', kind: 'run' }, { text: '2', kind: 'run' }, { text: '4', kind: 'four' }],
    flash: { word: 'Four', kind: 'four' },
  })
})

test('a chase, and nothing yet', () => {
  const now = floatingNow({ score: { ...score, target: 165 }, balls: [ball(1)], batters: [] })
  expect([now?.situation, now?.flash]).toEqual(['Needs 158 to win', null])
  expect(floatingNow({ score: { ...score, target: 5 }, balls: [ball(1)], batters: [] })?.situation).toBe('Target reached')
  expect(floatingNow({ score: null, balls: [], batters: [] })).toBeNull()
})

test('before the first ball there is no over', () => {
  expect(floatingNow({ score, balls: [], batters: [rawat] })?.over).toEqual([])
})

test('a ball in a few letters', () => {
  expect(ballText(ball(1, { extraType: 'wide', runsBat: 0, extras: 1 }))).toBe('Wd')
  expect(ballText(ball(1, { extraType: 'noball', runsBat: 4, extras: 1 }))).toBe('5Nb')
})

test('the fan picks the language, and an old ball has only English', () => {
  const line: Commentary = { text: 'Four!', hinglish: 'Chauka!', source: 'ai', voice: 'loud' }
  expect([wordsOf(line, 'english'), wordsOf(line, 'hinglish')]).toEqual(['Four!', 'Chauka!'])
  expect(wordsOf({ ...line, hinglish: undefined }, 'hinglish')).toBe('Four!')
})
