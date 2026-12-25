import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useSession } from '../lib/session'
import AdminPanel from './AdminPanel'
import ChatPanel from './ChatPanel'
import LeaderboardPanel, { useLeaderboard } from './LeaderboardPanel'
import { MyGuesses } from './PredictPanel'

/** The other fans: the three best guessers in one line, and the chat. The line opens all of them. */
export default function FansPanel() {
  const user = useSession((session) => session.user)
  const { data } = useQuery(useLeaderboard())
  const [all, setAll] = useState(false)
  const top = data?.leaderboard.slice(0, 3) ?? []
  return (
    <div className="flex h-full min-h-0 flex-col">
      <button
        aria-expanded={all}
        onClick={() => setAll(!all)}
        className="press -mx-2 flex min-h-11 items-center gap-3 rounded-lg px-2 text-left text-sm text-soft hover:bg-fill hover:text-ink"
      >
        <span className="min-w-0 flex-1 truncate tabular-nums">
          {top.length === 0
            ? 'Best guessers: nobody yet'
            : top.map((row, place) => (
                <span key={row.userId}>
                  {place > 0 && ', '}
                  {row.name} <b className="font-semibold text-ink">{row.points}</b>
                </span>
              ))}
        </span>
        <span className="text-faint">{all ? 'Chat' : 'All'}</span>
      </button>
      <div key={String(all)} className="min-h-0 flex-1 animate-arrive border-t border-line pt-3">
        {all ? (
          <div className="grid max-h-full gap-6 overflow-y-auto">
            <section aria-label="Best guessers">
              <LeaderboardPanel />
            </section>
            {user && (
              <section>
                <h2 className="mb-1 text-sm font-semibold">My guesses</h2>
                <MyGuesses />
              </section>
            )}
            {user?.role === 'admin' && (
              <section>
                <h2 className="mb-2 text-sm font-semibold">Admin</h2>
                <AdminPanel />
              </section>
            )}
          </div>
        ) : (
          <ChatPanel />
        )}
      </div>
    </div>
  )
}
