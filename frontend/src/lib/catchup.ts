import type { Ball } from './types'

// "Catch me up": what a fan missed while the tab was hidden, closed, or without a network.
// The newest ball they really saw is kept in this browser, so it survives a reload.

const KEY = 'krikbuzz-seen'
export const WORTH_IT = 12 // balls, half a minute. Fewer: no need to offer anything
const MOST = 12 // moments in one replay, about 15 seconds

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

// The most important first. If there are too many, the last ones in this list are left out
const BIG = ['match_end', 'innings_end', 'wicket', 'hundred', 'fifty', 'six', 'four']
const rank = (ball: Ball) => BIG.findIndex((event) => ball.events.includes(event))

/** The balls worth showing, oldest first. Nothing big happened: simply the last few. */
export function moments(balls: Ball[]): Ball[] {
  const big = balls.filter((ball) => rank(ball) >= 0)
  if (big.length === 0) return balls.slice(-6)
  return big
    .toSorted((a, b) => rank(a) - rank(b) || b.seq - a.seq)
    .slice(0, MOST)
    .sort((a, b) => a.seq - b.seq)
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
  return `${batter} to ${last(ball.bowler.name)}`
}
