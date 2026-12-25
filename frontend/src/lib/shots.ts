import type { Ball } from './types'

// Where a ball goes on the ground, seen from above. The batter stands at the top of the pitch and
// looks down it, at the bowler:
//
//          fine leg is top right, long-on bottom right, long-off bottom left, third man top left
//
// The backend's zones are relative to the batter, so left-handers are drawn like right-handers.
// The names are right for both.

const REGIONS = [
  { name: 'third man', angle: -122 },
  { name: 'point', angle: -172 },
  { name: 'cover', angle: 148 },
  { name: 'long-off', angle: 112 },
  { name: 'long-on', angle: 68 },
  { name: 'midwicket', angle: 32 },
  { name: 'square leg', angle: -8 },
  { name: 'fine leg', angle: -58 },
]
const DISTANCE: Record<number, number> = { 0: 0.3, 1: 0.55, 2: 0.7, 3: 0.86, 4: 1, 6: 1.24 }

export type Kind = 'dot' | 'run' | 'four' | 'six' | 'wicket'
export type Shot = { seq: number; kind: Kind; region: string | null; x: number; y: number }

export function kindOf(ball: Ball): Kind {
  if (ball.wicket) return 'wicket'
  if (ball.runsBat === 6) return 'six'
  if (ball.runsBat === 4) return 'four'
  return ball.runsBat + ball.extras > 0 ? 'run' : 'dot'
}

/** Where a shot into this zone ends. Not all on one line: the number spreads them a little, and
    the same number always gives the same place. */
export function landing(zone: number, runs: number, number: number): { x: number; y: number } {
  const spread = ((number * 7919) % 19) - 9
  const angle = ((REGIONS[zone - 1].angle + spread) * Math.PI) / 180
  const distance = DISTANCE[runs] ?? 0.5
  return { x: Math.cos(angle) * distance, y: Math.sin(angle) * distance }
}

/** The end of the shot: 1 is the boundary. Without a zone (wide, bowled) it stays at the pitch. */
export function shotOf(ball: Ball): Shot {
  const kind = kindOf(ball)
  const region = ball.zone ? REGIONS[ball.zone - 1] : undefined
  if (!region) return { seq: ball.seq, kind, region: null, x: 0, y: -0.2 }
  return { seq: ball.seq, kind, region: region.name, ...landing(ball.zone!, ball.runsBat, ball.seq) }
}
