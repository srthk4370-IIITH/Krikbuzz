import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useState } from 'react'
import { Button, Panel, QuietButton } from '../components'
import type { Ball } from '../lib/types'
import { useMatch } from '../store/match'
import BallChip from './BallChip'

const SPEED = 420 // ms for each ball

/** After a break: "14 balls happened". The live score is on screen already, so it's an offer. */
export default function CatchUp({ onShow }: { onShow: (ball: Ball | null) => void }) {
  const missed = useMatch((match) => match.missed)
  return (
    <AnimatePresence>
      {missed && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 10 }}
          transition={{ type: 'spring', bounce: 0, duration: 0.4 }}
          className="mx-auto mb-2.5 max-w-xl"
        >
          {/* key: another break while this one is open starts a new offer */}
          <Offer key={missed.upTo} {...missed} onShow={onShow} />
        </motion.div>
      )}
    </AnimatePresence>
  )
}

type Props = { after: number; upTo: number; onShow: (ball: Ball | null) => void }

function Offer({ after, upTo, onShow }: Props) {
  const caughtUp = useMatch((match) => match.caughtUp)
  // They arrive right after the snapshot, so there are more of them from one moment to the next
  const balls = useMatch((match) => match.balls)
    .filter((ball) => ball.seq > after && ball.seq <= upTo)
    .reverse()
  const [place, setPlace] = useState(-1) // -1: not started
  const ball = place < 0 ? undefined : balls[place]
  const playing = ball !== undefined

  useEffect(() => {
    if (place < 0) return
    onShow(balls[place] ?? null)
    if (place >= balls.length) {
      caughtUp()
      return
    }
    const timer = setTimeout(() => setPlace(place + 1), SPEED)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- balls is a new list on every render
  }, [place])
  useEffect(() => () => onShow(null), [onShow])

  const runs = balls.reduce((sum, one) => sum + one.runsBat + one.extras, 0)
  const wickets = balls.filter((one) => one.wicket).length
  return (
    <Panel className="flex min-h-15 items-center gap-3 rounded-full! py-1.5 pr-1.5 pl-5" aria-label="Catch me up">
      {playing ? (
        <p className="flex min-w-0 flex-1 items-center gap-3 text-sm tabular-nums">
          <BallChip ball={ball} />
          <span className="truncate text-soft">
            {ball.over - 1}.{ball.ball} · {ball.batter.name}
          </span>
          <b className="ml-auto font-semibold">
            {ball.score.runs}/{ball.score.wickets}
          </b>
        </p>
      ) : (
        <p className="min-w-0 flex-1 text-sm text-soft">
          <b className="font-semibold text-ink">While you were away:</b> {balls.length} balls, {runs}{' '}
          runs, {wickets} {wickets === 1 ? 'wicket' : 'wickets'}
        </p>
      )}
      {!playing && <Button onClick={() => setPlace(0)}>Catch me up</Button>}
      <QuietButton onClick={caughtUp}>{playing ? 'Stop' : 'Skip'}</QuietButton>
    </Panel>
  )
}
