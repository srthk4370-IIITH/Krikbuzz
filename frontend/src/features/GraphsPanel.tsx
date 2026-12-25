import { useQuery } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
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
import { rateRows, rowsOf } from '../lib/graphs'
import { landing } from '../lib/shots'
import type { Graphs } from '../lib/types'
import PlayerName from './PlayerName'
import WinChance from './WinChance'

type Innings = Graphs['innings'][number]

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
  itemStyle: { color: 'var(--color-ink)' },
}
const MARGIN = { left: -28, right: 4, top: 4 }
const LEGEND = {
  iconType: 'circle',
  iconSize: 8,
  wrapperStyle: { fontSize: 13 },
  // The colour is in the dot. The word stays readable
  formatter: (name: string) => <span className="text-soft">{name}</span>,
} as const

const KINDS: Record<string, (props: { innings: Innings[]; loop?: string }) => ReactNode> = {
  'Runs per over': RunsPerOver,
  'Win chance': WinChance,
  Total: Total,
  'Run rate': RunRate,
  'Wagon wheel': WagonWheel,
  Partnerships: Partnerships,
}

/** The graphs of the T20 now, or of an old one with loop. */
export default function GraphsPanel({ loop }: { loop?: string }) {
  const { data, error, refetch } = useQuery({
    queryKey: ['graphs', loop ?? 'now'],
    queryFn: () =>
      api<Graphs>(`/api/matches/demo/graphs${loop ? `?loop=${encodeURIComponent(loop)}` : ''}`),
  })
  const [kind, setKind] = useState('Runs per over')
  if (!data) return <Waiting error={error} retry={refetch} lines={6} />
  if (data.innings.length === 0) return <Empty>The graphs start with the first ball.</Empty>

  const Graph = KINDS[kind]
  return (
    <>
      <Choice label="Kind of graph" names={Object.keys(KINDS).map((name) => ({ key: name, name }))} chosen={kind} onChoose={setKind} />
      <section key={kind} className="mt-5 animate-arrive" aria-label={kind}>
        <Graph innings={data.innings} loop={loop} />
      </section>
    </>
  )
}

function Choice<Key extends string | number>({
  label,
  names,
  chosen,
  onChoose,
}: {
  label: string
  names: { key: Key; name: string }[]
  chosen: Key
  onChoose: (key: Key) => void
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-1.5">
      {names.map(({ key, name }) => (
        <button
          key={key}
          aria-pressed={key === chosen}
          onClick={() => onChoose(key)}
          className="press min-h-11 rounded-full bg-fill px-3.5 text-sm text-soft hover:text-ink aria-pressed:bg-ink aria-pressed:font-medium aria-pressed:text-night lg:min-h-8"
        >
          {name}
        </button>
      ))}
    </div>
  )
}

function Frame({ children }: { children: ReactNode }) {
  // A picture says nothing to a screen reader. The lines of text below each graph do
  return (
    <div className="graph-draw h-60 lg:h-[clamp(15rem,44vh,28rem)]" aria-hidden>
      <ResponsiveContainer>{children}</ResponsiveContainer>
    </div>
  )
}

function RunsPerOver({ innings }: { innings: Innings[] }) {
  return (
    <>
      <Frame>
        <BarChart data={rowsOf(innings, 'manhattan')} margin={MARGIN} barGap={2}>
          <CartesianGrid vertical={false} stroke="var(--color-line)" />
          <XAxis dataKey="over" {...AXIS} />
          <YAxis allowDecimals={false} {...AXIS} axisLine={false} />
          <Tooltip {...TOOLTIP} cursor={{ fill: 'var(--color-fill)', stroke: 'var(--color-line)' }} labelFormatter={(over) => `Over ${over}`} />
          <Legend {...LEGEND} />
          {innings.map(({ team, innings: number }) => (
            <Bar key={team} dataKey={team} fill={COLOURS[number - 1]} radius={[3, 3, 0, 0]} isAnimationActive={false} />
          ))}
        </BarChart>
      </Frame>
      {innings.map(({ team, manhattan }) => {
        const best = manhattan.reduce((a, b) => (b.runs > a.runs ? b : a))
        return (
          <p key={team} className="mt-2 text-sm text-soft">
            {team}'s best over: number {best.over}, with {best.runs} runs.
          </p>
        )
      })}
    </>
  )
}

function Total({ innings }: { innings: Innings[] }) {
  return (
    <>
      <Frame>
        <LineChart data={rowsOf(innings, 'worm')} margin={MARGIN}>
          <CartesianGrid vertical={false} stroke="var(--color-line)" />
          <XAxis dataKey="over" {...AXIS} />
          <YAxis allowDecimals={false} {...AXIS} axisLine={false} />
          <Tooltip {...TOOLTIP} cursor={{ stroke: 'var(--color-faint)' }} labelFormatter={(over) => `After over ${over}`} />
          <Legend {...LEGEND} />
          {innings.map(({ team, innings: number }) => (
            <Line key={team} dataKey={team} stroke={COLOURS[number - 1]} strokeWidth={2} dot={false} isAnimationActive={false} />
          ))}
        </LineChart>
      </Frame>
      {innings.map(({ team, worm }) => (
        <p key={team} className="mt-2 text-sm text-soft">
          {team}: {worm.at(-1)?.total} after {worm.length} {worm.length === 1 ? 'over' : 'overs'}.
        </p>
      ))}
    </>
  )
}

