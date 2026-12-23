import { useMatch } from '../store/match'
import BallChip from './BallChip'

export default function Scoreboard() {
  const { connected, status, score, batters, bowler, loopNo } = useMatch()
  const newest = useMatch((match) => match.balls[0])
  const balls = useMatch((match) => match.balls)

  if (!score) {
    return (
      <section className="grid min-h-40 place-items-center rounded bg-green-950 p-4 text-white">
        {connected ? 'The first match is about to start.' : 'Connecting to the match…'}
      </section>
    )
  }

  // The balls of the over that is on, or of the one that has just ended. Oldest first
  const thisOver = balls
    .filter(
      (ball) =>
        ball.loopNo === newest.loopNo &&
        ball.innings === newest.innings &&
        ball.over === newest.over,
    )
    .reverse()

  return (
    <section aria-label="Score" className="rounded bg-green-950 p-4 text-white">
      <p className="flex justify-between gap-4 text-sm">
        <span>Match {loopNo}</span>
        {/* Reconnecting: the last score stays, but nobody should think it is live */}
        <span className={connected && status === 'live' ? '' : 'font-bold text-amber-300'}>
          {!connected ? 'Reconnecting…' : status === 'live' ? 'Live' : 'Match paused'}
        </span>
      </p>

      <p className="mt-2 flex flex-wrap items-baseline gap-x-4 tabular-nums">
        <span className="text-xl">{score.battingTeam}</span>
        <span className="text-5xl font-bold">
          {score.runs}/{score.wickets}
        </span>
        <span className="text-xl">{score.overs} overs</span>
      </p>
      <p className="mt-1 tabular-nums">
        Run rate {score.runRate.toFixed(2)}
        {score.target !== null && ` · Target ${score.target}`}
        {score.requiredRate !== null && ` · Needs ${score.requiredRate.toFixed(2)} an over`}
      </p>

      <p className="mt-3 text-sm">
        Batting: {batters.map((batter) => batter.name).join(', ')}
        {bowler && ` · Bowling: ${bowler.name}`}
      </p>
      <div className="mt-3 flex min-h-8 flex-wrap items-center gap-2 text-sm">
        {newest && <span>Over {newest.over}:</span>}
        {thisOver.map((ball) => (
          <BallChip key={ball.seq} ball={ball} />
        ))}
      </div>

      {/* For screen readers: only wickets and the end of an over. Every ball would never stop */}
      <p aria-live="polite" className="sr-only">
        {newest?.events.some((event) => event === 'wicket' || event === 'over_end') &&
          `${newest.wicket ? 'Wicket. ' : ''}${score.battingTeam} ${score.runs} for ${score.wickets} after ${score.overs} overs`}
      </p>
    </section>
  )
}
