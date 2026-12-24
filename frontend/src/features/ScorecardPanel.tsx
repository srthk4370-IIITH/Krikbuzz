import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Empty, Table, Tabs, Waiting } from '../components'
import { api } from '../lib/api'
import type { Scorecard } from '../lib/types'

/** The scorecard of the T20 now, or of an old one with loop. */
export default function ScorecardPanel({ loop }: { loop?: string }) {
  const query = loop ? `?loop=${encodeURIComponent(loop)}` : ''
  const { data, error, refetch } = useQuery({
    queryKey: ['scorecard', loop ?? 'now'],
    queryFn: () => api<Scorecard>(`/api/matches/demo/scorecard${query}`),
  })
  const [chosen, setChosen] = useState<string | null>(null) // null: the innings that is on

  if (!data) return <Waiting error={error} retry={refetch} lines={8} />
  if (data.innings.length === 0) return <Empty>The scorecard starts with the first ball.</Empty>

  const names: string[] = data.innings.map(({ number }) =>
    number === 1 ? 'First innings' : 'Second innings',
  )
  const open = chosen && names.includes(chosen) ? chosen : names[loop ? 0 : names.length - 1]
  const innings = data.innings[names.indexOf(open)]
  const { score, extras, yetToBat, fallOfWickets, batting, bowling } = innings

  return (
    <div className="grid gap-5">
      {names.length > 1 && <Tabs label="Innings" names={names} open={open} onOpen={setChosen} />}
      <div>
        {data.result && <p className="mb-2 text-sm text-six">{data.result}</p>}
        <p className="flex items-baseline justify-between gap-3">
          <span className="font-semibold">{score.battingTeam}</span>
          <span className="numerals text-2xl leading-none">
            {score.runs}/{score.wickets}{' '}
            <span className="font-sans text-sm font-normal text-faint">({score.overs})</span>
          </span>
        </p>
      </div>
      <Table
        head={['Batting', 'R', 'B', '4s', '6s', 'SR']}
        rows={batting.map((row) => ({
          key: row.id,
          cells: [
            <span key="name" className={row.out ? 'text-soft' : 'font-medium'}>
              {row.name}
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
      <dl className="grid gap-2 text-sm text-soft">
        <Fact name="Extras">
          {extras.total} ({extras.wides} wides, {extras.noballs} no-balls)
        </Fact>
        {yetToBat.length > 0 && (
          <Fact name="Yet to bat">{yetToBat.map((player) => player.name).join(', ')}</Fact>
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
              row.name,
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
