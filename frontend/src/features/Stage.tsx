import { useEffect, useRef } from 'react'
import { Ground } from '../lib/ground'
import { type Kind, shotOf } from '../lib/shots'
import type { Ball } from '../lib/types'
import { useMatch } from '../store/match'

type Props = {
  inset: Ground['inset']
  entering: boolean // the intro is on
  replay: Ball | null // "Catch me up" shows this ball, instead of the live ones
}

/** The ground, and the big word over it after a four, a six or a wicket. */
export default function Stage({ inset, entering, replay }: Props) {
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
    ground.current!.inset = { top, right, bottom, left }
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
  useEffect(() => {
    if (shown) ground.current!.play(shotOf(shown))
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once for each ball, not again when the AI's line arrives
  }, [seq])

  const shot = shown && shotOf(shown)
  return (
    <>
      <canvas
        ref={canvas}
        role="img"
        aria-label={shot ? `The ground. Last ball: ${describe(shot.kind, shot.region)}` : 'The ground'}
        className="absolute inset-0 size-full cursor-grab touch-pan-y active:cursor-grabbing"
      />
      {shown && (replay || shown.seq > liveSince) && (
        <Moment key={shown.seq} ball={shown} inset={inset} />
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

function Moment({ ball, inset }: { ball: Ball; inset: Ground['inset'] }) {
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
