import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { WinChance } from '../lib/types'
import { useMatch } from '../store/match'

/** The question for useQuery. New points come through the socket: MatchPage puts them in. */
export function useWinChance(loop?: string) {
  const now = useMatch((match) => match.loopNo)
  const loopNo = loop ? Number(loop) : now
  return {
    queryKey: ['win-chance', loopNo],
    queryFn: () => api<WinChance>(`/api/matches/demo/win-chance?loop=${loopNo}`),
    enabled: loopNo !== null,
  }
}

/** Under the score: who is ahead. Changes after every over. */
export default function WinBar() {
  const { data } = useQuery(useWinChance())
  const newest = data?.points.at(-1)
  if (!data || !newest) return null
  const [first, second] = data.teams
  const { chance, why } = newest
  return (
    <div className="w-full max-w-72" title={why}>
      <p className="mb-1 flex justify-between text-xs text-soft tabular-nums">
        <span>
          {first} <b className="font-semibold text-ink">{chance}%</b>
        </span>
        <span className="text-faint">win chance</span>
        <span>
          <b className="font-semibold text-ink">{100 - chance}%</b> {second}
        </span>
      </p>
      {/* The same two colours as in the graphs */}
      <div className="flex h-1.5 gap-0.5 overflow-hidden rounded-full" aria-hidden>
        <span className="bg-ink transition-[width] duration-700 ease-out-soft" style={{ width: `${chance}%` }} />
        <span className="flex-1 bg-second" />
      </div>
    </div>
  )
}
