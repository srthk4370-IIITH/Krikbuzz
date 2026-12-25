import { useEffect, useRef, useState } from 'react'
import { type Line, lineOnAir } from '../lib/broadcast'
import { useMatch } from '../store/match'

// The two who write our commentary: backend/app/ai/commentary.py
export const COMMENTATORS = { calm: 'Professor Googly', loud: 'Bunty Dhamaka' }

/** What the commentator says right now. */
export function useLine(): Line | null {
  const balls = useMatch((match) => match.balls)
  const [line, setLine] = useState<Line | null>(null)
  const since = useRef(0)

  useEffect(() => {
    const look = () =>
      setLine((now) => {
        const next = lineOnAir(now, balls, Date.now() - since.current)
        if (next?.seq !== now?.seq || next?.source !== now?.source) since.current = Date.now()
        return next
      })
    look()
    // A line that holds may end between two balls
    const timer = setInterval(look, 500)
    return () => clearInterval(timer)
  }, [balls])
  return line
}

/** The commentator, always there and large: words come one after the other, as somebody speaks. */
export default function OnAir() {
  const line = useLine()
  if (!line) return <div className="min-h-22" />
  return (
    // As high as two lines and a name, also for a short text: nothing around it jumps
    <section aria-label="Commentary" className="flex min-h-22 flex-col items-center justify-center text-center">
      <p
        key={`${line.seq}${line.source}`}
        className="line-clamp-3 max-w-2xl text-lg leading-snug text-balance text-ink sm:text-[1.375rem]"
      >
        {line.text.split(' ').map((word, place) => (
          <span key={place} className="word" style={{ animationDelay: `${place * 45}ms` }}>
            {word}{' '}
          </span>
        ))}
      </p>
      {line.source === 'ai' && (
        <p className="mt-1.5 text-xs text-faint">{COMMENTATORS[line.voice]}, AI commentator</p>
      )}
    </section>
  )
}
