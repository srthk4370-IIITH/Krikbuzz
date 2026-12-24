import { useEffect, useState } from 'react'
import { Mark } from '../components'

// Once per tab, on a big screen: the lights go on over the ground, and the name with them. The
// ground does its part in lib/ground.ts. Any key or click ends it: a fan came for the score
const KEY = 'krikbuzz-intro'
const LENGTH = 2600

export function useIntro(wanted: boolean): boolean {
  const [on, setOn] = useState(
    () =>
      wanted &&
      !sessionStorage.getItem(KEY) &&
      !matchMedia('(prefers-reduced-motion: reduce)').matches,
  )
  useEffect(() => {
    if (!on) return
    const end = () => {
      sessionStorage.setItem(KEY, 'seen')
      setOn(false)
    }
    const timer = setTimeout(end, LENGTH)
    addEventListener('pointerdown', end)
    addEventListener('keydown', end)
    return () => {
      clearTimeout(timer)
      removeEventListener('pointerdown', end)
      removeEventListener('keydown', end)
    }
  }, [on])
  return on
}

export default function Intro({ on }: { on: boolean }) {
  return (
    <div
      aria-hidden
      className={`pointer-events-none absolute inset-0 z-20 flex flex-col items-center gap-5 pt-[13vh] transition-[opacity,filter,transform] duration-700 ease-out-soft ${on ? '' : 'invisible -translate-y-3 opacity-0 blur-md [transition-property:opacity,filter,transform,visibility]'}`}
    >
      <Mark className="intro-mark size-9" />
      <p className="wordmark flex text-[clamp(3rem,8.5vw,8.5rem)] leading-none">
        {[...'Krikbuzz'].map((letter, place) => (
          <span key={place} className="intro-letter" style={{ animationDelay: `${0.2 + place * 0.13}s` }}>
            {letter}
          </span>
        ))}
      </p>
      <p className="intro-mark text-soft [animation-delay:1.3s]">Gully cricket, every ball live</p>
    </div>
  )
}
