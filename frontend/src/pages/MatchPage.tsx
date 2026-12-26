import { useQueryClient } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'motion/react'
import { lazy, type ReactNode, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router'
import { Panel, useMedia, Waiting } from '../components'
import AskBar from '../features/AskBar'
import Broadcast from '../features/Broadcast'
import CatchUp from '../features/CatchUp'
import FansPanel from '../features/FansPanel'
import Feed from '../features/Feed'
import GuessResult from '../features/GuessResult'
import Intro, { useIntro } from '../features/Intro'
import OnAir from '../features/OnAir'
import PredictPanel from '../features/PredictPanel'
import Scoreboard, { ScoreLine } from '../features/Scoreboard'
import ScorecardPanel from '../features/ScorecardPanel'
import Stage from '../features/Stage'
import { api } from '../lib/api'
import { lastSeen, momentText, saveSeen, WORTH_IT } from '../lib/catchup'
import { chatReply, connectionLost } from '../lib/chat'
import { liveScorecard } from '../lib/lastScorecard'
import { connect } from '../lib/socket'
import { voiceArrived } from '../lib/sound'
import { scoreText } from '../lib/stats'
import type { Ball, Prediction, WinChance } from '../lib/types'
import { isVisible } from '../lib/watching'
import { withPoint } from '../lib/winChance'
import { resultOf, useMatch } from '../store/match'
import SeasonPage from './SeasonPage'

// Loaded only when somebody opens the tab: the chart package is as big as the rest of the website
const GraphsPanel = lazy(() => import('../features/GraphsPanel'))

const VIEWS = {
  '/match/demo': 'live',
  '/match/demo/scorecard': 'scorecard',
  '/match/demo/graphs': 'graphs',
  '/season': 'season',
  '/match/demo/fans': 'fans', // only on a phone: a big screen always has them on the right
} as const
type View = (typeof VIEWS)[keyof typeof VIEWS]

// One page for all of these, so the ground stays when you go from one to the next. It flies into the
// corner and plays on there. Every place answers one question:
//
//   middle   what is happening?      score, ground, commentator, Ask
//   left     what just happened?     ball by ball
//   right    what about me?          guess, other fans, chat
//   menu     show me more            scorecard, graphs, season: over the left and the middle
export default function MatchPage() {
  useLiveMatch()
  useTitle()
  const { pathname } = useLocation()
  const wide = useMedia('(min-width: 1024px)')
  const view = VIEWS[pathname as keyof typeof VIEWS] ?? 'live'
  return (
    <>
      {view !== 'season' && <h1 className="sr-only">Krikbuzz Gully League, live</h1>}
      {wide ? <Wide view={view === 'fans' ? 'live' : view} /> : <Narrow view={view} />}
    </>
  )
}

/** The score in the browser's tab: a fan who reads something else still sees it. */
function useTitle() {
  const score = useMatch((match) => match.score)
  const text = score ? `${score.battingTeam} ${scoreText(score)} (${score.overs}) · Krikbuzz` : null
  useEffect(() => {
    if (!text) return
    const before = document.title
    document.title = text
    return () => {
      document.title = before
    }
  }, [text])
}

function Detail({ view }: { view: View }) {
  const both = useMedia('(min-width: 1280px)')
  if (view === 'scorecard') return <ScorecardPanel both={both} />
  if (view === 'season') return <SeasonPage />
  return (
    <Suspense fallback={<Waiting error={null} retry={() => {}} lines={6} />}>
      <GraphsPanel />
    </Suspense>
  )
}

const CORNER = { width: 176, height: 84 } // the small ground, next to a table or a graph

function Wide({ view }: { view: View }) {
  const intro = useIntro(view === 'live')
  const { replay, quiet, tapped, show, tap } = useReplay()
  const roomy = useMedia('(min-width: 1360px)')
  const { innerWidth, innerHeight } = useWindow()
  const [left, right] = roomy ? [336, 340] : [272, 296]
  const live = view === 'live'
  // Where the ground is: in the middle, clear of what floats over it, or in the corner
  const inset = useMemo(
    () =>
      live
        ? { top: 262, right: right + 32, bottom: 172, left: left + 32 }
        : { top: 76, right: innerWidth - CORNER.width - 12, bottom: innerHeight - 76 - CORNER.height, left: 12 },
    [live, left, right, innerWidth, innerHeight],
  )
  const middle = { left: left + 32, right: right + 32 }
  return (
    <div className="absolute inset-0 overflow-hidden">
      <Stage inset={inset} small={!live} entering={intro} replay={replay} quiet={quiet} />
      <Intro on={intro} />

      <Appear on={!intro && live} className="absolute top-20 bottom-4 left-5" style={{ width: left }}>
        <section aria-label="Ball by ball" className="h-full overflow-y-auto fade-end pr-2 pb-8 [scrollbar-width:none]">
          <Feed replay={replay} onReplay={tap} />
        </section>
      </Appear>
      <Appear on={!intro} delay={0.08} className="absolute top-20 right-4 bottom-4 flex flex-col gap-3" style={{ width: right }}>
        <div>
          <Panel className="px-5 py-4" aria-label="Predict">
            <PredictPanel />
          </Panel>
          <div className="*:*:mt-3 *:*:mb-0">
            <GuessResult />
          </div>
        </div>
        <Panel className="min-h-0 flex-1 px-5 py-3" aria-label="Fans">
          <FansPanel />
        </Panel>
      </Appear>
      {/* The ground lies behind, so it can be turned: only the parts themselves take the mouse */}
      <Appear on={!intro && live} delay={0.16} className="pointer-events-none absolute top-[4.75rem]" style={middle}>
        <Scoreboard />
      </Appear>
      <Appear
        on={!intro && live}
        delay={0.24}
        className="pointer-events-none absolute bottom-4 *:pointer-events-auto"
        style={middle}
      >
        {/* While a replay runs, the ground belongs to it */}
        <div className="pointer-events-none! absolute inset-x-0 bottom-full">
          {live && !replay && <Broadcast />}
          <Again ball={tapped ? replay : null} />
        </div>
        <CatchUp onShow={show} />
        <div className="pointer-events-none! mb-4">
          <OnAir />
        </div>
        <AskBar />
      </Appear>

      <AnimatePresence mode="wait">
        {!live && (
          <motion.div
            key={view}
            initial={{ opacity: 0, y: 28, filter: 'blur(12px)' }}
            animate={{ opacity: 1, y: 0, filter: 'blur(0px)', transition: { duration: 0.8, delay: 0.25, ease: SOFT } }}
            exit={{ opacity: 0, y: 14, filter: 'blur(8px)', transition: { duration: 0.25 } }}
            className="absolute top-44 bottom-4 left-5 overflow-y-auto rounded-2xl [scrollbar-width:none]"
            style={{ right: right + 32 }}
          >
            {view === 'season' ? (
              <Detail view={view} />
            ) : (
              <Panel className="p-6">
                <Detail view={view} />
              </Panel>
            )}
          </motion.div>
        )}
      </AnimatePresence>
      <Appear
        on={!live}
        delay={0.5}
        className="absolute top-19 flex h-21 items-center"
        style={{ left: CORNER.width + 28, right: right + 48 }}
      >
        <BackToLive />
      </Appear>
    </div>
  )
}

const REPLAY = 3200 // ms: the longest flight, and time to read the word

/** The ball the ground plays again, for "Catch me up" and for a tap in the list. */
function useReplay() {
  const [now, setNow] = useState<{ ball: Ball | null; tapped: boolean; quiet: number }>({
    ball: null,
    tapped: false,
    quiet: 0,
  })
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const put = useCallback((ball: Ball | null, tapped: boolean) => {
    clearTimeout(timer.current)
    const newest = useMatch.getState().balls[0]?.seq ?? 0
    // The ground goes on with the next live ball. Not with one from during the replay: the next
    // could come right behind it, and cut it off
    setNow((old) => (old.ball || ball ? { ball, tapped, quiet: newest } : old)) // no replay, no change
  }, [])
  const show = useCallback((ball: Ball | null) => put(ball, false), [put])
  const tap = useCallback(
    (ball: Ball) => {
      put(ball, true)
      timer.current = setTimeout(() => put(null, false), REPLAY)
    },
    [put],
  )
  useEffect(() => () => clearTimeout(timer.current), [])
  return { replay: now.ball, tapped: now.tapped, quiet: now.quiet, show, tap }
}

/** Which ball is played again. Without it, a fan could take it for a live one. */
function Again({ ball }: { ball: Ball | null }) {
  return (
    <AnimatePresence>
      {ball && (
        <motion.p
          key={ball.seq}
          initial={{ opacity: 0, filter: 'blur(8px)' }}
          animate={{ opacity: 1, filter: 'blur(0px)' }}
          exit={{ opacity: 0, filter: 'blur(8px)' }}
          transition={{ duration: 0.5, ease: SOFT }}
          className="absolute inset-x-0 bottom-0 bg-radial-[closest-side] from-night/90 via-night/65 to-transparent py-4 text-center text-soft tabular-nums"
        >
          Replay, {ball.over - 1}.{ball.ball}: <b className="font-semibold text-ink">{momentText(ball)}</b>
        </motion.p>
      )}
    </AnimatePresence>
  )
}

function glideTo(top: number) {
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches
  scrollTo({ top, behavior: calm ? 'auto' : 'smooth' })
}

const SOFT = [0.22, 1, 0.36, 1] as const

function BackToLive() {
  return (
    <Link to="/match/demo" aria-label="Back to the live match" className="press flex min-w-0 flex-1 rounded-xl py-2">
      <ScoreLine />
    </Link>
  )
}

function useWindow() {
  const [size, setSize] = useState({ innerWidth, innerHeight })
  useEffect(() => {
    const changed = () => setSize({ innerWidth, innerHeight })
    addEventListener('resize', changed)
    return () => removeEventListener('resize', changed)
  }, [])
  return size
}

// On a phone the canvas is always this high, and the ground flies inside of it. Not higher: the
// commentator below it has to be on the first screen, above the Ask bar
const CANVAS = 452
const PHONE = { top: 240, right: 0, bottom: 8, left: 0 }

function Narrow({ view }: { view: View }) {
  const { replay, quiet, tapped, show, tap } = useReplay()
  const [entering, setEntering] = useState(view === 'live')
  const { innerWidth } = useWindow()
  useEffect(() => {
    const timer = setTimeout(() => setEntering(false), 2600)
    return () => clearTimeout(timer)
  }, [])
  useEffect(() => scrollTo(0, 0), [view])
  // The list is below the ground: go up, play it, and come back to where the fan was reading
  const readingAt = useRef<number | null>(null)
  const tapBelow = (ball: Ball) => {
    if (scrollY < 120) return tap(ball)
    readingAt.current = scrollY
    glideTo(0)
    setTimeout(() => tap(ball), 500) // when the ground is there
  }
  useEffect(() => {
    if (replay || readingAt.current === null) return
    if (scrollY < 20) glideTo(readingAt.current) // not if they have gone somewhere else themselves
    readingAt.current = null
  }, [replay])
  const live = view === 'live'
  const inset = useMemo(
    () => (live ? PHONE : { top: 4, right: innerWidth - 104, bottom: CANVAS - 68, left: 4 }),
    [live, innerWidth],
  )
  return (
    <div className="relative mx-auto max-w-2xl pb-44">
      <div className="absolute inset-x-0 top-0" style={{ height: CANVAS }}>
        <Stage inset={inset} small={!live} entering={entering} replay={replay} quiet={quiet} />
      </div>
      {live ? (
        <div key="live" className="animate-arrive px-3 pt-3">
          <div className="pointer-events-none relative" style={{ height: CANVAS - 12 }}>
            <Scoreboard />
            <div className="absolute inset-x-0 bottom-0">
              {!replay && <Broadcast />}
              <Again ball={tapped ? replay : null} />
            </div>
          </div>
          <OnAir />
          <Panel className="relative mt-4 px-4 py-4" aria-label="Predict">
            <PredictPanel />
          </Panel>
          <section aria-label="Ball by ball" className="mt-5 px-1">
            <Feed replay={replay} onReplay={tapBelow} />
          </section>
          <div className="fixed inset-x-0 bottom-[calc(3.75rem+env(safe-area-inset-bottom))] z-10 bg-linear-to-t from-night via-night/85 to-transparent px-3 pt-8 pb-3">
            <GuessResult />
            <CatchUp onShow={show} />
            <AskBar />
          </div>
        </div>
      ) : (
        <div key={view} className="px-3">
          <div className="flex h-18 items-center pl-26">
            <BackToLive />
          </div>
          <motion.div
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.2, ease: SOFT }}
            className="relative mt-3"
          >
            {view === 'fans' ? (
              <div className="grid gap-3">
                <Panel className="p-4" aria-label="Predict">
                  <PredictPanel />
                </Panel>
                <Panel className="px-4 py-3" aria-label="Fans">
                  <FansPanel />
                </Panel>
              </div>
            ) : view === 'season' ? (
              <Detail view={view} />
            ) : (
              <Panel className="p-4">
                <Detail view={view} />
              </Panel>
            )}
          </motion.div>
        </div>
      )}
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
        if (message.type === 'innings_summary' || message.type === 'match_preview') askAgain('summary')
        if (message.type === 'voice') voiceArrived(message.seq, message.clip)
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
