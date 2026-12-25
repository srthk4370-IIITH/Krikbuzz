import { type Ball, type Bucket, BUCKETS, type Prediction } from './types'

// The prediction game, as the fan sees it. The points come from the server: worker/scoring.py

const RANGE: Record<Bucket, [number, number]> = {
  '0-5': [0, 5],
  '6-10': [6, 10],
  '11+': [11, Infinity],
}
export const bucketOf = (runs: number): Bucket =>
  BUCKETS.find((bucket) => runs <= RANGE[bucket][1])!

export type OverNow = { runs: number; ended: boolean }

/** The runs of one over so far. Null if we don't have it from its first ball. */
export function overSoFar(balls: Ball[], loopNo: number, innings: number, over: number): OverNow | null {
  const mine = balls.filter(
    (ball) => ball.loopNo === loopNo && ball.innings === innings && ball.over === over,
  )
  if (mine.at(-1)?.ball !== 1) return null // newest first, so this is the oldest one we have
  return {
    runs: mine.reduce((sum, ball) => sum + ball.runsBat + ball.extras, 0),
    ended: mine[0].events.some((event) => event === 'over_end' || event === 'innings_end'),
  }
}

/** While the over is bowled: is this guess still right? */
export function guessText(bucket: Bucket, runs: number): { text: string; good: boolean } {
  const [from, to] = RANGE[bucket]
  if (runs > to) return { text: 'Gone past your guess', good: false }
  if (runs < from) return { text: `${from - runs} more and you are there`, good: false }
  if (to === Infinity) return { text: 'You have it!', good: true }
  return { text: `Right so far. At most ${to - runs} more`, good: true }
}

/** How many right ones in a row, counted from the newest. rows: newest first, as the server sends. */
export function streak(rows: Prediction[]): number {
  const points = rows.filter((row) => row.status === 'scored').map((row) => row.points)
  const end = points.findIndex((one) => one !== 10)
  return end < 0 ? points.length : end
}

/** How the finished overs of this match went: { '0-5': 4, '6-10': 6, '11+': 1 }. */
export function pastOvers(balls: Ball[], loopNo: number): Record<Bucket, number> {
  const counts = { '0-5': 0, '6-10': 0, '11+': 0 }
  const overs = new Set(
    balls.filter((ball) => ball.loopNo === loopNo).map((ball) => ball.innings * 100 + ball.over),
  )
  for (const key of overs) {
    const over = overSoFar(balls, loopNo, Math.floor(key / 100), key % 100)
    if (over?.ended) counts[bucketOf(over.runs)] += 1
  }
  return counts
}
