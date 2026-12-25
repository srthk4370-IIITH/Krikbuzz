import type { WinChance, WinPoint } from './types'

// Who will win, after every over: backend/app/ai/win_chance.py. chance is for teams[0]

/** 1 to 40: over 3 of innings 2 is 23. */
export const placeOf = ({ innings, over }: WinPoint) => (innings - 1) * 20 + over

/** A new point from the socket, into what we have. */
export function withPoint(old: WinChance | undefined, point: WinPoint): WinChance | undefined {
  if (!old) return old // not asked yet. The answer will have this point in it
  const others = old.points.filter((one) => placeOf(one) !== placeOf(point))
  return { ...old, points: [...others, point].sort((a, b) => placeOf(a) - placeOf(b)) }
}

const BIG = 10 // per cent. A smaller jump didn't turn anything

export type Turn = WinPoint & { before: number }

/** The biggest jump from one over to the next. Null if the match never turned. */
export function turningPoint(points: WinPoint[]): Turn | null {
  let best: Turn | null = null
  for (const [index, point] of points.entries()) {
    const before = points[index - 1]?.chance
    // 0 and 100 are the end. That is a result, and no turning point
    if (before === undefined || point.chance === 0 || point.chance === 100) continue
    const jump = Math.abs(point.chance - before)
    if (jump >= BIG && (!best || jump > Math.abs(best.chance - best.before))) best = { ...point, before }
  }
  return best
}
