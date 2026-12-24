import { useQuery } from '@tanstack/react-query'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Waiting } from '../components'
import { api } from '../lib/api'
import type { Graphs } from '../lib/types'

const COLOURS = ['#14532d', '#b45309'] // innings 1 and 2

export default function GraphsPanel() {
  const { data, error, refetch } = useQuery({
    queryKey: ['graphs'],
    queryFn: () => api<Graphs>('/api/matches/demo/graphs'),
  })
  if (!data) {
    return (
      <section className="rounded bg-white p-4">
        <Waiting error={error} retry={refetch} />
      </section>
    )
  }
  if (data.innings.length === 0) {
    return <p className="rounded bg-white p-4">The graphs start with the first ball.</p>
  }

  // The charts want one row per over, with a column per team: { over: 3, CTC: 21, GNG: 18 }
  const rows = (kind: 'manhattan' | 'worm') =>
    Array.from({ length: 20 }, (_, index) => {
      const row: Record<string, number> = { over: index + 1 }
      for (const { team, manhattan, worm } of data.innings) {
        const value = kind === 'worm' ? worm[index]?.total : manhattan[index]?.runs
        if (value !== undefined) row[team] = value
      }
      return row
    })

  return (
    <div className="grid gap-4">
      <section className="rounded bg-white p-4">
        <h2 className="mb-2 font-bold">Runs in each over</h2>
        <div className="h-64" aria-hidden>
          <ResponsiveContainer>
            <BarChart data={rows('manhattan')} margin={{ left: -20 }}>
              <CartesianGrid vertical={false} stroke="#e7e5e4" />
              <XAxis dataKey="over" />
              <YAxis allowDecimals={false} />
              <Tooltip labelFormatter={(over) => `Over ${over}`} />
              <Legend />
              {data.innings.map(({ team, innings }) => (
                <Bar key={team} dataKey={team} fill={COLOURS[innings - 1]} isAnimationActive={false} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
        {/* A picture says nothing to a screen reader, and these lines help everyone else too */}
        {data.innings.map(({ team, manhattan }) => {
          const best = manhattan.reduce((a, b) => (b.runs > a.runs ? b : a))
          return (
            <p key={team} className="mt-2 text-sm">
              {team}'s best over: number {best.over}, with {best.runs} runs.
            </p>
          )
        })}
      </section>

      <section className="rounded bg-white p-4">
        <h2 className="mb-2 font-bold">Total after each over</h2>
        <div className="h-64" aria-hidden>
          <ResponsiveContainer>
            <LineChart data={rows('worm')} margin={{ left: -20 }}>
              <CartesianGrid vertical={false} stroke="#e7e5e4" />
              <XAxis dataKey="over" />
              <YAxis allowDecimals={false} />
              <Tooltip labelFormatter={(over) => `After over ${over}`} />
              <Legend />
              {data.innings.map(({ team, innings }) => (
                <Line
                  key={team}
                  dataKey={team}
                  stroke={COLOURS[innings - 1]}
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
        {data.innings.map(({ team, worm }) => (
          <p key={team} className="mt-2 text-sm">
            {team}: {worm.at(-1)?.total} after {worm.length} {worm.length === 1 ? 'over' : 'overs'}.
          </p>
        ))}
      </section>
    </div>
  )
}
