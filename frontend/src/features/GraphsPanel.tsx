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
import { Empty, Waiting } from '../components'
import { api } from '../lib/api'
import type { Graphs } from '../lib/types'

// Innings 1 and 2: see index.css
const COLOURS = ['var(--color-ink)', 'var(--color-second)']
const AXIS = {
  tick: { fill: 'var(--color-faint)', fontSize: 12 },
  stroke: 'var(--color-line)',
  tickLine: false,
}
const TOOLTIP = {
  contentStyle: {
    background: '#101412',
    border: '1px solid rgb(255 255 255 / .12)',
    borderRadius: 12,
    fontSize: 13,
  },
  labelStyle: { color: 'var(--color-soft)' },
}

export default function GraphsPanel() {
  const { data, error, refetch } = useQuery({
    queryKey: ['graphs'],
    queryFn: () => api<Graphs>('/api/matches/demo/graphs'),
  })
  if (!data) {
    return (
      <Waiting error={error} retry={refetch} lines={6} />
    )
  }
  if (data.innings.length === 0) {
    return <Empty>The graphs start with the first ball.</Empty>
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
    <div className="grid gap-7">
      <section>
        <h2 className="mb-3 font-semibold">Runs in each over</h2>
        <div className="h-52" aria-hidden>
          <ResponsiveContainer>
            <BarChart data={rows('manhattan')} margin={{ left: -28, right: 4, top: 4 }}>
              <CartesianGrid vertical={false} stroke="var(--color-line)" />
              <XAxis dataKey="over" {...AXIS} />
              <YAxis allowDecimals={false} {...AXIS} axisLine={false} />
              <Tooltip {...TOOLTIP} cursor={{ fill: 'var(--color-fill)', stroke: 'var(--color-line)' }} labelFormatter={(over) => `Over ${over}`} />
              <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 13 }} />
              {data.innings.map(({ team, innings }) => (
                <Bar key={team} dataKey={team} fill={COLOURS[innings - 1]} radius={[2, 2, 0, 0]} isAnimationActive={false} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
        {/* A picture says nothing to a screen reader, and these lines help everyone else too */}
        {data.innings.map(({ team, manhattan }) => {
          const best = manhattan.reduce((a, b) => (b.runs > a.runs ? b : a))
          return (
            <p key={team} className="mt-2 text-sm text-soft">
              {team}'s best over: number {best.over}, with {best.runs} runs.
            </p>
          )
        })}
      </section>

      <section>
        <h2 className="mb-3 font-semibold">Total after each over</h2>
        <div className="h-52" aria-hidden>
          <ResponsiveContainer>
            <LineChart data={rows('worm')} margin={{ left: -28, right: 4, top: 4 }}>
              <CartesianGrid vertical={false} stroke="var(--color-line)" />
              <XAxis dataKey="over" {...AXIS} />
              <YAxis allowDecimals={false} {...AXIS} axisLine={false} />
              <Tooltip {...TOOLTIP} cursor={{ fill: 'var(--color-fill)', stroke: 'var(--color-line)' }} labelFormatter={(over) => `After over ${over}`} />
              <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 13 }} />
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
          <p key={team} className="mt-2 text-sm text-soft">
            {team}: {worm.at(-1)?.total} after {worm.length} {worm.length === 1 ? 'over' : 'overs'}.
          </p>
        ))}
      </section>
    </div>
  )
}