function RunRate({ innings }: { innings: Innings[] }) {
  const rows = rateRows(innings)
  if (!rows.some((row) => Object.keys(row).length > 1)) return <Empty>After the first over there is a run rate.</Empty>
  return (
    <>
      <Frame>
        <LineChart data={rows} margin={MARGIN}>
          <CartesianGrid vertical={false} stroke="var(--color-line)" />
          <XAxis dataKey="over" {...AXIS} />
          <YAxis {...AXIS} axisLine={false} />
          <Tooltip {...TOOLTIP} cursor={{ stroke: 'var(--color-faint)' }} labelFormatter={(over) => `After over ${over}`} />
          <Legend {...LEGEND} iconType="plainline" iconSize={16} />
          {innings.map(({ team, innings: number }) => (
            <Line key={team} dataKey={team} stroke={COLOURS[number - 1]} strokeWidth={2} dot={{ r: 0 }} isAnimationActive={false} />
          ))}
          {innings.length === 2 && (
            // The same team, so the same colour. Dashed: what it needs, not what it has
            <Line dataKey="needed" name={`${innings[1].team} needs`} stroke={COLOURS[1]} strokeWidth={2} strokeDasharray="4 4" dot={false} isAnimationActive={false} />
          )}
        </LineChart>
      </Frame>
      <p className="mt-2 text-sm text-soft">
        Runs per over up to that moment, over after over.
        {innings.length === 2 && ' If the dashed line climbs above the solid one, the chase is falling behind.'}
      </p>
    </>
  )
}

const LINES: Record<number, string> = { 4: 'stroke-four', 6: 'stroke-six' }

function WagonWheel({ innings }: { innings: Innings[] }) {
  const [number, setNumber] = useState(innings.at(-1)!.innings)
  const [batter, setBatter] = useState(0) // 0: the whole team
  const one = innings.find((each) => each.innings === number) ?? innings[0]
  const shots = one.wagonWheel.filter(({ batterId }) => !batter || batterId === batter)
  const count = (runs: number) => shots.filter((shot) => shot.runs === runs).length
  const text = (number: number, one: string, many: string) => `${number} ${number === 1 ? one : many}`
  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        {innings.length > 1 && (
          <Choice
            label="Team"
            names={innings.map((each) => ({ key: each.innings, name: each.team }))}
            chosen={one.innings}
            onChoose={(key) => {
              setNumber(key)
              setBatter(0) // the other team has other batters
            }}
          />
        )}
        <select
          aria-label="Batter"
          value={batter}
          onChange={(event) => setBatter(Number(event.target.value))}
          className="min-h-11 min-w-0 flex-1 rounded-xl border border-line bg-[#101412] px-3 text-sm text-ink lg:min-h-8"
        >
          <option value={0}>All batters</option>
          {one.batters.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <svg viewBox="-1.32 -1.32 2.64 2.64" fill="none" className="mx-auto mt-3 w-full max-w-72 lg:max-w-96" aria-hidden>
        <circle r="1" className="fill-four/8 stroke-white/25" strokeWidth="0.012" />
        <rect x="-0.045" y="-0.16" width="0.09" height="0.32" rx="0.01" className="fill-white/15" />
        {shots.map((shot, place) => {
          const { x, y } = landing(shot.zone, shot.runs, place)
          return (
            <path
              key={place}
              d={`M0 -0.13L${x} ${y}`}
              strokeWidth={shot.runs >= 4 ? 0.022 : 0.012}
              strokeLinecap="round"
              className={LINES[shot.runs] ?? 'stroke-white/35'}
            />
          )
        })}
      </svg>
      <p className="mt-2 text-center text-sm text-soft tabular-nums">
        {shots.length} scoring shots: <span className="text-four">{text(count(4), 'four', 'fours')}</span>,{' '}
        <span className="text-six">{text(count(6), 'six', 'sixes')}</span>,{' '}
        {text(shots.length - count(4) - count(6), 'other', 'others')}
      </p>
    </>
  )
}

function Partnerships({ innings }: { innings: Innings[] }) {
  const most = Math.max(...innings.flatMap((one) => one.partnerships.map(({ runs }) => runs)), 1)
  return (
    <div className="grid gap-x-10 gap-y-6 lg:grid-cols-2">
      {innings.map(({ innings: number, team, partnerships, batters }) => (
        <div key={number}>
          <h3 className="mb-3 text-sm font-semibold">{team}</h3>
          <ol className="grid gap-3">
            {partnerships.map(({ batterIds, runs, balls, out }, place) => (
              <li key={place} className="text-sm">
                <p className="mb-1.5 flex items-baseline justify-between gap-2">
                  <span className="min-w-0 text-soft">
                    {batterIds.map((id, side) => (
                      <span key={id}>
                        {side > 0 && ' and '}
                        <PlayerName id={id} name={batters.find((one) => one.id === id)?.name ?? '?'} short />
                      </span>
                    ))}
                  </span>
                  <span className="whitespace-nowrap tabular-nums">
                    <b className="font-semibold">
                      {runs}
                      {!out && '*'}
                    </b>{' '}
                    <span className="text-faint">({balls})</span>
                  </span>
                </p>
                <div className="h-1.5" aria-hidden>
                  <div
                    className="h-full min-w-1 rounded-r-full"
                    style={{ width: `${(runs / most) * 100}%`, background: COLOURS[number - 1] }}
                  />
                </div>
              </li>
            ))}
          </ol>
        </div>
      ))}
      <p className="text-xs text-faint">Runs and balls together. * means they were not separated.</p>
    </div>
  )
}
