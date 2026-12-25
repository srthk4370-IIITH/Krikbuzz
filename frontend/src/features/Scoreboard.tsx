import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { seasonOf } from '../lib/broadcast'
import { liveScorecard } from '../lib/lastScorecard'
import { ballsLeft, batting, bowling, inningsBalls, scoreText } from '../lib/stats'
import type { MatchInfo } from '../lib/types'
import { useMatch } from '../store/match'
import BallChip from './BallChip'
import Plates from './Plate'
import PlayerName from './PlayerName'
import { useLine } from './OnAir'
import WinBar, { useWinChance } from './WinBar'

export function useMatchInfo() {
  const loopNo = useMatch((match) => match.loopNo) // a new T20 has other teams
  return useQuery({
    queryKey: ['match', loopNo],
    queryFn: () => api<MatchInfo>('/api/matches/demo'),
    refetchInterval: 60_000, // the number of viewers
  }).data
}

/** Always on screen, as on TV: who plays, the score, who bats and bowls, this over, who is ahead. */
export default function Scoreboard() {
  const { connected, status, score, batters, bowler, balls, loopNo } = useMatch()
  const info = useMatchInfo()
  // MatchPage asks for it at every connection and after every over. Here we only read it
  const { data: card } = useQuery({ queryKey: ['scorecard', 'now'], queryFn: liveScorecard, staleTime: 60_000 })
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
  const live = connected && status === 'live'
  const place = loopNo && seasonOf(loopNo)
  const allOut = score.wickets === 10
  const first = card?.innings[0]?.score

  return (
    <section aria-label="Score" className="@container grid justify-items-center gap-2.5 text-center">
      <p className="flex flex-wrap items-center justify-center gap-x-2.5 text-sm text-soft">
        <span className={`size-1.5 rounded-full ${live ? 'animate-breathe bg-four' : 'bg-six'}`} />
        {/* Reconnecting: the last score stays, but nobody should think it is live */}
        {!live && (
          <strong className="font-medium text-six">
            {connected ? 'Match paused' : 'Reconnecting…'}
          </strong>
        )}
        {info && info.teams.length === 2 && (
          <span className="font-semibold text-ink">
            {info.teams.map(({ short, name }, side) => (
              <span key={short}>
                {side > 0 && <span className="font-normal text-faint"> v </span>}
                <span className="@max-xl:hidden">{name}</span>
                <span className="@xl:hidden">{short}</span>
                {/* What the others made, next to their name. Right after the break the scorecard
                    may still be the one from before: then only the runs, from the target */}
                {score.target !== null && short !== score.battingTeam && (
                  <span className="font-normal text-soft tabular-nums">
                    {' '}
                    {first?.runs === score.target - 1 ? scoreText(first) : score.target - 1}
                  </span>
                )}
              </span>
            ))}
          </span>
        )}
        {place && (
          <span className="text-faint">
            Season {place.season}, match {place.match} of 6
            {/* At least this fan: the server counts every 3 seconds, so its first answer can be 0 */}
            {info && `, ${Math.max(info.viewers, 1)} watching`}
          </span>
        )}
      </p>

      {/* Three columns if there is room: who bats, the score, who bowls. Else one below the other */}
      <div className="grid w-full items-center justify-items-center gap-x-5 gap-y-2.5 @xl:grid-cols-[1fr_auto_1fr]">
        <ul className="order-2 flex flex-wrap justify-center gap-x-5 text-sm tabular-nums *:pointer-events-auto @xl:order-none @xl:grid @xl:justify-items-end @xl:gap-1.5 @xl:justify-self-end @xl:text-base">
          {/* In a fixed order. Otherwise they change places after every single */}
          {batters.toSorted((a, b) => a.id - b.id).map((batter) => {
            const own = innings && batting(innings, batter.id)
            const out = newest?.wicket?.playerOut.id === batter.id
            return (
              <li key={batter.id} className={out ? 'text-faint line-through' : 'text-soft'}>
                <PlayerName {...batter} short />{' '}
                {own && (
                  <>
                    <b className="font-semibold text-ink">{own.runs}</b>{' '}
                    <span className="text-sm">({own.balls})</span>
                  </>
                )}
              </li>
            )
          })}
        </ul>

        <div>
          <p className="numerals flex items-end justify-center gap-[0.1em] text-[4rem] leading-none sm:text-[4.5rem]">
            <Plates value={score.runs} />
            {!allOut && (
              <>
                <span className="text-[0.5em] leading-[1.6] font-normal text-faint" aria-label="for">
                  /
                </span>
                <Plates value={score.wickets} />
              </>
            )}
          </p>
        </div>

        <div className="order-3 flex flex-wrap items-center justify-center gap-x-3 gap-y-1.5 @xl:order-none @xl:grid @xl:justify-items-start @xl:justify-self-start">
          {bowler && (
            <p className="pointer-events-auto text-sm text-soft tabular-nums @xl:text-base">
              <PlayerName {...bowler} short />{' '}
              {innings && (
                <>
                  <b className="font-semibold text-ink">
                    {bowling(innings, bowler.id).wickets}/{bowling(innings, bowler.id).runs}
                  </b>{' '}
                  <span className="text-sm">({bowling(innings, bowler.id).overs})</span>
                </>
              )}
            </p>
          )}
          <div className="flex min-h-7 flex-wrap items-center justify-center gap-1 @xl:justify-start" aria-label="This over">
            {thisOver.map((ball) => (
              <span key={ball.seq} className="animate-arrive">
                <BallChip ball={ball} />
              </span>
            ))}
          </div>
        </div>
      </div>

      <Situation />
      <WinBar />

      {/* For screen readers: only wickets and the end of an over. Every ball would never stop */}
      <p aria-live="polite" className="sr-only">
        {newest?.events.some((event) => event === 'wicket' || event === 'over_end') &&
          `${newest.wicket ? 'Wicket. ' : ''}${score.battingTeam} ${score.runs} for ${score.wickets} after ${score.overs} overs`}
      </p>
    </section>
  )
}

