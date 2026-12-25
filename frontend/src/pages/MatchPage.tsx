import { useQueryClient } from '@tanstack/react-query'
import { lazy, type ReactNode, Suspense, useEffect, useMemo, useState } from 'react'
import { Panel, Tabs, useMedia, Waiting } from '../components'
import AdminPanel from '../features/AdminPanel'
import AskBar from '../features/AskBar'
import CatchUp from '../features/CatchUp'
import ChatPanel from '../features/ChatPanel'
import Feed from '../features/Feed'
import GuessResult from '../features/GuessResult'
import Intro, { useIntro } from '../features/Intro'
import LeaderboardPanel from '../features/LeaderboardPanel'
import PredictPanel, { MyGuesses } from '../features/PredictPanel'
import Scoreboard, { useMatchInfo } from '../features/Scoreboard'
import ScorecardPanel from '../features/ScorecardPanel'
import Stage from '../features/Stage'
import { api } from '../lib/api'
import { lastSeen, saveSeen, WORTH_IT } from '../lib/catchup'
import { chatReply, connectionLost } from '../lib/chat'
import { liveScorecard } from '../lib/lastScorecard'
import { isVisible } from '../lib/watching'
import { useSession } from '../lib/session'
import { connect } from '../lib/socket'
import type { Ball, Prediction, WinChance } from '../lib/types'
import { withPoint } from '../lib/winChance'
import { resultOf, useMatch } from '../store/match'

// Loaded only when somebody opens the tab: the chart package is as big as the rest of the website
const GraphsPanel = lazy(() => import('../features/GraphsPanel'))

const PANELS = {
  Live: <Feed />,
  Scorecard: <ScorecardPanel />,
  Graphs: (
    <Suspense fallback={<Waiting error={null} retry={() => {}} lines={6} />}>
      <GraphsPanel />
    </Suspense>
  ),
  Predict: <PredictPanel />,
  Chat: <ChatPanel />,
  Leaders: <LeaderboardPanel />,
  Guesses: <MyGuesses />,
  Admin: <AdminPanel />,
} satisfies Record<string, ReactNode>
type Name = keyof typeof PANELS

const MATCH: Name[] = ['Live', 'Scorecard', 'Graphs']
const FANS: Name[] = ['Chat', 'Leaders']

/** The tab a list of tabs begins with. Without a network, only the scorecard has something. */
const firstOf = (names: Name[]) =>
  !navigator.onLine && names.includes('Scorecard') ? 'Scorecard' : names[0]

export default function MatchPage() {
  useLiveMatch()
  // One big screen: the ground in the middle, a panel on each side. A phone has it all in a column
  const wide = useMedia('(min-width: 1024px)')
  return (
    <>
      <h1 className="sr-only">Krikbuzz Gully League, live</h1>
      {wide ? <Wide /> : <Narrow />}
    </>
  )
}

function useFanTabs(): Name[] {
  const user = useSession((session) => session.user)
  const more: Name[] = user?.role === 'admin' ? ['Guesses', 'Admin'] : ['Guesses']
  return user ? [...FANS, ...more] : FANS
}

function Wide() {
  const intro = useIntro(true)
  const [replay, setReplay] = useState<Ball | null>(null)
  const roomy = useMedia('(min-width: 1360px)')
  const [left, right] = roomy ? [392, 360] : [324, 304]
  // The ground stays clear of what floats over it
  const inset = useMemo(
    () => ({ top: 330, right: right + 24, bottom: 124, left: left + 24 }),
    [left, right],
  )
  return (
    <div className="absolute inset-0 overflow-hidden">
      <Stage inset={inset} entering={intro} replay={replay} />
      <Intro on={intro} />

      <Appear on={!intro} className="absolute top-20 bottom-12 left-4" style={{ width: left }}>
        <SidePanel names={MATCH} label="The match" />
      </Appear>
      <Appear on={!intro} delay={0.08} className="absolute top-20 right-4 bottom-12 flex flex-col gap-3" style={{ width: right }}>
        <Panel className="px-5 py-4" aria-label="Predict">
          {PANELS.Predict}
        </Panel>
        <SidePanel names={useFanTabs()} label="Fans" />
      </Appear>
      {/* The ground lies behind, so it can be turned: only the parts themselves take the mouse */}
      <Appear
        on={!intro}
        delay={0.16}
        className="pointer-events-none absolute top-[4.75rem]"
        style={{ left: inset.left, right: inset.right }}
      >
        <Scoreboard />
      </Appear>
      <Appear
        on={!intro}
        delay={0.24}
        className="pointer-events-none absolute bottom-12 px-4 *:pointer-events-auto"
        style={{ left: inset.left, right: inset.right }}
      >
        <GuessResult />
        <CatchUp onShow={setReplay} />
        <AskBar />
      </Appear>
      <Appear on={!intro} delay={0.3} className="absolute inset-x-0 bottom-0">
        <StatusLine />
      </Appear>
    </div>
  )
}

