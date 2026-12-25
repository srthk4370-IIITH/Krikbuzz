import { AnimatePresence, motion } from 'motion/react'
import { useEffect } from 'react'
import { Panel } from '../components'
import { streak } from '../lib/guesses'
import { type GuessResult as Result, useMatch } from '../store/match'
import { useMyGuesses } from './PredictPanel'

const SHOWN = 6000 // ms

/** When an over ends: "Over 12: 8 runs. You said 6-10. +10". Only if this fan had a guess. */
export default function GuessResult() {
  const result = useMatch((match) => match.guessResult)
  return (
    // aria-live stands outside: a screen reader only notices changes inside something that is there
    <div aria-live="polite">
      <AnimatePresence mode="wait">
        {result && (
          <motion.div
            key={`${result.innings}-${result.over}`}
            initial={{ opacity: 0, y: 16, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 10 }}
            transition={{ type: 'spring', bounce: 0.25, duration: 0.5 }}
            className="mx-auto mb-2.5 max-w-xl"
          >
            <Card {...result} />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

const LOOK: Record<number, { title: string; colour: string }> = {
  10: { title: 'Spot on!', colour: 'text-four' },
  3: { title: 'So close', colour: 'text-six' },
  0: { title: 'Not this time', colour: 'text-faint' },
}

function Card({ innings, over, runs, guess, points }: Result) {
  const { title, colour } = LOOK[points]
  const { data } = useMyGuesses()
  // Our list may still say "waiting" for this over: the server's new one is on its way
  const inARow = streak(
    (data?.predictions ?? []).map((row) =>
      row.innings === innings && row.over === over ? { ...row, status: 'scored', points } : row,
    ),
  )
  const hide = useMatch((match) => match.hideGuessResult)
  useEffect(() => {
    const timer = setTimeout(hide, SHOWN)
    return () => clearTimeout(timer)
  }, [hide])
  return (
    <Panel className="flex items-center gap-4 px-5 py-3">
      <p className="min-w-0 flex-1 text-sm text-soft">
        <b className={`block text-base font-semibold ${colour}`}>
          {inARow > 1 ? `${inARow} in a row!` : title}
        </b>
        Over {over}: <b className="font-semibold text-ink">{runs} {runs === 1 ? 'run' : 'runs'}</b>. You
        said {guess}.
      </p>
      <p className={`numerals text-4xl ${colour}`}>
        +{points}
        <span className="sr-only"> points</span>
      </p>
    </Panel>
  )
}
