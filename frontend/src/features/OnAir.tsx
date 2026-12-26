import { useEffect, useRef, useState } from 'react'
import { type Line, lineOnAir } from '../lib/broadcast'
import { LANG, sourceOf, useLanguage, wordsOf } from '../lib/language'
import { useSound } from '../lib/sound'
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
  const { language, switchLanguage } = useLanguage()
  if (!line) return <div className="min-h-22" />
  const source = sourceOf(line, language)
  return (
    // As high as two lines and a name, also for a short text: nothing around it jumps
    <section aria-label="Commentary" className="flex min-h-22 flex-col items-center justify-center text-center">
      <p
        key={`${line.seq}${source}${language}`}
        lang={LANG[language]}
        className="line-clamp-3 max-w-2xl text-lg leading-snug text-balance text-ink sm:text-[1.375rem]"
      >
        {wordsOf(line, language).split(' ').map((word, place) => (
          <span key={place} className="word" style={{ animationDelay: `${place * 45}ms` }}>
            {word}{' '}
          </span>
        ))}
      </p>
      <p className="flex items-center gap-1 text-xs text-faint">
        {source === 'ai' && `${COMMENTATORS[line.voice]}, AI commentator`}
        {/* Always there, so a fan can choose before the first AI line */}
        <button
          onClick={switchLanguage}
          className="press pointer-events-auto min-h-8 rounded-full px-2.5 font-medium text-soft hover:text-ink"
        >
          {language === 'english' ? 'Switch to Hinglish' : 'Switch to English'}
        </button>
        {language === 'english' && <SoundButton />}
      </p>
    </section>
  )
}

/** The commentator's voice at fours, sixes and wickets: lib/sound.ts. */
function SoundButton() {
  const { on, toggle } = useSound()
  return (
    <button
      aria-pressed={on}
      onClick={toggle}
      className={`press pointer-events-auto flex min-h-8 items-center gap-1.5 rounded-full px-2.5 font-medium hover:text-ink ${on ? 'text-six' : 'text-soft'}`}
    >
      <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5Z" fill="currentColor" />
        {on ? <path d="M15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11" /> : <path d="m16 9.5 5 5m0-5-5 5" />}
      </svg>
      {on ? 'Sound on' : 'Sound off'}
    </button>
  )
}
