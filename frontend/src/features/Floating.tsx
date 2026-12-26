import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { floatingNow, makeVideo } from '../lib/floating'
import { LANG, sourceOf, useLanguage, wordsOf } from '../lib/language'
import type { Kind } from '../lib/shots'
import { setFloating } from '../lib/watching'
import { useMatch } from '../store/match'
import { useLine } from './OnAir'

type Size = { width: number; height: number; preferInitialWindowPlacement: boolean }
type LittleWindows = { requestWindow: (size: Size) => Promise<Window> }
const littleWindows = (window as { documentPictureInPicture?: LittleWindows }).documentPictureInPicture
const canFloatVideo = document.pictureInPictureEnabled && 'captureStream' in HTMLCanvasElement.prototype

/** The button in the header that lets the score float over everything else. Not there if this
    browser can do neither of the two ways: lib/floating.ts. */
export default function FloatButton() {
  if (littleWindows) return <LittleWindow />
  if (canFloatVideo) return <FloatingVideo />
  return null
}

function Button({ on, onClick }: { on: boolean; onClick: () => void }) {
  return (
    <button
      aria-pressed={on}
      aria-label="Floating score"
      title={on ? 'Close the floating score' : 'Keep the score on top of everything'}
      onClick={onClick}
      className={`press grid size-11 place-items-center rounded-full hover:text-ink ${on ? 'text-six' : 'text-soft'}`}
    >
      <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" aria-hidden>
        <rect x="3" y="5" width="18" height="14" rx="2.5" />
        <rect x="12" y="11.5" width="6.5" height="5" rx="1" fill="currentColor" stroke="none" />
      </svg>
    </button>
  )
}

// ---------- A laptop: a real window ----------

const SIZE = { width: 380, height: 236 }

function LittleWindow() {
  const [little, setLittle] = useState<Window | null>(null)

  async function open() {
    if (little) return little.close()
    const next = await littleWindows!.requestWindow({ ...SIZE, preferInitialWindowPlacement: true }).catch(() => null)
    if (!next) return // the browser said no
    // It begins as an empty page, without our styles
    for (const sheet of document.querySelectorAll('style, link[rel=stylesheet]')) {
      next.document.head.append(sheet.cloneNode(true))
    }
    next.document.title = 'Krikbuzz'
    // All our sizes follow this one, so a larger window gets larger words: 16px at its first size
    next.document.documentElement.style.fontSize = 'clamp(12px, 4.2vw, 40px)'
    next.addEventListener('pagehide', () => setLittle(null))
    setLittle(next)
  }

  // It shows the commentary too, so a fan who only sees this window is still watching
  useEffect(() => {
    if (!little) return
    setFloating(true)
    return () => {
      setFloating(false)
      little.close() // also when the fan leaves the match page: the balls stop then
    }
  }, [little])

  return (
    <>
      <Button on={little !== null} onClick={open} />
      {little && createPortal(<Inside />, little.document.body)}
    </>
  )
}

const CHIP: Record<Kind, string> = {
  dot: 'bg-fill text-faint',
  run: 'bg-fill-strong text-ink',
  four: 'bg-four text-night',
  six: 'bg-six text-night',
  wicket: 'bg-out text-night',
}
const WORD: Record<Kind, string> = { dot: '', run: '', four: 'text-four', six: 'text-six', wicket: 'text-out' }

function Inside() {
  const match = useMatch()
  const line = useLine()
  const language = useLanguage((state) => state.language)
  const now = floatingNow(match)
  if (!now) return <p className="p-5 text-soft">The first ball is on its way.</p>
  const newest = match.balls[0]
  return (
    <div className="relative grid h-dvh content-center gap-2.5 overflow-hidden px-5 py-3">
      <p className="flex items-baseline justify-between gap-3">
        <span className="numerals text-4xl leading-none whitespace-nowrap">{now.title}</span>
        <span className="text-right text-sm text-soft tabular-nums">
          {match.connected ? `${now.overs} overs` : 'Reconnecting…'}
          <br />
          {now.situation}
        </span>
      </p>
      <p className="flex gap-x-4 text-sm text-soft tabular-nums">
        {now.batters.map(({ name, runs, balls }) => (
          <span key={name}>
            {name} {runs !== null && <b className="font-semibold text-ink">{runs}</b>} {runs !== null && `(${balls})`}
          </span>
        ))}
      </p>
      <p className="flex min-h-6 gap-1" aria-label="This over">
        {now.over.map(({ text, kind }, place) => (
          <span key={place} className={`numerals grid h-6 min-w-6 place-items-center rounded-md px-1 text-xs ${CHIP[kind]}`}>
            {text}
          </span>
        ))}
      </p>
      {line && (
        <p key={`${line.seq}${sourceOf(line, language)}${language}`} lang={LANG[language]} className="ai-line line-clamp-3 min-h-10 text-sm leading-snug text-ink">
          {wordsOf(line, language)}
        </p>
      )}
      {now.flash && newest.seq > match.liveSince && (
        <span
          key={newest.seq}
          aria-hidden
          className={`moment wordmark pointer-events-none absolute inset-0 grid place-items-center bg-night/80 text-7xl uppercase ${WORD[now.flash.kind]}`}
        >
          {now.flash.word}
        </span>
      )}
    </div>
  )
}

// ---------- A phone: a video ----------

function FloatingVideo() {
  const [on, setOn] = useState(false)
  const made = useRef<ReturnType<typeof makeVideo>>(null)

  // Made before the tap: the browser only lets it float right after one
  useEffect(() => {
    const { video, show, stop } = (made.current = makeVideo())
    let newest = 0
    // Not through React: this has to go on while the page itself is hidden
    const update = () => {
      const match = useMatch.getState()
      const now = floatingNow(match)
      const seq = match.balls[0]?.seq ?? 0
      if (now) show(now, newest > 0 && seq > newest)
      newest = Math.max(newest, seq)
    }
    update()
    const forget = useMatch.subscribe((match, before) => {
      if (match.score !== before.score || match.balls !== before.balls) update()
    })
    const closed = () => setOn(false)
    video.addEventListener('leavepictureinpicture', closed)
    return () => {
      forget()
      stop()
      video.removeEventListener('leavepictureinpicture', closed)
      if (document.pictureInPictureElement === video) document.exitPictureInPicture().catch(() => {})
    }
  }, [])

  async function toggle() {
    const { video } = made.current!
    try {
      if (on) return await document.exitPictureInPicture()
      await video.play()
      await video.requestPictureInPicture()
      setOn(true)
    } catch {
      setOn(false) // the browser said no
    }
  }
  return <Button on={on} onClick={toggle} />
}
