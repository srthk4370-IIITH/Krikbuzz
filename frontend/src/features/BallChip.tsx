import type { Ball } from '../lib/types'

/** "4", "W", "Wd", "2Nb": one ball in a few letters. */
function ballText(ball: Ball): string {
  const runs = ball.runsBat + ball.extras
  if (ball.wicket) return 'W'
  if (ball.extraType === 'wide') return runs > 1 ? `${runs}Wd` : 'Wd'
  if (ball.extraType === 'noball') return runs > 1 ? `${runs}Nb` : 'Nb'
  return String(runs)
}

export default function BallChip({ ball }: { ball: Ball }) {
  const text = ballText(ball)
  let colour = 'bg-stone-200 text-stone-900'
  if (ball.wicket) colour = 'bg-red-700 text-white'
  else if (ball.runsBat === 4 || ball.runsBat === 6) colour = 'bg-green-700 text-white'

  return (
    <span
      className={`grid h-8 min-w-8 shrink-0 place-items-center rounded px-1 text-sm font-bold ${colour}`}
    >
      {text}
    </span>
  )
}
