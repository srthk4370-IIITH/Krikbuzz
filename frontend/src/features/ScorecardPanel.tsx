import { useQuery } from '@tanstack/react-query'
import { Table, Waiting } from '../components'
import { api } from '../lib/api'
import type { Scorecard } from '../lib/types'

/** The scorecard of the T20 now, or of an old one with loop. */
export default function ScorecardPanel({ loop }: { loop?: string }) {
  const query = loop ? `?loop=${encodeURIComponent(loop)}` : ''
  const { data, error, refetch } = useQuery({
    queryKey: ['scorecard', loop ?? 'now'],
    queryFn: () => api<Scorecard>(`/api/matches/demo/scorecard${query}`),
  })
  if (!data) {
    return (
      <section className="rounded bg-white p-4">
        <Waiting error={error} retry={refetch} />
      </section>
    )
  }

  return (
    <div className="grid gap-4">
      {data.result && <p className="rounded bg-white p-4 font-bold">{data.result}</p>}
      {data.innings.length === 0 && <p>The match hasn't started yet.</p>}
      {data.innings.map((innings) => (
        <section key={innings.number} className="rounded bg-white p-4">
          <h2 className="mb-2 font-bold">
            {innings.score.battingTeam} {innings.score.runs}/{innings.score.wickets} (
            {innings.score.overs} overs)
          </h2>
          <Table
            head={['Batting', 'R', 'B', '4s', '6s', 'SR']}
            rows={innings.batting.map((row) => ({
              key: row.id,
              cells: [
                <span key="name">
                  {row.name}
                  {row.onStrike && '*'}
                  <span className="block text-sm text-stone-600">{row.howOut}</span>
                </span>,
                <strong key="runs">{row.runs}</strong>,
                row.balls,
                row.fours,
                row.sixes,
                row.strikeRate.toFixed(1),
              ],
            }))}
          />
          <p className="my-2 text-sm">
            Extras {innings.extras.total} (wides {innings.extras.wides}, no-balls{' '}
            {innings.extras.noballs})
          </p>
          {innings.yetToBat.length > 0 && (
            <p className="my-2 text-sm">
              Yet to bat: {innings.yetToBat.map((player) => player.name).join(', ')}
            </p>
          )}
          {innings.fallOfWickets.length > 0 && (
            <p className="my-2 text-sm">
              Fall of wickets:{' '}
              {innings.fallOfWickets
                .map(({ wicket, runs, overs }) => `${wicket}-${runs} (${overs})`)
                .join(', ')}
            </p>
          )}
          {innings.bowling.length > 0 && (
            <div className="mt-4">
              <Table
                head={['Bowling', 'O', 'R', 'W', 'Econ', 'Dots']}
                rows={innings.bowling.map((row) => ({
                  key: row.id,
                  cells: [
                    row.name,
                    row.overs,
                    row.runs,
                    <strong key="wickets">{row.wickets}</strong>,
                    row.economy.toFixed(1),
                    row.dots,
                  ],
                }))}
              />
            </div>
          )}
        </section>
      ))}
    </div>
  )
}