/** One line under the score. Innings 1: the run rate. Innings 2: what is still needed. */
function Situation() {
  const { battingTeam, target, runs, wickets, overs, runRate, requiredRate } = useMatch((match) => match.score)!
  const needed = target === null ? null : Math.max(target - runs, 0)
  return (
    <p className="flex flex-wrap justify-center gap-x-4 text-sm text-soft tabular-nums">
      <span>
        <b className="font-semibold text-ink">{battingTeam}</b> {wickets === 10 ? 'all out in' : 'after'}{' '}
        <b className="font-semibold text-ink">{overs}</b> overs
      </span>
      {needed === null && (
        <span>
          Run rate <b className="font-semibold text-ink">{runRate.toFixed(2)}</b>
        </span>
      )}
      {needed === 0 && <span>Target reached</span>}
      {!!needed && (
        <span>
          Needs <b className="font-semibold text-ink">{needed}</b> from{' '}
          <b className="font-semibold text-ink">{ballsLeft(overs)}</b> balls
          <span className="text-faint">, {requiredRate?.toFixed(2) ?? '–'} an over</span>
        </span>
      )}
    </p>
  )
}

/** The match in one line, next to the small ground: when a table or a graph is open. */
export function ScoreLine() {
  const score = useMatch((match) => match.score)
  const live = useMatch((match) => match.connected && match.status === 'live')
  const { data } = useQuery(useWinChance())
  const line = useLine()
  const newest = data?.points.at(-1)
  if (!score) return null
  const needed = score.target === null ? null : Math.max(score.target - score.runs, 0)
  return (
    <div className="min-w-0 flex-1">
      <p className="flex flex-wrap items-baseline gap-x-5 text-sm whitespace-nowrap text-soft tabular-nums">
        <span className="numerals text-3xl leading-none text-ink">
          {score.battingTeam} {scoreText(score)}
        </span>
        <span>
          <span className={`mr-2 inline-block size-1.5 rounded-full align-middle ${live ? 'animate-breathe bg-four' : 'bg-six'}`} />
          {score.overs} overs
        </span>
        {!!needed && (
          <span>
            needs <b className="font-semibold text-ink">{needed}</b> from {ballsLeft(score.overs)}
          </span>
        )}
        {data && newest && (
          <span className="max-sm:hidden">
            {data.teams[0]} {newest.chance}% to win
          </span>
        )}
      </p>
      {line && (
        <p key={line.seq} className="mt-1.5 animate-arrive truncate text-sm text-soft">
          {line.text}
        </p>
      )}
    </div>
  )
}
