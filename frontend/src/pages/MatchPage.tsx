import { useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useState } from 'react'
import AdminPanel from '../features/AdminPanel'
import ChatPanel from '../features/ChatPanel'
import Feed from '../features/Feed'
import LeaderboardPanel from '../features/LeaderboardPanel'
import PredictPanel from '../features/PredictPanel'
import Scoreboard from '../features/Scoreboard'
import ScorecardPanel from '../features/ScorecardPanel'
import { api } from '../lib/api'
import { chatReply, connectionLost } from '../lib/chat'
import { useSession } from '../lib/session'
import { connect } from '../lib/socket'
import type { Ball } from '../lib/types'
import { useMatch } from '../store/match'

// Loaded only when somebody opens the tab: the chart package is as big as the rest of the website
const GraphsPanel = lazy(() => import('../features/GraphsPanel'))

const MAIN = ['Live', 'Scorecard', 'Graphs'] as const
const SIDE = ['Predict', 'Chat', 'Leaderboard'] as const
type Main = (typeof MAIN)[number]
type Side = (typeof SIDE)[number]

export default function MatchPage() {
  const isAdmin = useSession((session) => session.user?.role === 'admin')
  // A phone shows one part. A wide screen (lg) shows a main part, and next to it all of SIDE
  const [main, setMain] = useState<Main>('Live')
  const [side, setSide] = useState<Side | null>(null) // null: the phone shows the main part
  useLiveMatch()

  const tab = (name: string, isOpen: boolean, open: () => void, more = '') => (
    <button
      key={name}
      aria-pressed={isOpen}
      onClick={open}
      className={`min-h-11 flex-auto cursor-pointer rounded border border-stone-300 bg-white px-3 aria-pressed:border-green-900 aria-pressed:bg-green-900 aria-pressed:text-white ${more}`}
    >
      {name}
    </button>
  )
  const openMain = (name: Main) => {
    setMain(name)
    setSide(null)
  }

  return (
    <>
      <h1 className="sr-only">Krikbuzz Gully League, live</h1>
      <Scoreboard />
      {isAdmin && <AdminPanel />}

      <div className="my-4 flex flex-wrap gap-2 lg:hidden">
        {MAIN.map((name) => tab(name, !side && main === name, () => openMain(name)))}
        {SIDE.map((name) => tab(name, side === name, () => setSide(name)))}
      </div>

      <div className="grid items-start gap-4 lg:mt-4 lg:grid-cols-[2fr_1fr]">
        <div className={`min-w-0 ${side ? 'hidden lg:block' : ''}`}>
          <div className="mb-4 hidden gap-2 lg:flex">
            {MAIN.map((name) => tab(name, main === name, () => openMain(name)))}
          </div>
          {main === 'Live' && <Feed />}
          {main === 'Scorecard' && <ScorecardPanel />}
          {main === 'Graphs' && (
            <Suspense fallback={<p>Loading…</p>}>
              <GraphsPanel />
            </Suspense>
          )}
        </div>
        <div className="grid min-w-0 gap-4">
          <div className={side === 'Predict' ? '' : 'hidden lg:block'}>
            <PredictPanel />
          </div>
          <div className={side === 'Chat' ? '' : 'hidden lg:block'}>
            <ChatPanel />
          </div>
          <div className={side === 'Leaderboard' ? '' : 'hidden lg:block'}>
            <LeaderboardPanel />
          </div>
        </div>
      </div>
    </>
  )
}

/** Keeps the store up to date for as long as this page is open. */
function useLiveMatch() {
  const queryClient = useQueryClient()

  useEffect(() => {
    const { receive, setConnected } = useMatch.getState()
    const askAgain = (...keys: string[]) => {
      for (const key of keys) queryClient.invalidateQueries({ queryKey: [key] })
    }
    let newest = 0

    return connect({
      lastSeq: () => useMatch.getState().lastSeq,
      onConnection: (connected) => {
        setConnected(connected)
        if (!connected) connectionLost()
      },
      onMessage: (message) => {
        receive(message)
        if (message.type === 'chat_sent' || message.type === 'chat_error') chatReply(message)
        // An over has been scored: ask for the points again
        if (message.type === 'leaderboard') askAgain('predictions', 'leaderboard')
        // Only for new balls. After a break, the missed ones come all at once
        if (message.type === 'ball' && message.seq > newest) {
          askAgain('scorecard')
          if (message.events.some((event) => event === 'over_end' || event === 'innings_end')) {
            askAgain('graphs')
          }
        }
        // Every new connection starts with a snapshot. Get what we missed in the meantime
        if (message.type === 'snapshot') {
          newest = message.latestSeq
          askAgain('chat', 'scorecard', 'graphs')
        }
        // The first visit: a snapshot has the score, but no balls. Get the last 60 for the feed
        if (message.type === 'snapshot' && useMatch.getState().balls.length === 0) {
          const since = Math.max(message.latestSeq - 60, 0)
          api<{ balls: Ball[] }>(`/api/matches/demo/balls?since=${since}`)
            .then(({ balls }) => useMatch.getState().addOlder(balls))
            .catch(() => {}) // the feed then starts with the next ball
        }
      },
    })
  }, [queryClient])
}
