import type { Ball } from './types'

// The batters and the bowler of the moment, counted from the balls in the feed. The live messages
// only have their names, and asking the server for the scorecard on every ball, for every fan,
// would be a lot of requests for five numbers.

export type Batting = { runs: number; balls: number }
export type Bowling = { runs: number; wickets: number; overs: string }

/** The balls of one innings, oldest first. null if its beginning is missing: then don't count. */
export function inningsBalls(balls: Ball[], loopNo: number, innings: number): Ball[] | null {
  const mine = balls.filter((ball) => ball.loopNo === loopNo && ball.innings === innings).reverse()
  const first = mine[0]
  if (!first || first.over !== 1 || first.ball !== 1) return null
  // One is missing in the middle: seq has no holes, so the count has to fit
  return mine[mine.length - 1].seq - first.seq === mine.length - 1 ? mine : null
}

/** The balls of the over that is on, or of the one that has just ended. Oldest first. */
export function overBalls(balls: Ball[]): Ball[] {
  const newest = balls[0]
  return balls
    .filter(
      (ball) =>
        ball.loopNo === newest.loopNo && ball.innings === newest.innings && ball.over === newest.over,
    )
    .reverse()
}

export function batting(balls: Ball[], id: number): Batting {
  const mine = balls.filter((ball) => ball.batter.id === id)
  return {
    runs: mine.reduce((sum, ball) => sum + ball.runsBat, 0),
    balls: mine.filter((ball) => ball.extraType !== 'wide').length, // a no-ball counts as faced
  }
}

export function bowling(balls: Ball[], id: number): Bowling {
  const mine = balls.filter((ball) => ball.bowler.id === id)
  const legal = mine.filter((ball) => !ball.extraType).length
  return {
    runs: mine.reduce((sum, ball) => sum + ball.runsBat + ball.extras, 0),
    wickets: mine.filter((ball) => ball.wicket && ball.wicket.type !== 'runout').length,
    overs: `${Math.floor(legal / 6)}.${legal % 6}`,
  }
}

/** "12.3" overs are 75 balls, so 45 are left. */
export function ballsLeft(overs: string): number {
  const [full, extra] = overs.split('.').map(Number)
  return 120 - full * 6 - extra
}

/** "126/4", and "126 all out", as people say it. */
export function scoreText({ runs, wickets }: { runs: number; wickets: number }): string {
  return wickets === 10 ? `${runs} all out` : `${runs}/${wickets}`
}
