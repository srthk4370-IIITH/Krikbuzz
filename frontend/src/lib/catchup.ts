import type { Ball } from './types'

// "Catch me up": what a fan missed while the tab was hidden, closed, or without a network.
// The newest ball they really saw is kept in this browser, so it survives a reload.

const KEY = 'krikbuzz-seen'
export const WORTH_IT = 12 // balls, half a minute. Fewer: no need to offer anything
export const MOST = 12 // moments in one replay, about 15 seconds
export const ENOUGH = 8 // fewer big ones than this: some runs are shown too

export function lastSeen(): number | null {
  return Number(localStorage.getItem(KEY)) || null
}

export function saveSeen(seq: number) {
  try {
    localStorage.setItem(KEY, String(seq))
  } catch {
    // No storage: then there is no offer after a reload
  }
}

// Every kind has its own places, the most important first. So ten wickets can't push out every six.
// Together they are MOST
const KINDS = [
  { events: ['match_end', 'innings_end'], places: 2 },
  { events: ['wicket'], places: 4 },
  { events: ['hundred', 'fifty'], places: 1 },
  { events: ['six'], places: 3 },
  { events: ['four'], places: 2 },
]

/** Its place in KINDS. -1: nothing big. A wicket that ends the innings counts as the end. */
const rank = (ball: Ball) =>
  KINDS.findIndex(({ events }) => events.some((event) => ball.events.includes(event)))

/** The last `count` of these balls, newest first. */
export function newest(balls: Ball[], count: number): Ball[] {
  return balls.toSorted((a, b) => b.seq - a.seq).slice(0, Math.max(count, 0))
}

/** The balls worth showing, oldest first. Nothing happened at all: simply the last few. */
export function moments(balls: Ball[]): Ball[] {
  const kept: Ball[] = []
  const notKept = () => balls.filter((ball) => !kept.includes(ball))

  // READ: every kind gets its own places. `kind` is a number, 0 to 4, the same one rank(ball) gives.
  // push() takes single things, so the three dots open the list
  KINDS.forEach(({ places }, kind) => {
    kept.push(...newest(balls.filter((ball) => rank(ball) === kind), places))
  })

  // READ: only 1 wicket, but 9 sixes? Then places are free, and other big balls get them. If none
  // is free, MOST - kept.length is 0, and newest() gives nothing
  const big = notKept().filter((ball) => rank(ball) >= 0)
  kept.push(...newest(big, MOST - kept.length))

  // READ: a quiet spell. Fewer than ENOUGH moments: fill up with balls that made runs. With 10
  // moments this is 8 - 10 = -2, and newest() treats that like 0
  const runs = notKept().filter((ball) => ball.runsBat + ball.extras > 0)
  kept.push(...newest(runs, ENOUGH - kept.length))

  if (kept.length === 0) return balls.slice(-6)
  return kept.sort((a, b) => a.seq - b.seq)
}

/** One moment in a few words. */
export function momentText(ball: Ball): string {
  const last = (name: string) => name.split(' ').at(-1)
  const batter = last(ball.batter.name)
  if (ball.events.includes('match_end')) return `Match ${ball.loopNo} is over`
  if (ball.events.includes('innings_end')) return `End of innings ${ball.innings}`
  if (ball.wicket) return `${last(ball.wicket.playerOut.name)} is out`
  if (ball.events.includes('hundred')) return `A hundred for ${batter}`
  if (ball.events.includes('fifty')) return `Fifty for ${batter}`
  if (ball.runsBat === 6) return `${batter} hits a six`
  if (ball.runsBat === 4) return `${batter} hits a four`
  if (ball.runsBat > 0) return `${batter} takes ${ball.runsBat === 1 ? 'a single' : ball.runsBat}`
  if (ball.extraType === 'wide') return `A wide from ${last(ball.bowler.name)}`
  if (ball.extraType === 'noball') return `A no-ball from ${last(ball.bowler.name)}`
  return `No run for ${batter}`
}
