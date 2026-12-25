import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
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

/** Under the score: who is ahead. Changes after every over. Tap it, and it says why. */
export default function WinBar() {
  const { data } = useQuery(useWinChance())
  const [open, setOpen] = useState(false)
  useEffect(() => {
    if (!open) return
    const timer = setTimeout(() => setOpen(false), 9000)
    return () => clearTimeout(timer)
  }, [open])
  const newest = data?.points.at(-1)
  if (!data || !newest) return null
  const [first, second] = data.teams
  const { chance, why } = newest
  return (
    <div className="pointer-events-auto relative w-full max-w-80">
      <button aria-expanded={open} onClick={() => setOpen(!open)} className="press block w-full py-1">
        <span className="mb-1 flex justify-between text-xs text-soft tabular-nums">
          <span>
            {first} <b className="font-semibold text-ink">{chance}%</b>
          </span>
          <span className="text-faint">win chance, {open ? 'close' : 'why?'}</span>
          <span>
            <b className="font-semibold text-ink">{100 - chance}%</b> {second}
          </span>
        </span>
        {/* The same two colours as in the graphs */}
        <span className="flex h-1.5 gap-0.5 overflow-hidden rounded-full" aria-hidden>
          <span className="bg-ink transition-[width] duration-1000 ease-out-soft" style={{ width: `${chance}%` }} />
          <span className="flex-1 bg-second" />
        </span>
      </button>
      {open && (
        <p className="ai-line absolute -inset-x-12 top-full z-1 bg-radial-[closest-side] from-night via-night/85 to-transparent px-12 py-5 text-center text-pretty max-lg:-inset-x-4 max-lg:px-6">
          {why}
        </p>
      )}
    </div>
  )
}
