import { useQuery } from '@tanstack/react-query'
import { CartesianGrid, Line, LineChart, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Empty, Waiting } from '../components'
import type { WinPoint } from '../lib/types'
import { placeOf, turningPoint } from '../lib/winChance'
import { useWinChance } from './WinBar'

const TICK = { fill: 'var(--color-faint)', fontSize: 12 }

/** One line through the whole match. Up is good for the team that batted first. */
export default function WinChance({ loop }: { loop?: string }) {
  const { data, error, refetch } = useQuery(useWinChance(loop))
  if (!data) return <Waiting error={error} retry={refetch} lines={6} />
  const { teams, points } = data
  if (points.length < 2) return <Empty>After two overs you can see here who is ahead.</Empty>

  const [first, second] = teams
  const rows = points.map((point) => ({ ...point, place: placeOf(point) }))
  const turn = turningPoint(points)
  return (
    <>
      <p className="flex justify-between text-sm text-soft">
        <span>↑ {first} wins</span>
        <span className="text-faint">chance in per cent</span>
      </p>
      <div className="graph-draw mt-1 h-56 lg:h-[clamp(14rem,40vh,26rem)]" aria-hidden>
        <ResponsiveContainer>
          <LineChart data={rows} margin={{ left: -24, right: 8, top: 6, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            <XAxis
              dataKey="place"
              type="number"
              domain={[1, 40]}
              ticks={[1, 10, 20, 30, 40]}
              tickFormatter={(place: number) => String(place > 20 ? place - 20 : place)}
              tick={TICK}
              tickLine={false}
              stroke="var(--color-line)"
            />
            <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tick={TICK} tickLine={false} axisLine={false} />
            <ReferenceLine y={50} stroke="var(--color-faint)" strokeDasharray="3 4" />
            <ReferenceLine x={20.5} stroke="var(--color-line)" />
            <Tooltip cursor={{ stroke: 'var(--color-faint)' }} content={<Tip teams={teams} />} />
            <Line dataKey="chance" stroke="var(--color-ink)" strokeWidth={2} dot={false} isAnimationActive={false} />
            {turn && (
              <ReferenceDot x={placeOf(turn)} y={turn.chance} r={5} fill="var(--color-ink)" stroke="#101412" strokeWidth={2} />
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="flex justify-between text-sm text-soft">
        <span>↓ {second} wins</span>
        <span className="text-faint">overs of innings 1, then 2</span>
      </p>
      {turn && (
        <p className="mt-4 rounded-xl bg-fill px-3.5 py-3 text-sm text-soft">
          <b className="block font-semibold text-ink">
            Turning point: over {turn.over}, innings {turn.innings}
          </b>
          {first} went from {turn.before}% to {turn.chance}%. {turn.why}
        </p>
      )}
    </>
  )
}

type TipProps = { teams: string[]; active?: boolean; payload?: readonly { payload: WinPoint }[] }

function Tip({ teams, active, payload }: TipProps) {
  const point = payload?.[0]?.payload
  if (!active || !point) return null
  return (
    <div className="max-w-60 rounded-xl border border-white/12 bg-[#101412] px-3 py-2 text-sm whitespace-normal">
      <p className="text-soft">
        Innings {point.innings}, over {point.over}
      </p>
      <p className="font-semibold">
        {teams[0]} {point.chance}%, {teams[1]} {100 - point.chance}%
      </p>
      <p className="mt-1 text-soft">{point.why}</p>
    </div>
  )
}
