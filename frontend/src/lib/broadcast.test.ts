import { expect, test } from 'vitest'
import { graphicFor, howOut, type Line, lineOnAir, partnership, seasonOf } from './broadcast'
import type { Ball } from './types'

const person = (id: number, name: string) => ({ id, name })
const rawat = person(1, 'Arjun Rawat')
const bose = person(2, 'Ishaan Bose')
const menon = person(9, 'Kabir Menon')
const score = { battingTeam: 'CTC', runs: 60, wickets: 1, overs: '6.0', runRate: 10, target: null, requiredRate: null }

/** Whole overs of singles, then changes to the last ball. Newest first, as in the store. */
function feed(overs: number, more: Partial<Ball> = {}): Ball[] {
  const balls = Array.from({ length: overs * 6 }, (_, place) => ({
    seq: place + 1, loopNo: 3, innings: 1, over: Math.floor(place / 6) + 1, ball: (place % 6) + 1,
    batter: rawat, nonStriker: bose, bowler: menon, runsBat: 1, extras: 0, extraType: null,
    wicket: null, score, events: place % 6 === 5 ? ['over_end'] : [],
    commentary: { text: `ball ${place + 1}`, source: 'template', voice: 'calm' },
  })) as unknown as Ball[]
  Object.assign(balls.at(-1)!, more)
  return balls.reverse()
}
const wicket = { type: 'caught', playerOut: rawat, fielder: bose }

test('the end of a match and of an innings come first', () => {
  expect(graphicFor(feed(2, { events: ['wicket', 'innings_end', 'match_end'], wicket }))).toEqual({
    kind: 'result', loopNo: 3,
  })
  expect(graphicFor(feed(2, { events: ['innings_end'] }))?.kind).toBe('break')
})

test('a wicket: who, how, and which two were batting', () => {
  expect(graphicFor(feed(2, { wicket, runsBat: 0, events: ['wicket', 'over_end'] }))).toEqual({
    kind: 'out', player: rawat, how: 'c Bose b Menon', runs: 11, balls: 12,
    pair: [1, 2],
  })
})

test('a partnership starts after the last wicket, and wides are no balls faced', () => {
  const balls = feed(2).reverse()
  balls[3].wicket = wicket
  balls[5].extraType = 'wide'
  expect(partnership(balls)).toEqual({ runs: 8, balls: 7 })
})

test('after an over: numbers, the pair, a duel. Never in the middle of an over', () => {
  expect(graphicFor(feed(6))).toMatchObject({
    kind: 'numbers',
    items: [
      { label: 'run rate', value: '10.00' },
      { label: 'in the last 5', value: '30/0' },
      { label: 'on course for', value: '200' },
    ],
  })
  expect(graphicFor(feed(8))).toMatchObject({ title: 'Rawat and Bose together' })
  expect(graphicFor(feed(2))?.kind).toBe('over') // 12 runs together: too few to talk about
  expect(graphicFor(feed(4))?.kind).toBe('duel')
  expect(graphicFor(feed(5))).toEqual({ kind: 'over', innings: 1, over: 5, runs: 6, wickets: 0 })
  expect(graphicFor(feed(6, { events: [] }))).toBeNull()
})

test('somebody who came in the middle of an innings gets no wrong numbers', () => {
  expect(graphicFor(feed(6).slice(0, 20))).toBeNull()
})

test('how somebody got out', () => {
  const text = (type: string, fielder: object | null) =>
    howOut({ ...feed(1)[0], wicket: { type, playerOut: rawat, fielder } } as Ball)
  expect(text('bowled', null)).toBe('b Menon')
  expect(text('lbw', null)).toBe('lbw b Menon')
  expect(text('stumped', bose)).toBe('st Bose b Menon')
  expect(text('runout', bose)).toBe('run out (Bose)')
})

test('the commentator: without the AI, the line of every ball', () => {
  expect(lineOnAir(null, feed(1), 0)?.text).toBe('ball 6')
  expect(lineOnAir(null, [], 0)).toBeNull()
})

test("the commentator: an AI line stays 5 seconds, unless something big happens", () => {
  const ai = (balls: Ball[], seq: number) =>
    balls.map((ball) =>
      ball.seq === seq ? { ...ball, commentary: { ...ball.commentary, text: `AI ${seq}`, source: 'ai' as const } } : ball,
    )
  const first = lineOnAir(null, ai(feed(1), 5), 0) as Line
  expect(first.text).toBe('AI 5')
  const later = ai(ai(feed(2), 5), 11)
  expect(lineOnAir(first, later, 2000)).toBe(first)
  expect(lineOnAir(first, later, 5000)?.text).toBe('AI 11')
  const six = ai(feed(2, { events: ['six'] }), 5)
  const now = lineOnAir(first, six, 100)
  expect(now?.text).toBe('ball 12')
  expect(lineOnAir(now, six, 9000)).toBe(now) // not back to the older AI line
  expect(lineOnAir(now, ai(six, 12), 500)?.text).toBe('AI 12')
})

test('match 39 is match 3 of season 7', () => {
  expect(seasonOf(39)).toEqual({ season: 7, match: 3 })
  expect(seasonOf(1)).toEqual({ season: 1, match: 1 })
  expect(seasonOf(12)).toEqual({ season: 2, match: 6 })
})
