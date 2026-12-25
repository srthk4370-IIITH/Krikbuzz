import { describe, expect, test } from 'vitest'
import type { Ball, Snapshot } from '../lib/types'
import { afterMessage, EMPTY, type MatchState, mergeChat, openOverAfter, resultOf } from './match'

const someone = { id: 1, name: 'A. Rawat' }
const score = (runs: number) => ({
  battingTeam: 'CTC', runs, wickets: 0, overs: '0.1', runRate: 6, target: null, requiredRate: null,
})

function ball(seq: number, more: Partial<Ball> = {}): Ball {
  return {
    type: 'ball', seq, loopNo: 1, innings: 1, over: 3, ball: 1,
    batter: someone, nonStriker: someone, bowler: someone,
    runsBat: 1, extras: 0, extraType: null, wicket: null, score: score(seq),
    shot: null, zone: null,
    commentary: { text: '', source: 'template', voice: 'calm' }, events: [], at: '',
    ...more,
  }
}

function snapshot(latestSeq: number): Snapshot {
  return {
    type: 'snapshot', loopNo: 1, latestSeq, status: 'live', missed: 0, truncated: false,
    score: score(latestSeq), batters: [], bowler: null, nextPrediction: { innings: 1, over: 4 },
  }
}

const play = (state: MatchState, ...messages: (Ball | Snapshot)[]) =>
  messages.reduce(afterMessage, state)
const seqs = (state: MatchState) => state.balls.map((each) => each.seq)

describe('balls', () => {
  test('the first visit, then live balls', () => {
    const state = play(EMPTY, snapshot(10), ball(11), ball(12))
    expect(state.lastSeq).toBe(12)
    expect(state.score?.runs).toBe(12)
    expect(seqs(state)).toEqual([12, 11])
  })

  test('a repeated ball changes nothing', () => {
    const before = play(EMPTY, snapshot(10), ball(11))
    expect(play(before, ball(11))).toBe(before)
  })

  test('after a break the missed balls fill the feed, and the score never goes back', () => {
    const before = play(EMPTY, snapshot(10), ball(11))
    let state = play(before, snapshot(14))
    expect(state.lastSeq).toBe(11) // 12, 13 and 14 are still on their way
    state = play(state, ball(12))
    expect(state.score?.runs).toBe(14)
    state = play(state, ball(13), ball(14), ball(15))
    expect(state.score?.runs).toBe(15)
    expect(seqs(state)).toEqual([15, 14, 13, 12, 11])
  })

  test('a server with a new database starts us again', () => {
    const state = play(EMPTY, snapshot(500), ball(501), snapshot(3))
    expect(state.lastSeq).toBe(3)
    expect(state.balls).toEqual([])
  })
})

test('the result of my guess', () => {
  const over = { loopNo: 1, innings: 1, over: 12, runs: 8, points: { '0-5': 3, '6-10': 10, '11+': 3 } }
  const guess = { innings: 1, over: 12, bucket: '11+', status: 'pending', points: null } as const
  expect(resultOf(over, [guess])).toEqual({ innings: 1, over: 12, runs: 8, guess: '11+', points: 3 })
  expect(resultOf(over, [{ ...guess, over: 11 }, { ...guess, innings: 2 }])).toBeNull()
  expect(resultOf(over, undefined)).toBeNull() // not logged in
})

test('chat: oldest first, and each message once', () => {
  const message = (id: number) => ({ id, user: 'Asha', text: 'Six!', at: '' })
  const chat = mergeChat([message(5)], [message(7), message(6), message(5)])
  expect(chat.map(({ id }) => id)).toEqual([5, 6, 7])
})

test.each([
  ['in an over', ball(1), { innings: 1, over: 4 }],
  ['last over of innings 1', ball(1, { over: 20 }), { innings: 2, over: 1 }],
  ['all out in innings 1', ball(1, { events: ['innings_end'] }), { innings: 2, over: 1 }],
  ['last over of innings 2', ball(1, { innings: 2, over: 20 }), null],
  ['the match is won', ball(1, { innings: 2, events: ['innings_end', 'match_end'] }), null],
])('open over: %s', (_, last, open) => {
  expect(openOverAfter(last)).toEqual(open)
})

test("the AI's line replaces the ready-made one, only for its own ball", () => {
  const state = [ball(1), ball(2)].reduce(afterMessage, { ...EMPTY, lastSeq: 0 })
  const line = { text: 'Gone!', source: 'ai', voice: 'loud' } as const
  const after = afterMessage(state, { type: 'commentary', seq: 1, ...line })
  expect(after.balls.map((one) => one.commentary.source)).toEqual(['template', 'ai'])
  expect(after.balls[1].commentary).toEqual(line)
})

test('catch me up: offered after a break with enough balls, not on the first visit', () => {
  const back = { ...snapshot(30), missed: 18 }
  expect(afterMessage(EMPTY, back).missed).toBeNull()
  const state = { ...EMPTY, lastSeq: 12 }
  expect(afterMessage(state, back).missed).toEqual({ after: 12, upTo: 30 })
  expect(afterMessage(state, { ...back, missed: 2 }).missed).toBeNull()
  // Longer than an hour: the server only has the last part, and we offer that
  expect(afterMessage(state, { ...back, truncated: true }).missed).not.toBeNull()
})
