import { useQuery } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useState } from 'react'
import { Button, Panel, QuietButton } from '../components'
import { api } from '../lib/api'
import { moments, momentText } from '../lib/catchup'
import { scoreText } from '../lib/stats'
import type { Ball } from '../lib/types'
import { useMatch } from '../store/match'
import BallChip from './BallChip'

const SPEED = 1250 // ms for each moment

/** After a break: "94 balls happened". The live score is on screen already, so it's an offer. */
export default function CatchUp({ onShow }: { onShow: (ball: Ball | null) => void }) {
  const missed = useMatch((match) => match.missed)
  // Not from the feed: it only keeps the last 300 balls, and after a reload it is empty
  const { data, isError } = useQuery({
    queryKey: ['missed', missed?.after],
    queryFn: () =>
      api<{ balls: Ball[]; truncated: boolean }>(`/api/matches/demo/balls?since=${missed!.after}`),
    enabled: missed !== null,
    staleTime: Infinity,
  })
  const balls = data && missed ? data.balls.filter((ball) => ball.seq <= missed.upTo) : []
  return (
    <AnimatePresence>
      {missed && balls.length > 0 && !isError && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 10 }}
          transition={{ type: 'spring', bounce: 0, duration: 0.4 }}
          className="mx-auto mb-2.5 max-w-xl"
        >
          {/* key: another break while this one is open starts a new offer */}
          <Offer key={missed.upTo} balls={balls} more={data!.truncated} onShow={onShow} />
        </motion.div>
      )}
    </AnimatePresence>
  )
}

type Props = { balls: Ball[]; more: boolean; onShow: (ball: Ball | null) => void }

function Offer({ balls, more, onShow }: Props) {
  const caughtUp = useMatch((match) => match.caughtUp)
  const [replay] = useState(() => moments(balls))
  const [place, setPlace] = useState(-1) // -1: not started
  const ball = place < 0 ? undefined : replay[place]

  useEffect(() => {
    if (place < 0) return
    onShow(replay[place] ?? null)
    if (place >= replay.length) {
      caughtUp()
      return
    }
    const timer = setTimeout(() => setPlace(place + 1), SPEED)
    return () => clearTimeout(timer)
  }, [place, replay, onShow, caughtUp])
  useEffect(() => () => onShow(null), [onShow])

  const runs = balls.reduce((sum, one) => sum + one.runsBat + one.extras, 0)
  const wickets = balls.filter((one) => one.wicket).length
  return (
    <Panel
      className="flex min-h-15 items-center gap-2 rounded-3xl! py-1.5 pr-1.5 pl-5 sm:gap-3"
      aria-label="Catch me up"
    >
      {ball ? (
        <p key={ball.seq} className="flex min-w-0 flex-1 animate-arrive items-center gap-3 text-sm tabular-nums">
          <BallChip ball={ball} />
          <span className="truncate text-ink">{momentText(ball)}</span>
          <span className="ml-auto text-right whitespace-nowrap text-soft">
            {ball.score.battingTeam} {scoreText(ball.score)}
          </span>
        </p>
      ) : (
        <p className="min-w-0 flex-1 text-sm text-soft">
          <b className="font-semibold text-ink">While you were away:</b>{' '}
          {more && 'more than '}
          {balls.length} balls, {runs} runs, {wickets} {wickets === 1 ? 'wicket' : 'wickets'}
        </p>
      )}
      {!ball && <Button onClick={() => setPlace(0)}>Catch me up</Button>}
      <QuietButton onClick={caughtUp}>{ball ? 'Stop' : 'Skip'}</QuietButton>
    </Panel>
  )
}
