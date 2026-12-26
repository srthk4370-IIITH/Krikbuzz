import { useEffect, useRef } from 'react'
import { Ground, type Inset } from '../lib/ground'
import { type Kind, shotOf } from '../lib/shots'
import { shout } from '../lib/sound'
import type { Ball } from '../lib/types'
import { useMatch } from '../store/match'

type Props = {
  inset: Inset
  small: boolean // the ground is in the corner, next to a table or a graph
  entering: boolean // the intro is on
  replay: Ball | null // this ball again, instead of the live ones
  quiet: number // live balls up to this one were shown before the replay: not a second time
}

/** The ground, and the big word over it after a four, a six or a wicket. */
export default function Stage({ inset, small, entering, replay, quiet }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const ground = useRef<Ground>(null)
  const balls = useMatch((match) => match.balls)
  const liveSince = useMatch((match) => match.liveSince)
  const newest = balls[0]
  const shown = replay ?? newest

  useEffect(() => {
    ground.current = new Ground(canvas.current!)
    return () => ground.current?.destroy()
  }, [])

  const { top, right, bottom, left } = inset
  useEffect(() => {
    ground.current!.moveTo({ top, right, bottom, left })
  }, [top, right, bottom, left])

  useEffect(() => {
    if (entering) ground.current!.enter()
    else ground.current!.skip()
  }, [entering])

  // Every shot of this innings stays on the grass: a wagon wheel that draws itself
  useEffect(() => {
    if (!newest) return
    ground.current!.shots = balls
      .filter((ball) => ball.loopNo === newest.loopNo && ball.innings === newest.innings)
      .map(shotOf)
  }, [balls, newest])

  const seq = shown?.seq
  const live = !replay
  useEffect(() => {
    if (!shown || (live && shown.seq <= quiet)) return
    ground.current!.play(shotOf(shown))
    if (shown.events.includes('over_end')) ground.current!.sweep()
    if (!live || shown.seq > liveSince) shout(shown, !live) // not for the ball from before we came
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once for each ball, not again when the AI's line arrives
  }, [seq, live])

  const shot = shown && shotOf(shown)
  return (
    <>
      <canvas
        ref={canvas}
        role="img"
        aria-label={shot ? `The ground. Last ball: ${describe(shot.kind, shot.region)}` : 'The ground'}
        className="absolute inset-0 size-full cursor-grab touch-pan-y active:cursor-grabbing"
      />
      {!small && shown && (replay || shown.seq > Math.max(liveSince, quiet)) && (
        <Moment key={`${shown.seq} ${live}`} ball={shown} inset={inset} />
      )}
    </>
  )
}

function describe(kind: Kind, region: string | null): string {
  const what = { dot: 'no run', run: 'runs', four: 'four', six: 'six', wicket: 'wicket' }[kind]
  return region ? `${what}, ${region}` : what
}

const WORDS = [
  ['wicket', 'Out', 'text-out'],
  ['hundred', 'Hundred', 'text-six'],
  ['fifty', 'Fifty', 'text-six'],
  ['six', 'Six', 'text-six'],
  ['four', 'Four', 'text-four'],
] as const

function Moment({ ball, inset }: { ball: Ball; inset: Inset }) {
  const word = WORDS.find(([event]) => ball.events.includes(event))
  if (!word) return null
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute grid place-items-center overflow-hidden"
      style={inset}
    >
      <span
        className={`moment wordmark text-[clamp(3.5rem,9vw,8rem)] leading-none uppercase ${word[2]}`}
      >
        {word[1]}
      </span>
    </div>
  )
}
