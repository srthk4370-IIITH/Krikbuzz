import { type PointerEvent, type ReactNode, useEffect, useRef, useState } from 'react'
import { useMedia } from '../components'
import { landing } from '../lib/shots'
import type { Ball, Highlight, Summary } from '../lib/types'
import Plates from './Plate'

// The story of an innings, full screen, as four slides: what the AI wrote, then the best over, the
// top knock and the best spell. Tap or → for the next one, the left edge or ← to go back, hold to
// pause, Escape to close.
//
// There is no timer in here. The bar at the top is a CSS animation of 5 seconds, and when it has
// ended, it says so (onAnimationEnd). So holding only has to pause the bar.

const TAP = 250 // ms. Longer is a hold, and lets go without moving on

type Props = { summary: Summary; ball: Ball; onClose: () => void } // ball: the last of the innings

export default function Story({ summary, ball, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [place, setPlace] = useState(0)
  const [held, setHeld] = useState(false)
  const pressedAt = useRef(0)
  // With less motion, nothing moves on by itself
  const calm = useMedia('(prefers-reduced-motion: reduce)')

  // showModal, not open: then the browser keeps the keyboard inside, and Escape closes it
  useEffect(() => dialog.current?.showModal(), [])

  const slides: ReactNode[] = [
    <Opening key="story" summary={summary} ball={ball} />,
    ...summary.highlights.map((one) => <HighlightSlide key={one.kind} highlight={one} />),
  ]
  const go = (step: number) => {
    if (place + step >= slides.length) dialog.current?.close()
    else setPlace(Math.max(place + step, 0))
  }

  function release(event: PointerEvent<HTMLDivElement>) {
    if (!held) return
    setHeld(false)
    if (event.timeStamp - pressedAt.current > TAP) return
    const { left, width } = event.currentTarget.getBoundingClientRect()
    go(event.clientX - left < width * 0.3 ? -1 : 1)
  }

  return (
    <dialog
      ref={dialog}
      aria-label={`The story of innings ${summary.innings}`}
      onClose={onClose}
      onKeyDown={(event) => {
        if (event.key === 'ArrowRight') go(1)
        if (event.key === 'ArrowLeft') go(-1)
      }}
      className="story m-auto h-dvh max-h-none w-full max-w-none bg-night text-ink sm:h-[min(52rem,94dvh)] sm:max-w-md sm:rounded-3xl sm:border sm:border-line"
    >
      <div className="flex h-full flex-col px-5 pt-[max(1rem,env(safe-area-inset-top))] pb-[max(1rem,env(safe-area-inset-bottom))]">
        <div className="flex gap-1.5" aria-hidden>
          {slides.map((_, number) => (
            <span key={number} className="h-1 flex-1 overflow-hidden rounded-full bg-fill-strong">
              {number <= place && (
                <span
                  // The first slide has a text to read, so it waits for a tap
                  className={`block h-full rounded-full bg-ink ${number === place && number > 0 && !calm ? 'story-bar' : ''}`}
                  style={{ animationPlayState: held ? 'paused' : 'running' }}
                  onAnimationEnd={() => go(1)}
                />
              )}
            </span>
          ))}
        </div>
        <div className="mt-3 flex items-center justify-between text-sm text-soft">
          <span>
            {ball.score.battingTeam} · Innings {summary.innings}
          </span>
          <button
            type="button"
            aria-label="Close"
            onClick={() => dialog.current?.close()}
            className="press -mr-2 grid size-11 place-items-center rounded-full text-xl hover:bg-fill hover:text-ink"
          >
            ×
          </button>
        </div>
        <div
          onPointerDown={(event) => {
            pressedAt.current = event.timeStamp
            setHeld(true)
          }}
          onPointerUp={release}
          onPointerCancel={() => setHeld(false)}
          onPointerLeave={() => setHeld(false)}
          onContextMenu={(event) => event.preventDefault()} // a long press on a phone opens a menu
          className="flex min-h-0 flex-1 cursor-pointer touch-pan-y flex-col overflow-y-auto py-4 select-none"
        >
          {/* my-auto, not justify-center: a long text stays reachable from its first line */}
          <div key={place} className="my-auto animate-arrive" aria-live="polite">
            {slides[place]}
          </div>
        </div>
        <button
          type="button"
          autoFocus
          onClick={() => go(1)}
          className="press min-h-11 rounded-full bg-fill font-medium text-soft hover:bg-fill-strong hover:text-ink"
        >
          {place === slides.length - 1 ? 'Done' : 'Next'}
        </button>
      </div>
    </dialog>
  )
}

function Opening({ summary, ball }: { summary: Summary; ball: Ball }) {
  return (
    <>
      <p className="numerals flex items-end gap-[0.1em] text-[3.5rem] leading-none">
        <Plates value={ball.score.runs} />
        <span className="text-[0.5em] leading-[1.6] font-normal text-faint" aria-label="for">
          /
        </span>
        <Plates value={ball.score.wickets} />
      </p>
      {summary.text.split('\n').map((paragraph, number) => (
        <p key={number} className={`text-pretty ${number ? 'mt-4 text-soft' : 'mt-6 text-ink'}`}>
          {paragraph}
        </p>
      ))}
      <p className="mt-4 text-xs text-faint">Professor Googly, AI commentator</p>
    </>
  )
}

const TITLES = { best_over: 'Best over', top_knock: 'Top knock', best_spell: 'Best spell' }

function HighlightSlide({ highlight }: { highlight: Highlight }) {
  return (
    <>
      <h2 className="text-sm font-medium text-faint">{TITLES[highlight.kind]}</h2>
      {highlight.kind === 'best_over' && <BestOver {...highlight} />}
      {highlight.kind === 'top_knock' && <TopKnock {...highlight} />}
      {highlight.kind === 'best_spell' && <BestSpell {...highlight} />}
      <p className="mt-6 text-lg text-pretty text-ink">{highlight.caption}</p>
    </>
  )
}

function Big({ children, small }: { children: ReactNode; small: string }) {
  return (
    <p className="mt-1 flex items-baseline gap-2.5">
      <span className="numerals text-7xl leading-none">{children}</span>
      <span className="text-soft">{small}</span>
    </p>
  )
}

/** One bar for each ball. They rise one after the other. */
function BestOver({ over, runs, bowler, balls }: Extract<Highlight, { kind: 'best_over' }>) {
  return (
    <>
      <Big small="runs">{runs}</Big>
      <p className="mt-2 text-soft">
        Over {over}, bowled by {bowler}
      </p>
      <ol className="mt-8 flex h-44 items-end gap-2" aria-label="Runs from each ball">
        {balls.map((one, place) => (
          <li key={place} className="flex h-full flex-1 flex-col justify-end gap-2 text-center">
            <span className="numerals text-lg">{one}</span>
            <span
              className="story-rise rounded-t-md bg-ink"
              // A dot ball still gets a line. More than 6 is rare: a no-ball hit for six
              style={{ height: `${2 + Math.min(one, 7) * 11}%`, animationDelay: `${0.3 + place * 0.18}s` }}
            />
          </li>
        ))}
      </ol>
    </>
  )
}

const SHOT_COLOUR: Record<number, string> = { 4: 'stroke-four', 6: 'stroke-six' }

/** The scoring shots, drawn on the ground one after the other. */
function TopKnock({ name, runs, balls, fours, sixes, out, shots }: Extract<Highlight, { kind: 'top_knock' }>) {
  return (
    <>
      <Big small={`off ${balls} balls`}>
        <CountUp to={runs} />
        {!out && (
          <>
            <span aria-hidden>*</span>
            <span className="sr-only"> not out</span>
          </>
        )}
      </Big>
      <p className="mt-2 text-soft">
        {name} · <span className="text-four">{fours} × 4</span> ·{' '}
        <span className="text-six">{sixes} × 6</span>
      </p>
      <svg viewBox="-1.32 -1.32 2.64 2.64" fill="none" className="mx-auto mt-4 w-full max-w-[min(18rem,34dvh)]" aria-hidden>
        <circle r="1" className="fill-four/8 stroke-white/25" strokeWidth="0.012" />
        <rect x="-0.045" y="-0.16" width="0.09" height="0.32" rx="0.01" className="fill-white/15" />
        {shots.map((shot, place) => {
          const { x, y } = landing(shot.zone, shot.runs, place)
          return (
            <path
              key={place}
              d={`M0 -0.13L${x} ${y}`}
              pathLength="1"
              strokeWidth={shot.runs >= 4 ? 0.024 : 0.014}
              strokeLinecap="round"
              className={`story-draw ${SHOT_COLOUR[shot.runs] ?? 'stroke-white/45'}`}
              style={{ animationDelay: `${0.3 + (place / shots.length) * 1.8}s` }}
            />
          )
        })}
      </svg>
    </>
  )
}

function BestSpell({ name, overs, wickets, runs, economy, victims }: Extract<Highlight, { kind: 'best_spell' }>) {
  return (
    <>
      <Big small={`in ${overs.replace('.0', '')} overs`}>
        {wickets}/{runs}
      </Big>
      <p className="mt-2 text-soft">
        {name} · {economy.toFixed(2)} an over
      </p>
      <ol className="mt-7 grid gap-3" aria-label="Wickets taken">
        {victims.map((victim, place) => (
          <li
            key={victim}
            className="story-drop flex items-center gap-3 text-lg"
            style={{ animationDelay: `${0.4 + place * 0.45}s` }}
          >
            <span className="grid size-8 place-items-center rounded-full bg-out text-sm font-bold text-night" aria-hidden>
              W
            </span>
            {victim}
          </li>
        ))}
      </ol>
    </>
  )
}

/** 0, 1, 2... up to the number, in about a second and a half. */
function CountUp({ to }: { to: number }) {
  const calm = useMedia('(prefers-reduced-motion: reduce)')
  const [shown, setShown] = useState(0)
  useEffect(() => {
    if (calm) return
    let frame = 0
    const start = performance.now()
    const draw = (now: number) => {
      const part = Math.min(Math.max(now - start, 0) / 1500, 1)
      setShown(Math.round(to * (1 - (1 - part) ** 3))) // fast first, then slower
      if (part < 1) frame = requestAnimationFrame(draw)
    }
    frame = requestAnimationFrame(draw)
    return () => cancelAnimationFrame(frame)
  }, [to, calm])
  return (
    <>
      <span aria-hidden>{calm ? to : shown}</span>
      <span className="sr-only">{to}</span>
    </>
  )
}
