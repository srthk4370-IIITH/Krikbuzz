import type { Ball } from '../lib/types'
import { useMatch } from '../store/match'
import BallChip from './BallChip'

export default function Feed() {
  const balls = useMatch((match) => match.balls)

  return (
    <section className="rounded bg-white p-4">
      <h2 className="mb-2 font-bold">Ball by ball</h2>
      {balls.length === 0 && <p>No balls yet.</p>}
      <ol>
        {balls.map((ball) => (
          <li key={ball.seq}>
            <Headline ball={ball} />
            <div className="flex items-center gap-3 border-t border-stone-200 py-2">
              <span className="w-10 shrink-0 text-sm tabular-nums">
                {ball.over - 1}.{ball.ball}
              </span>
              <BallChip ball={ball} />
              <span className="min-w-0">{ball.commentary.text}</span>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}

/** A line above the last ball of an over, an innings or a match. */
function Headline({ ball }: { ball: Ball }) {
  const { battingTeam, runs, wickets } = ball.score
  let text = ''
  if (ball.events.includes('match_end')) text = 'End of the match'
  else if (ball.events.includes('innings_end')) text = `End of innings ${ball.innings}`
  else if (ball.events.includes('over_end')) text = `End of over ${ball.over}`
  if (!text) return null
  return (
    <p className="mt-2 bg-stone-100 px-2 py-1 text-sm font-bold">
      {text} · {battingTeam} {runs}/{wickets}
    </p>
  )
}
