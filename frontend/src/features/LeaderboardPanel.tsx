import { useQuery } from '@tanstack/react-query'
import { motion } from 'motion/react'
import { Empty, Waiting } from '../components'
import { api } from '../lib/api'
import { useSession } from '../lib/session'
import type { Leaderboard } from '../lib/types'
import { useMatch } from '../store/match'

/** The question for useQuery. */
export function useLeaderboard() {
  const loopNo = useMatch((match) => match.loopNo)
  const userId = useSession((session) => session.user?.id)
  return {
    queryKey: ['leaderboard', loopNo, userId],
    queryFn: () => api<Leaderboard>('/api/matches/demo/leaderboard'),
  }
}

export default function LeaderboardPanel() {
  const userId = useSession((session) => session.user?.id)
  const { data, error, refetch } = useQuery(useLeaderboard())
  if (!data) return <Waiting error={error} retry={refetch} />

  return (
    <>
      {data.me && (
        <p className="mb-4 flex items-baseline justify-between gap-3">
          <span className="text-soft">You are number {data.me.rank}</span>
          <span className="numerals text-3xl leading-none">
            {data.me.points} <span className="font-sans text-sm font-normal text-faint">points</span>
          </span>
        </p>
      )}
      {data.leaderboard.length === 0 && <Empty>Nobody has points in this match yet. Guess the next over and be the first.</Empty>}
      <ol className="tabular-nums">
        {data.leaderboard.map((row) => (
          <motion.li
            key={row.userId}
            layout // somebody overtakes: the rows slide past each other
            transition={{ type: 'spring', bounce: 0, duration: 0.5 }}
            className={`flex items-baseline gap-3 border-t border-line py-2.5 ${row.userId === userId ? 'font-semibold text-ink' : 'text-soft'}`}
          >
            <span className={`w-6 ${row.rank === 1 ? 'text-six' : 'text-faint'}`}>{row.rank}</span>
            <span className="min-w-0 flex-1 truncate">{row.name}</span>
            <span className="text-xs font-normal text-faint">{row.exact} exact</span>
            <span className="w-10 text-right text-ink">{row.points}</span>
          </motion.li>
        ))}
      </ol>
      {data.lastWinner && (
        <p className="mt-4 text-sm text-faint">
          {data.lastWinner.name} won the last match with {data.lastWinner.points} points.
        </p>
      )}
    </>
  )
}
