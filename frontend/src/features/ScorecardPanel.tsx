import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Empty, Table, Tabs, Waiting } from '../components'
import { api } from '../lib/api'
import { lastScorecard, liveScorecard, timeText } from '../lib/lastScorecard'
import { scoreText } from '../lib/stats'
import type { Scorecard } from '../lib/types'
import { useMatch } from '../store/match'
import PlayerName from './PlayerName'

/** The scorecard of the T20 now, or of an old one with loop. both: there is room for the two innings
    next to each other. */
export default function ScorecardPanel({ loop, both }: { loop?: string; both?: boolean }) {
  const connected = useMatch((match) => match.connected)
  const { data: fresh, error, refetch } = useQuery({
    queryKey: ['scorecard', loop ?? 'now'],
    queryFn: () =>
      loop
        ? api<Scorecard>(`/api/matches/demo/scorecard?loop=${encodeURIComponent(loop)}`)
        : liveScorecard(),
  })
  // No network: the last one this browser has seen, and we say from when it is
  const offline = !loop && !connected && (error !== null || !navigator.onLine)
  const saved = offline ? lastScorecard() : null
  const data = fresh ?? saved?.card
  const [chosen, setChosen] = useState<string | null>(null) // null: the innings that is on

  if (!data) return <Waiting error={error} retry={refetch} lines={8} />
  if (data.innings.length === 0) return <Empty>The scorecard starts with the first ball.</Empty>

  const best = data.playerOfTheMatch
  const names: string[] = data.innings.map(({ number }) =>
    number === 1 ? 'First innings' : 'Second innings',
  )
  const open = chosen && names.includes(chosen) ? chosen : names[loop ? 0 : names.length - 1]
  const innings = data.innings[names.indexOf(open)]

  return (
    <div className="grid gap-5">
      {saved && (
        <p role="status" className="rounded-xl bg-fill px-3 py-2 text-sm text-six">
          Offline · score from {timeText(saved.at)}
        </p>
      )}
      {names.length > 1 && !both && <Tabs label="Innings" names={names} open={open} onOpen={setChosen} />}
      {(data.result || best) && <div>
        {data.result && <p className="mb-2 text-sm text-six">{data.result}</p>}
        {best && (
          <p className="rounded-xl bg-fill px-3 py-2 text-sm text-soft">
            Player of the match:{' '}
            <b className="font-semibold text-ink">
              <PlayerName {...best} />
            </b>
            <span className="tabular-nums">, {[best.batting, best.bowling].filter(Boolean).join(' and ')}</span>
          </p>
        )}
      </div>}
      {both ? (
        <div className={data.innings.length > 1 ? 'grid grid-cols-2 items-start gap-x-10' : ''}>
          {data.innings.map((one) => (
            <InningsCard key={one.number} {...one} split={data.innings.length === 1} />
          ))}
        </div>
      ) : (
        <InningsCard {...innings} />
      )}
    </div>
  )
}

/** split: the only innings so far has the whole width, so the bowlers stand next to the batters. */
function InningsCard({
  score, extras, yetToBat, fallOfWickets, batting, bowling, split,
}: Scorecard['innings'][number] & { split?: boolean }) {
  return (
    <div className={split ? 'grid grid-cols-2 items-start gap-x-10' : 'grid min-w-0 gap-5'}>
      <div className="grid min-w-0 gap-5">
        <p className="flex items-baseline justify-between gap-3">
          <span className="font-semibold">{score.battingTeam}</span>
          <span className="numerals text-2xl leading-none">
            {scoreText(score)}{' '}
            <span className="font-sans text-sm font-normal text-faint">({score.overs})</span>
          </span>
        </p>
      <Table
        head={['Batting', 'R', 'B', '4s', '6s', 'SR']}
        rows={batting.map((row) => ({
          key: row.id,
          cells: [
            <span key="name" className={row.out ? 'text-soft' : 'font-medium'}>
              <PlayerName {...row} />
              {row.onStrike && <span className="text-four"> *</span>}
              <span className="block text-xs font-normal text-faint">{row.howOut}</span>
            </span>,
            <strong key="runs" className="font-semibold text-ink">
              {row.runs}
            </strong>,
            row.balls,
            row.fours,
            row.sixes,
            row.strikeRate.toFixed(1),
          ],
        }))}
      />
      </div>
      <div className={`grid min-w-0 gap-5 ${split ? 'pt-1' : ''}`}>
      <dl className={`grid gap-2 text-sm text-soft ${split ? 'order-2' : ''}`}>
        <Fact name="Extras">
          {extras.total} ({extras.wides} wides, {extras.noballs} no-balls)
        </Fact>
        {yetToBat.length > 0 && (
          <Fact name="Yet to bat">{yetToBat.map((player, place) => (
            <span key={player.id}>
              {place > 0 && ', '}
              <PlayerName {...player} />
            </span>
          ))}</Fact>
        )}
        {fallOfWickets.length > 0 && (
          <Fact name="Wickets fell">
            {fallOfWickets.map(({ wicket, runs, overs }) => `${wicket}-${runs} (${overs})`).join(', ')}
          </Fact>
        )}
      </dl>
      {bowling.length > 0 && (
        <Table
          head={['Bowling', 'O', 'R', 'W', 'Econ', 'Dots']}
          rows={bowling.map((row) => ({
            key: row.id,
            cells: [
              <PlayerName key="name" {...row} />,
              row.overs,
              row.runs,
              <strong key="wickets" className="font-semibold text-ink">
                {row.wickets}
              </strong>,
              row.economy.toFixed(1),
              row.dots,
            ],
          }))}
        />
      )}
      </div>
    </div>
  )
}

function Fact({ name, children }: { name: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[6.5rem_1fr] gap-2">
      <dt className="text-faint">{name}</dt>
      <dd className="tabular-nums">{children}</dd>
    </div>
  )
}