function SidePanel({ names, label }: { names: Name[]; label: string }) {
  const [open, setOpen] = useState(() => firstOf(names))
  const name = names.includes(open) ? open : names[0] // the admin tab goes with the log out
  return (
    <Panel className="flex h-full min-h-0 flex-1 flex-col gap-1 p-3">
      <Tabs label={label} names={names} open={name} onOpen={setOpen} />
      <div
        key={name}
        role="tabpanel"
        aria-label={name}
        tabIndex={-1}
        className={`min-h-0 flex-1 animate-arrive px-1.5 pt-3 pb-2 ${name === 'Chat' ? '' : 'overflow-y-auto fade-end pb-6'}`}
      >
        {PANELS[name]}
      </div>
    </Panel>
  )
}

// The floodlights stand behind the scoreboard, so the canvas begins further up than the ground
const PHONE_INSET = { top: 166, right: 0, bottom: 10, left: 0 }

function Narrow() {
  const [replay, setReplay] = useState<Ball | null>(null)
  const names: Name[] = [...MATCH, 'Predict', ...useFanTabs()]
  const [open, setOpen] = useState<Name>(() => firstOf(names))
  const name = names.includes(open) ? open : 'Live'
  const [entering, setEntering] = useState(true)
  useEffect(() => {
    const timer = setTimeout(() => setEntering(false), 2600)
    return () => clearTimeout(timer)
  }, [])
  return (
    <div className="mx-auto max-w-2xl px-3 pt-4 pb-28">
      <div className="pointer-events-none relative z-1">
        <Scoreboard />
      </div>
      <div className="relative -mx-3 -mt-40 h-100 sm:h-120">
        <Stage inset={PHONE_INSET} entering={entering} replay={replay} />
      </div>
      <Panel className="relative p-3">
        <Tabs label="The match" names={names} open={name} onOpen={setOpen} />
        <div key={name} role="tabpanel" aria-label={name} className="animate-arrive px-1 pt-4 pb-1">
          {PANELS[name]}
        </div>
      </Panel>
      <div className="fixed inset-x-0 bottom-0 z-10 bg-linear-to-t from-night via-night/85 to-transparent px-3 pt-8 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        <GuessResult />
        <CatchUp onShow={setReplay} />
        <AskBar />
      </div>
    </div>
  )
}

/** Comes up softly when the intro is over, each part a little later than the one before. */
function Appear({
  on,
  delay = 0,
  className,
  style,
  children,
}: {
  on: boolean
  delay?: number
  className: string
  style?: React.CSSProperties
  children: ReactNode
}) {
  return (
    <div
      inert={!on}
      className={`transition-[opacity,translate] duration-700 ease-out-soft ${on ? '' : 'translate-y-3 opacity-0'} ${className}`}
      style={{ ...style, transitionDelay: on ? `${delay}s` : '0s' }}
    >
      {children}
    </div>
  )
}

function StatusLine() {
  const { connected, status, loopNo, lastSeq } = useMatch()
  const viewers = useMatchInfo()?.viewers
  const live = connected && status === 'live'
  return (
    <footer className="flex h-9 items-center gap-5 px-5 text-xs text-faint tabular-nums">
      <span className="flex items-center gap-2">
        <span className={`size-1.5 rounded-full ${live ? 'bg-four' : 'bg-six'}`} />
        {!connected ? 'Reconnecting' : live ? 'Live' : 'Paused'}
      </span>
      {loopNo && <span>Match {loopNo}</span>}
      {lastSeq !== null && <span>Ball {lastSeq.toLocaleString('en-IN')}</span>}
      {/* At least this fan: the server counts every 3 seconds, so its first answer can be 0 */}
      {viewers !== undefined && <span>{Math.max(viewers, 1)} watching</span>}
      <span className="ml-auto">
        Drag the ground to turn it. Press <kbd className="font-sans text-soft">/</kbd> to ask.
      </span>
    </footer>
  )
}

