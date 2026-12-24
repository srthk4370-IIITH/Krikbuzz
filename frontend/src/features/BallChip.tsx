import { kindOf } from '../lib/shots'
import type { Ball } from '../lib/types'

/** "4", "W", "Wd", "2Nb": one ball in a few letters. */
function ballText(ball: Ball): string {
  const runs = ball.runsBat + ball.extras
  if (ball.wicket) return 'W'
  if (ball.extraType === 'wide') return runs > 1 ? `${runs}Wd` : 'Wd'
  if (ball.extraType === 'noball') return runs > 1 ? `${runs}Nb` : 'Nb'
  return String(runs)
}

const LOOK = {
  dot: 'bg-fill text-faint',
  run: 'bg-fill-strong text-ink',
  four: 'bg-four text-night',
  six: 'bg-six text-night',
  wicket: 'bg-out text-night',
}

export default function BallChip({ ball }: { ball: Ball }) {
  return (
    <span
      className={`numerals grid h-7 min-w-7 shrink-0 place-items-center rounded-lg px-1 text-sm ${LOOK[kindOf(ball)]}`}
    >
      {ballText(ball)}
    </span>
  )
}
