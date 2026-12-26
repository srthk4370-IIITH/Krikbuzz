import { batting, inningsBalls } from './stats'
import type { Ball, Commentary, Person } from './types'

// The match page works like a TV broadcast. The header, the score and the commentator are always
// there. Everything in this file comes when something happens, stays for some seconds, and goes.
// Often there is nothing, on purpose: then the ground is what you look at.

export type Graphic =
  | { kind: 'result'; loopNo: number }
  | { kind: 'preview' }
  | { kind: 'break'; team: string; score: Ball['score'] }
  | { kind: 'out'; player: Person; how: string; runs: number; balls: number; pair: number[] }
  | { kind: 'milestone'; player: Person; runs: number; balls: number; fours: number; sixes: number }
  | { kind: 'over'; innings: number; over: number; runs: number; wickets: number }
  | { kind: 'numbers'; title: string; items: { label: string; value: string }[] }
  | { kind: 'duel'; batter: Person; bowler: Person }

/** How long each one stays, in ms. Also its weight: a longer one is never pushed out by a shorter. */
export const STAYS: Record<Graphic['kind'], number> = {
  result: 20_000,
  break: 20_000,
  preview: 10_000,
  out: 10_000, // the next batter comes in after 3 of them
  milestone: 8_000,
  numbers: 7_000,
  duel: 7_000,
  over: 6_000,
}

export type Together = { runs: number; balls: number }

/** The runs of the two at the crease since the last wicket. innings: oldest first, as in stats.ts */
export function partnership(innings: Ball[]): Together {
  const lastWicket = innings.slice(0, -1).findLastIndex((ball) => ball.wicket)
  const mine = innings.slice(lastWicket + 1)
  return {
    runs: mine.reduce((sum, ball) => sum + ball.runsBat + ball.extras, 0),
    balls: mine.filter((ball) => ball.extraType !== 'wide').length,
  }
}

const last = ({ name }: Person) => name.split(' ').at(-1)!

/** As on a scorecard: "c Bose b Menon". */
export function howOut({ wicket, bowler }: Ball): string {
  const fielder = wicket?.fielder ? last(wicket.fielder) : ''
  switch (wicket?.type) {
    case 'caught':
      return `c ${fielder} b ${last(bowler)}`
    case 'stumped':
      return `st ${fielder} b ${last(bowler)}`
    case 'lbw':
      return `lbw b ${last(bowler)}`
    case 'runout':
      return fielder ? `run out (${fielder})` : 'run out'
    default:
      return `b ${last(bowler)}`
  }
}

/** What to show after this ball, the newest one. balls: the feed, newest first. */
export function graphicFor(balls: Ball[]): Graphic | null {
  const ball = balls[0]
  if (ball.events.includes('match_end')) return { kind: 'result', loopNo: ball.loopNo }
  if (ball.events.includes('innings_end')) {
    return { kind: 'break', team: ball.score.battingTeam, score: ball.score }
  }
  const innings = inningsBalls(balls, ball.loopNo, ball.innings)
  if (!innings) return null // we came in the middle, so we can't count

  if (ball.wicket) {
    const player = ball.wicket.playerOut
    const pair = [ball.batter.id, ball.nonStriker.id]
    return { kind: 'out', player, how: howOut(ball), ...batting(innings, player.id), pair }
  }
  if (ball.events.includes('fifty') || ball.events.includes('hundred')) {
    const mine = innings.filter((one) => one.batter.id === ball.batter.id)
    const count = (runs: number) => mine.filter((one) => one.runsBat === runs).length
    const numbers = batting(innings, ball.batter.id)
    return { kind: 'milestone', player: ball.batter, ...numbers, fours: count(4), sixes: count(6) }
  }
  if (!ball.events.includes('over_end')) return null

  // Every second over the over itself, and in between something to think about
  if (ball.over % 6 === 0) return numbersAfter(ball, innings)
  if (ball.over % 6 === 4) return { kind: 'duel', batter: ball.batter, bowler: ball.bowler }
  const { runs, balls: faced } = partnership(innings)
  if (ball.over % 6 === 2 && runs >= 15) {
    return {
      kind: 'numbers',
      title: `${last(ball.batter)} and ${last(ball.nonStriker)} together`,
      items: [
        { label: 'runs', value: String(runs) },
        { label: 'balls', value: String(faced) },
        { label: 'an over', value: ((runs * 6) / Math.max(faced, 1)).toFixed(1) },
      ],
    }
  }
  const mine = innings.filter((one) => one.over === ball.over)
  return {
    kind: 'over',
    innings: ball.innings,
    over: ball.over,
    runs: mine.reduce((sum, one) => sum + one.runsBat + one.extras, 0),
    wickets: mine.filter((one) => one.wicket).length,
  }
}

function numbersAfter(ball: Ball, innings: Ball[]): Graphic {
  const { runs, runRate, target, requiredRate } = ball.score
  const items = [{ label: 'run rate', value: runRate.toFixed(2) }]
  if (ball.over > 5) {
    const recent = innings.filter((one) => one.over > ball.over - 5)
    const sum = recent.reduce((total, one) => total + one.runsBat + one.extras, 0)
    const wickets = recent.filter((one) => one.wicket).length
    items.push({ label: 'in the last 5', value: `${sum}/${wickets}` })
  }
  if (target === null) {
    items.push({ label: 'on course for', value: String(Math.round(runs + runRate * (20 - ball.over))) })
  } else {
    items.push({ label: 'needed an over', value: requiredRate?.toFixed(2) ?? '–' })
  }
  return { kind: 'numbers', title: `After ${ball.over} overs`, items }
}

// ---------- The commentator ----------

export type Line = Commentary & { seq: number }

const HOLD = 5_000 // ms that an AI line stays, so that you can read it
const BIG = ['wicket', 'six', 'four', 'fifty', 'hundred', 'innings_end', 'match_end']

/** Which line is on air. The AI's line comes a second or two after its ball: shown only until the
    next ball, nobody could read it. So it holds, and only a big moment cuts it short.
    shownFor: ms since the line changed. */
export function lineOnAir(now: Line | null, balls: Ball[], shownFor: number): Line | null {
  const newest = balls[0]
  if (!newest) return null
  const line = (ball: Ball): Line => ({ seq: ball.seq, ...ball.commentary })
  const recent = balls.slice(0, 10)
  const ai = recent.find((ball) => ball.commentary.source === 'ai')
  const big = newest.events.some((event) => BIG.includes(event))

  if (!ai) return line(newest) // the AI is off: every ball has its ready-made line
  if (big && newest.seq !== now?.seq) return line(newest)
  if (now && now.seq === ai.seq && now.source === 'ai') return now // nothing newer from the AI yet
  if (now?.source === 'ai' && shownFor < HOLD) return now
  // Don't go back in time: after a six comes the AI's line about the six, not the one before
  return now && ai.seq < now.seq ? now : line(ai)
}

/** Match 39 is match 3 of season 7. The same sum as in backend/app/engine/fixtures.py */
export const seasonOf = (loopNo: number) => ({
  season: Math.floor((loopNo - 1) / 6) + 1,
  match: ((loopNo - 1) % 6) + 1,
})
