import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { ballsLeft, batting, bowling, inningsBalls } from '../lib/stats'
import type { MatchInfo, Person } from '../lib/types'
import { useMatch } from '../store/match'
import BallChip from './BallChip'
import Plates from './Plate'
import PlayerName, { usePlayer } from './PlayerName'
import WinBar from './WinBar'

export function useMatchInfo() {
  const loopNo = useMatch((match) => match.loopNo) // a new T20 has other teams
  return useQuery({
    queryKey: ['match', loopNo],
    queryFn: () => api<MatchInfo>('/api/matches/demo'),
    refetchInterval: 60_000, // the number of viewers
  }).data
}

export default function Scoreboard() {
  const { connected, status, score, batters, bowler, balls } = useMatch()
  const info = useMatchInfo()
  const newest = balls[0]

  if (!score) {
    return (
      <p className="py-10 text-center text-soft">
        {connected
          ? 'The first match is about to start.'
          : navigator.onLine
            ? 'Connecting to the match…'
            : 'You are offline. The match comes back with your network.'}
      </p>
    )
  }

  // The balls of the over that is on, or of the one that has just ended. Oldest first
  const thisOver = balls
    .filter(
      (ball) =>
        ball.loopNo === newest.loopNo && ball.innings === newest.innings && ball.over === newest.over,
    )
    .reverse()
  // Between two innings the score is already the new one, and the newest ball still an old one
  const sameInnings = newest && score.overs !== '0.0'
  const innings = sameInnings ? inningsBalls(balls, newest.loopNo, newest.innings) : null
  const team = info?.teams.find(({ short }) => short === score.battingTeam)?.name
  const needed = score.target === null ? 0 : Math.max(score.target - score.runs, 0)
  const live = connected && status === 'live'

  return (
    <section aria-label="Score" className="grid justify-items-center gap-3 text-center">
      <p className="flex items-center gap-2 text-sm font-medium text-soft">
        <span className={`size-1.5 rounded-full ${live ? 'animate-breathe bg-four' : 'bg-six'}`} />
        {/* Reconnecting: the last score stays, but nobody should think it is live */}
        {!live && (
          <strong className="font-medium text-six">
            {connected ? 'Match paused' : 'Reconnecting…'}
          </strong>
        )}
        {team ?? score.battingTeam}
      </p>

      <p className="numerals flex items-end gap-[0.1em] text-[4.25rem] leading-none sm:text-[5rem]">
        <Plates value={score.runs} />
        {score.wickets < 10 && (
          <>
            <span className="text-[0.5em] leading-[1.6] font-normal text-faint" aria-label="for">
              /
            </span>
            <Plates value={score.wickets} />
          </>
        )}
        <span className="ml-[0.22em] grid gap-1 self-center text-left font-sans text-xl leading-none font-semibold">
          {score.wickets === 10 ? 'All out' : score.overs}
          <span className="text-xs font-medium text-faint">
            {score.wickets === 10 ? `in ${score.overs} overs` : 'overs'}
          </span>
        </span>
      </p>

      <p className="text-sm text-soft tabular-nums">
        {score.target === null ? (
          <>
            Run rate <b className="font-semibold text-ink">{score.runRate.toFixed(2)}</b>
          </>
        ) : needed === 0 ? (
          'Target reached'
        ) : (
          <>
            Needs <b className="font-semibold text-ink">{needed}</b> from{' '}
            <b className="font-semibold text-ink">{ballsLeft(score.overs)}</b> balls
            <span className="text-faint">
              {' '}
              · {score.runRate.toFixed(2)} now, {score.requiredRate?.toFixed(2) ?? '–'} required
            </span>
          </>
        )}
      </p>

      <WinBar />

      <div className="flex flex-wrap items-baseline justify-center gap-x-5 gap-y-1 text-sm tabular-nums *:pointer-events-auto">
        {/* In a fixed order. Otherwise they change places after every single */}
        {batters.toSorted((a, b) => a.id - b.id).map((batter) => {
          const own = innings && batting(innings, batter.id)
          const out = newest?.wicket?.playerOut.id === batter.id
          return (
            <span key={batter.id} className={out ? 'text-faint line-through' : 'text-soft'}>
              <PlayerName {...batter} short />{' '}
              {own && (
                <>
                  <b className="font-semibold text-ink">{own.runs}</b> ({own.balls})
                </>
              )}
            </span>
          )
        })}
        {bowler && (
          <span className="text-soft before:mr-5 before:text-faint before:content-['v']">
            <PlayerName {...bowler} short />{' '}
            {innings && (
              <b className="font-semibold text-ink">
                {bowling(innings, bowler.id).wickets}/{bowling(innings, bowler.id).runs}
              </b>
            )}
          </span>
        )}
      </div>

      {newest && !newest.wicket && <DuelNow batter={newest.batter} bowler={newest.bowler} />}

      <div className="flex min-h-7 flex-wrap items-center justify-center gap-1.5">
        {thisOver.map((ball) => (
          <span key={ball.seq} className="animate-arrive">
            <BallChip ball={ball} />
          </span>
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

const ENOUGH = 6 // balls. Before that, it says nothing about the two

/** What happened between these two in all matches so far. */
function DuelNow({ batter, bowler }: { batter: Person; bowler: Person }) {
  const { data } = usePlayer(batter.id)
  const duel = data?.asBatter.find(({ id }) => id === bowler.id)
  if (!duel || duel.balls < ENOUGH) return null
  const [bat, bowl] = [batter, bowler].map(({ name }) => name.split(' ').at(-1))
  return (
    <p className="text-xs text-faint tabular-nums">
      {bat} v {bowl}, all matches: {duel.runs} off {duel.balls},{' '}
      {duel.outs === 0 ? 'never out' : duel.outs === 1 ? 'out once' : `out ${duel.outs} times`}
    </p>
  )
}
