import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { useSession } from '../lib/session'
import type { Leaderboard } from '../lib/types'
import { useMatch } from '../store/match'

export default function LeaderboardPanel() {
  const loopNo = useMatch((match) => match.loopNo)
  const userId = useSession((session) => session.user?.id)
  const { data, error, isPending } = useQuery({
    queryKey: ['leaderboard', loopNo, userId],
    queryFn: () => api<Leaderboard>('/api/matches/demo/leaderboard'),
    refetchInterval: 30_000,
  })

  return (
    <section className="rounded bg-white p-4">
      <h2 className="mb-2 font-bold">Leaderboard</h2>
      {isPending && <p>Loading…</p>}
      {error && !data && <p className="text-red-700">{error.message}</p>}
      {data?.leaderboard.length === 0 && <p>Nobody has points in this match yet.</p>}
      {data && data.leaderboard.length > 0 && (
        <table className="w-full tabular-nums">
          <thead className="text-left text-sm">
            <tr>
              <th className="w-10">#</th>
              <th>Fan</th>
              <th className="text-right">Exact</th>
              <th className="text-right">Points</th>
            </tr>
          </thead>
          <tbody>
            {data.leaderboard.map((row) => (
              <tr
                key={row.userId}
                className={`border-t border-stone-200 ${row.userId === userId ? 'font-bold' : ''}`}
              >
                <td className="py-1">{row.rank}</td>
                <td className="wrap-anywhere">{row.name}</td>
                <td className="text-right">{row.exact}</td>
                <td className="text-right">{row.points}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {data?.me && (
        <p className="mt-3">
          You are number {data.me.rank} with {data.me.points} points.
        </p>
      )}
      {data?.lastWinner && (
        <p className="mt-3 text-sm">
          Last match: {data.lastWinner.name} won with {data.lastWinner.points} points.
        </p>
      )}
    </section>
  )
}