/** Keeps the store up to date for as long as this page is open. */
function useLiveMatch() {
  const queryClient = useQueryClient()

  useEffect(() => {
    const { receive, setConnected, showGuessResult } = useMatch.getState()
    const askAgain = (...keys: string[]) => {
      for (const key of keys) queryClient.invalidateQueries({ queryKey: [key] })
    }
    let newest = 0
    // Also when its tab is closed: this is what a fan has when the network goes
    const keepScorecard = () =>
      queryClient.prefetchQuery({ queryKey: ['scorecard', 'now'], queryFn: liveScorecard })

    // What did the fan really see? A ball in a hidden tab doesn't count. When they come back, or
    // open the page again, we offer what is in between
    const seen = () => {
      const { lastSeq, offerMissed } = useMatch.getState()
      if (!isVisible() || lastSeq === null) return
      const before = lastSeen()
      if (before && lastSeq - before >= WORTH_IT) offerMissed(before, lastSeq)
      saveSeen(lastSeq)
    }
    document.addEventListener('visibilitychange', seen)

    const disconnect = connect({
      lastSeq: () => useMatch.getState().lastSeq,
      onConnection: (connected) => {
        setConnected(connected)
        if (!connected) connectionLost()
      },
      onMessage: (message) => {
        const firstVisit = useMatch.getState().lastSeq === null
        receive(message)
        // Not for a snapshot after a break: its missed balls follow, and receive() has made the offer
        if (message.type === 'ball' ? isVisible() : message.type === 'snapshot' && firstVisit) {
          if (message.type === 'ball') saveSeen(message.seq)
          else seen()
        }
        if (message.type === 'chat_sent' || message.type === 'chat_error') chatReply(message)
        // An over has been scored. The result first, from the guess we know: when a T20 has just
        // ended, the server already gives us the guesses of the next one
        if (message.type === 'leaderboard') {
          const mine = queryClient.getQueryData<{ predictions: Prediction[] }>([
            'predictions',
            message.loopNo,
          ])
          const result = resultOf(message, mine?.predictions)
          if (result) showGuessResult(result)
          askAgain('predictions', 'leaderboard')
        }
        if (message.type === 'innings_summary') askAgain('summary')
        if (message.type === 'win_chance') {
          queryClient.setQueryData<WinChance>(['win-chance', message.loopNo], (old) => withPoint(old, message))
        }
        // Only for new balls. After a break, the missed ones come all at once
        if (message.type === 'ball' && message.seq > newest) {
          askAgain('scorecard')
          if (message.events.some((event) => event === 'over_end' || event === 'innings_end')) {
            askAgain('graphs')
            keepScorecard()
          }
        }
        // All out in over 15: a guess for over 16 is void now, and no message says so. The worker
        // marks it a moment after the ball, so we wait a little
        if (message.type === 'ball' && message.seq > newest && message.events.includes('innings_end')) {
          setTimeout(() => askAgain('predictions'), 3000)
        }
        // Every new connection starts with a snapshot. Get what we missed in the meantime
        if (message.type === 'snapshot') {
          newest = message.latestSeq
          askAgain('chat', 'scorecard', 'graphs', 'match', 'summary', 'leaderboard', 'predictions', 'win-chance')
          keepScorecard()
        }
        // The first visit: a snapshot has the score, but no balls. 140 are a whole innings, so the
        // ground gets all its shots, and we can count what the batters have (lib/stats.ts)
        if (message.type === 'snapshot' && useMatch.getState().balls.length === 0) {
          const since = Math.max(message.latestSeq - 140, 0)
          api<{ balls: Ball[] }>(`/api/matches/demo/balls?since=${since}`)
            .then(({ balls }) => useMatch.getState().addOlder(balls))
            .catch(() => {}) // the feed then starts with the next ball
        }
      },
    })
    return () => {
      document.removeEventListener('visibilitychange', seen)
      disconnect()
    }
  }, [queryClient])
}
