import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import ChatPanel from '../features/ChatPanel'
import Feed from '../features/Feed'
import LeaderboardPanel from '../features/LeaderboardPanel'
import PredictPanel from '../features/PredictPanel'
import Scoreboard from '../features/Scoreboard'
import { api } from '../lib/api'
import { chatReply, connectionLost } from '../lib/chat'
import { connect } from '../lib/socket'
import type { Ball } from '../lib/types'
import { useMatch } from '../store/match'

const TABS = ['Live', 'Chat', 'Predict', 'Leaderboard'] as const
type Tab = (typeof TABS)[number]

export default function MatchPage() {
  const [tab, setTab] = useState<Tab>('Live')
  useLiveMatch()

  // On a phone one part at a time, on a wide screen (lg) all of them
  const show = (name: Tab) => (tab === name ? 'block' : 'hidden lg:block')

  return (
    <>
      <h1 className="sr-only">Krikbuzz Gully League, live</h1>
      <Scoreboard />

      <div className="my-4 flex gap-2 lg:hidden">
        {TABS.map((name) => (
          <button
            key={name}
            aria-pressed={tab === name}
            onClick={() => setTab(name)}
            className="min-h-11 flex-auto cursor-pointer rounded border border-stone-300 bg-white px-1 text-sm aria-pressed:border-green-900 aria-pressed:bg-green-900 aria-pressed:text-white"
          >
            {name}
          </button>
        ))}
      </div>

      <div className="grid items-start gap-4 lg:mt-4 lg:grid-cols-[2fr_1fr]">
        <div className={show('Live')}>
          <Feed />
        </div>
        <div className="grid min-w-0 gap-4">
          <div className={show('Chat')}>
            <ChatPanel />
          </div>
          <div className={show('Predict')}>
            <PredictPanel />
          </div>
          <div className={show('Leaderboard')}>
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
        if (message.type === 'leaderboard') {
          queryClient.invalidateQueries({ queryKey: ['predictions'] })
          queryClient.invalidateQueries({ queryKey: ['leaderboard'] })
        }
        // Every new connection starts with a snapshot. Get the chat we missed
        if (message.type === 'snapshot') queryClient.invalidateQueries({ queryKey: ['chat'] })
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
