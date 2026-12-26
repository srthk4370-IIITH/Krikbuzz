import { useQuery } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'motion/react'
import { type ReactNode, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Button } from '../components'
import { api } from '../lib/api'
import { type Graphic, graphicFor, STAYS } from '../lib/broadcast'
import { scoreText } from '../lib/stats'
import type { Scorecard } from '../lib/types'
import { turningPoint } from '../lib/winChance'
import { useMatch } from '../store/match'
import { useLeaderboard } from './LeaderboardPanel'
import PlayerName, { usePlayer } from './PlayerName'
import { usePreview } from './Preview'
import { useMatchInfo } from './Scoreboard'
import Story from './Story'
import { useSummaries } from './SummaryCard'
import { useWinChance } from './WinBar'

let previewed = 0 // the match whose preview was on. Not state: this page part comes and goes

type OnScreen = { graphic: Graphic; seq: number }

/** The graphics of the broadcast. TV decides when they come, but not how they look: no boxes and no
    banners. Words come out of the dark in front of the ground, stay for some seconds, and dissolve. */
export default function Broadcast() {
  const balls = useMatch((match) => match.balls)
  const liveSince = useMatch((match) => match.liveSince)
  const [now, setNow] = useState<OnScreen | null>(null)
  const seq = balls[0]?.seq ?? 0

  useEffect(() => {
    if (seq <= liveSince) return // not what happened before we came
    const graphic = graphicFor(useMatch.getState().balls)
    if (!graphic) return
    setNow((old) =>
      old && STAYS[old.graphic.kind] > STAYS[graphic.kind] ? old : { graphic, seq },
    )
  }, [seq, liveSince])

  useEffect(() => {
    if (!now) return
    const timer = setTimeout(() => setNow(null), STAYS[now.graphic.kind])
    return () => clearTimeout(timer)
  }, [now])

  // The preview comes some seconds after the first ball, while the result of the match before is
  // still there. So it waits until nothing else is on. Once for each match
  const preview = usePreview()
  const loopNo = balls[0]?.loopNo ?? 0
  const due = preview !== null && balls[0]?.innings === 1 && !now
  useEffect(() => {
    if (!due || previewed === loopNo) return
    const timer = setTimeout(() => {
      previewed = loopNo
      setNow({ graphic: { kind: 'preview' }, seq: useMatch.getState().balls[0].seq })
    }, 900) // the one before has to dissolve first
    return () => clearTimeout(timer)
  }, [due, loopNo])

  return (
    <div aria-live="polite" className="pointer-events-none flex justify-center">
      <AnimatePresence mode="wait">
        {now && (
          <motion.div
            key={now.seq}
            initial={{ opacity: 0, y: 10, filter: 'blur(10px)' }}
            animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
            exit={{ opacity: 0, y: -6, filter: 'blur(8px)' }}
            transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
            className="pointer-events-auto max-w-full"
          >
            <Show graphic={now.graphic} />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

function Show({ graphic }: { graphic: Graphic }) {
  switch (graphic.kind) {
    case 'result':
      return <Result loopNo={graphic.loopNo} />
    case 'preview':
      return <Before />
    case 'duel':
      return <Duel {...graphic} />
    case 'break':
      return <Break {...graphic} />
    case 'over':
      return <Over {...graphic} />
    case 'out':
      return (
        <Card title={<><span className="text-out">Out</span> {graphic.how}</>}>
          <Big>
            <PlayerName {...graphic.player} />
          </Big>
          <Number label={`off ${graphic.balls}`} value={String(graphic.runs)} />
          <NextIn pair={graphic.pair} />
        </Card>
      )
    case 'milestone':
      return (
        <Card title={graphic.runs >= 100 ? 'A hundred' : 'Fifty'}>
          <Big>
            <PlayerName {...graphic.player} />
          </Big>
          <Number label={`off ${graphic.balls}`} value={String(graphic.runs)} />
          <Number label="fours" value={String(graphic.fours)} />
          <Number label="sixes" value={String(graphic.sixes)} />
        </Card>
      )
    case 'numbers':
      return (
        <Card title={graphic.title}>
          {graphic.items.map((item) => (
            <Number key={item.label} {...item} />
          ))}
        </Card>
      )
  }
}

/** The new batter, as soon as the next ball tells us who it is, with their season so far. */
function NextIn({ pair }: { pair: number[] }) {
  const next = useMatch((match) => match.batters).find(({ id }) => !pair.includes(id))
  const { data } = usePlayer(next?.id)
  if (!next || !data) return null
  const { batting } = data.season
  return (
    <p className="basis-full animate-arrive text-soft">
      Next in: <b className="font-semibold text-ink"><PlayerName {...next} /></b>
      {!batting
        ? ', for the first time this season'
        : batting.runs === 0
          ? ', no runs yet this season'
          : `, ${batting.runs} runs this season, strike rate ${Math.round(batting.strikeRate)}`}
      {batting?.average ? `, average ${batting.average.toFixed(1)}` : ''}
    </p>
  )
}

/** An over in one line, and what it did to the win chance. That number comes a moment later. */
function Over({ innings, over, runs, wickets }: Extract<Graphic, { kind: 'over' }>) {
  const { data } = useQuery(useWinChance())
  const place = data?.points.findIndex((one) => one.innings === innings && one.over === over) ?? -1
  const [before, now] = place > 0 ? [data!.points[place - 1].chance, data!.points[place].chance] : [0, 0]
  // For the team that gained
  const first = now > before
  return (
    <Card title={`Over ${over}`}>
      <Number label={runs === 1 ? 'run' : 'runs'} value={String(runs)} />
      {wickets > 0 && <Number label={wickets === 1 ? 'wicket' : 'wickets'} value={String(wickets)} />}
      {now !== before && (
        <p className="animate-arrive text-soft">
          {data!.teams[first ? 0 : 1]} win chance{' '}
          <span className="numerals text-2xl leading-none text-ink">
            {first ? before : 100 - before} → {first ? now : 100 - now}%
          </span>
        </p>
      )}
    </Card>
  )
}

/** The match begins: who to watch. Only the two: the whole text would hide the ground, and it is in
    the list on the left. */
function Before() {
  const preview = usePreview()
  if (!preview) return null
  return (
    <Card title="Watch today">
      {preview.players.map((player) => (
        <div key={player.id} className="max-w-60">
          <Big>
            <PlayerName {...player} />
          </Big>
          <p className="mt-1 text-sm text-balance text-soft max-sm:hidden">{player.why}</p>
        </div>
      ))}
    </Card>
  )
}

/** Between the innings: there is time for the story. The AI needs some seconds to write it. */
function Break({ team, score }: Extract<Graphic, { kind: 'break' }>) {
  const balls = useMatch((match) => match.balls)
  const told = useSummaries(balls).find(({ ball }) => ball.innings === 1 && ball.score.runs === score.runs)
  const [open, setOpen] = useState(false)
  return (
    <Card title={`${team} made ${scoreText(score)}`}>
      <Big>{score.runs + 1} to win</Big>
      {told && (
        <div className="basis-full animate-arrive pt-2">
          <Button onClick={() => setOpen(true)}>Watch the story of the innings</Button>
        </div>
      )}
      {told && open && <Story {...told} onClose={() => setOpen(false)} />}
    </Card>
  )
}

function Card({ title, children }: { title: ReactNode; children: ReactNode }) {
  return (
    // The shadow has no edge: it only makes the dots behind the words darker
    <div className="bg-radial-[closest-side] from-night/90 via-night/65 to-transparent px-12 py-4 text-center">
      <p className="mb-1 text-sm text-soft">{title}</p>
      <div className="flex flex-wrap items-baseline justify-center gap-x-6 gap-y-1">{children}</div>
    </div>
  )
}

function Big({ children }: { children: ReactNode }) {
  return <p className="text-xl leading-tight font-semibold">{children}</p>
}

function Number({ label, value }: { label: string; value: string }) {
  return (
    <p className="whitespace-nowrap">
      <span className="numerals text-2xl leading-none">{value}</span>{' '}
      <span className="text-sm text-soft">{label}</span>
    </p>
  )
}

const ENOUGH = 6 // balls. Before that, it says nothing about the two

/** What happened between these two in all matches so far. Nothing if they have hardly met. */
function Duel({ batter, bowler }: Extract<Graphic, { kind: 'duel' }>) {
  const { data } = usePlayer(batter.id)
  const duel = data?.asBatter.find(({ id }) => id === bowler.id)
  if (!duel || duel.balls < ENOUGH) return null
  return (
    <Card title={`${batter.name} against ${bowler.name}, all matches`}>
      <Number label="runs" value={String(duel.runs)} />
      <Number label="balls" value={String(duel.balls)} />
      <Number label="times out" value={String(duel.outs)} />
    </Card>
  )
}

/** Who won, who was the best, where it turned, and what comes next. */
function Result({ loopNo }: { loopNo: number }) {
  // The worker saves a finished match a moment after its last ball, so we may have to ask again
  const { data: card } = useQuery({
    queryKey: ['scorecard', String(loopNo)],
    queryFn: () => api<Scorecard>(`/api/matches/demo/scorecard?loop=${loopNo}`),
    retry: 8,
    retryDelay: 1000,
  })
  const { data: chance } = useQuery(useWinChance(String(loopNo)))
  // These two know it as soon as the next match has begun
  const info = useMatchInfo()
  const { data: fans } = useQuery(useLeaderboard())
  const next = useMatch((match) => match.loopNo) !== loopNo
  if (!card?.result) return null
  const best = card.playerOfTheMatch
  const turn = chance && turningPoint(chance.points)
  return (
    <Card title={`Match ${loopNo} is over`}>
      <p className="basis-full text-3xl leading-tight font-semibold text-balance">{card.result}</p>
      <div className="grid basis-full gap-1 text-soft tabular-nums">
        {best && (
          <p>
            Player of the match <b className="font-semibold text-ink"><PlayerName {...best} /></b>,{' '}
            {[best.batting, best.bowling].filter(Boolean).join(' and ')}
          </p>
        )}
        {turn && (
          <p>
            It turned in over {turn.over} of innings {turn.innings}: {chance.teams[0]} from {turn.before}% to{' '}
            <b className="font-semibold text-ink">{turn.chance}%</b>
          </p>
        )}
        {next && fans?.lastWinner && (
          <p className="animate-arrive">
            Best guesser <b className="font-semibold text-ink">{fans.lastWinner.name}</b>, {fans.lastWinner.points} points
          </p>
        )}
        {next && info?.teams.length === 2 && (
          <p className="animate-arrive">
            Now: <b className="font-semibold text-ink">{info.teams.map(({ name }) => name).join(' v ')}</b>
          </p>
        )}
        <Link
          to={`/match/demo/history/${loopNo}`}
          className="mx-auto grid min-h-11 place-items-center font-semibold text-ink underline underline-offset-4"
        >
          Scorecard and graphs
        </Link>
      </div>
    </Card>
  )
}
