import { useMutation } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'motion/react'
import { type FormEvent, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { Mark, Panel } from '../components'
import { api } from '../lib/api'
import { useSession } from '../lib/session'
import { hear } from '../lib/speech'
import type { AskAnswer } from '../lib/types'
import { useMatch } from '../store/match'

type Entry = { id: number; question: string; answer?: AskAnswer; error?: string }

const IDEAS = [
  'Who is on top right now?',
  'When did this innings turn?',
  'Who is the top scorer?',
  'Is the leading batter in form this season?',
]
const PATIENCE = 20_000 // the server gives up after 15 seconds

/** "Ask the match": a bar at the bottom, and the conversation that opens above it. */
export default function AskBar() {
  const user = useSession((session) => session.user)
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [entries, setEntries] = useState<Entry[]>([])
  const [listening, setListening] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const list = useRef<HTMLDivElement>(null)

  const change = (id: number, more: Partial<Entry>) =>
    setEntries((old) => old.map((entry) => (entry.id === id ? { ...entry, ...more } : entry)))
  const ask = useMutation({
    mutationFn: ({ question }: Entry) =>
      api<AskAnswer>('/api/matches/demo/ask', { question }, PATIENCE),
    onSuccess: (answer, { id }) => change(id, { answer }),
    onError: (error, { id }) => change(id, { error: error.message }),
  })

  // "/" goes to the bar from everywhere, Escape and a click next to it close it
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const typing = (event.target as HTMLElement).closest('input, textarea')
      if (event.key === '/' && !typing) {
        event.preventDefault()
        input.current?.focus()
      }
      if (event.key === 'Escape') {
        setOpen(false)
        input.current?.blur()
      }
    }
    const onDown = (event: PointerEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onDown)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onDown)
    }
  }, [])

  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight, behavior: 'smooth' })
  }, [entries, open])

  function send(question: string) {
    question = question.trim()
    if (!question || ask.isPending || !user) return
    const entry = { id: Date.now(), question }
    setEntries([...entries, entry])
    setText('')
    ask.mutate(entry)
  }

  async function listen() {
    setOpen(true)
    setListening(true)
    // Only into the box: the fan reads it first, and sends it
    const heard = await hear()
    setListening(false)
    if (heard) setText(heard)
    input.current?.focus()
  }

  return (
    <div ref={box} className="relative mx-auto w-full max-w-xl">
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 14, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 14, scale: 0.98 }}
            transition={{ type: 'spring', bounce: 0, duration: 0.35 }}
            style={{ transformOrigin: 'bottom' }}
            className="absolute inset-x-0 bottom-full pb-2.5"
          >
            <Panel aria-label="Ask the match" className="bg-night/90! p-4">
              {!user ? (
                <p className="py-3 text-center text-soft">
                  <Link to="/login" className="font-semibold text-ink underline underline-offset-4">
                    Log in
                  </Link>{' '}
                  to ask the match anything.
                </p>
              ) : (
                <div ref={list} aria-live="polite" className="grid max-h-[46dvh] gap-5 overflow-y-auto">
                  {entries.map((entry) => (
                    <Exchange key={entry.id} entry={entry} />
                  ))}
                  {entries.length === 0 && (
                    <div className="grid gap-1">
                      <p className="mb-1 text-sm text-faint">Answers come only from our match data.</p>
                      {IDEAS.map((idea) => (
                        <button
                          key={idea}
                          onClick={() => send(idea)}
                          className="press -mx-2 min-h-11 rounded-lg px-2 text-left text-soft hover:bg-fill hover:text-ink"
                        >
                          {idea}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </Panel>
          </motion.div>
        )}
      </AnimatePresence>

      <form
        onSubmit={(event: FormEvent) => {
          event.preventDefault()
          send(text)
        }}
        className="glass flex items-center gap-1 rounded-full p-1.5 pl-4 transition-colors focus-within:border-white/35"
      >
        <Mark className="size-5 shrink-0 text-soft" />
        <input
          ref={input}
          aria-label="Ask the match"
          placeholder={listening ? 'Listening…' : 'Ask the match anything'}
          value={text}
          maxLength={300}
          autoComplete="off"
          onFocus={() => setOpen(true)}
          onChange={(event) => setText(event.target.value)}
          className="min-h-11 min-w-0 flex-1 bg-transparent px-2 outline-none placeholder:text-soft"
        />
        {hear.possible && user && (
          <button
            type="button"
            onClick={listen}
            aria-label="Ask with your voice"
            className={`press grid size-11 place-items-center rounded-full hover:bg-fill-strong ${listening ? 'animate-breathe text-out' : 'text-soft'}`}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="size-5" aria-hidden>
              <rect x="9" y="3.5" width="6" height="11" rx="3" />
              <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v2.5" />
            </svg>
          </button>
        )}
        <button
          aria-label="Send the question"
          disabled={!text.trim() || ask.isPending || !user}
          className="press grid size-11 place-items-center rounded-full bg-ink text-night disabled:bg-fill-strong disabled:text-faint"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="size-5" aria-hidden>
            <path d="M12 19V5M6 11l6-6 6 6" />
          </svg>
        </button>
      </form>
    </div>
  )
}

function Exchange({ entry: { question, answer, error } }: { entry: Entry }) {
  // "after 12.3 overs" says more than "as of ball 812"
  const balls = useMatch((match) => match.balls)
  const asOf = answer && balls.find((ball) => ball.seq === answer.asOfSeq)
  return (
    <div className="grid animate-arrive gap-2">
      <p className="ml-10 justify-self-end rounded-2xl rounded-br-md bg-fill-strong px-3.5 py-2 wrap-anywhere">
        {question}
      </p>
      {!answer && !error && <p className="ai-coming no-end text-sm">Looking through the match…</p>}
      {error && <p className="text-out">{error}</p>}
      {answer && (
        <div className="ai-line mr-6">
          <p className={`text-pretty wrap-anywhere ${answer.refused ? 'text-soft' : ''}`}>
            {answer.answer}
          </p>
          {!answer.refused && (
            <p className="mt-1.5 text-xs text-faint">
              From {answer.sources.join(', ')}
              {asOf && `, after ${asOf.score.overs} overs`}
            </p>
          )}
        </div>
      )}
    </div>
  )
}
