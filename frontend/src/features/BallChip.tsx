import { ballText } from '../lib/floating'
import { kindOf } from '../lib/shots'
import type { Ball } from '../lib/types'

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
