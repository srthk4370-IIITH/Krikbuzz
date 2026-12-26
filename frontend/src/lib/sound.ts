import { create } from 'zustand'
import { useLanguage } from './language'
import type { Ball } from './types'
import { isVisible } from './watching'

// The commentator's voice at fours, sixes, wickets and milestones. Two sources:
//
//   live         "Siiix! Rawat, what a hit!" The server makes it while the ball is flying, and tells
//                us with a "voice" message: backend/app/ai/voice.py
//   recordings   without names, from our own files. When the server says it has none, or says nothing
//
// Only in English: in Hinglish it didn't sound real. Always off at the start: no page should make
// noise by itself.

// How many recordings there are of each: public/shouts/four-1.mp3 to four-6.mp3
const SHOUTS = {
  bowled: 2, caught: 3, lbw: 2, runout: 2, stumped: 1, hundred: 1, fifty: 2, six: 6, four: 6,
}
type Kind = keyof typeof SHOUTS

/** The recording for this ball, or null: then it is no big ball. A milestone is rarer than the six that made it. */
export function shoutFor(ball: Ball): string | null {
  const kind = (ball.wicket?.type ?? ['hundred', 'fifty', 'six', 'four'].find((one) => ball.events.includes(one))) as
    | Kind
    | undefined
  if (!kind || !SHOUTS[kind]) return null
  return `/shouts/${kind}-${(ball.seq % SHOUTS[kind]) + 1}.mp3`
}

// One player for all: a phone lets it play later, without a tap, only if a tap has started it once
let player: HTMLAudioElement | null = null
let newest = '' // what should play now
const SILENCE = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA='

// Loaded completely, and then played from memory: an iPhone doesn't play a file from an address
// that can't send it in parts, and ours can't
const loaded = new Map<string, Promise<string>>()
function load(file: string): Promise<string> {
  let sound = loaded.get(file)
  if (!sound) {
    sound = fetch(file).then(async (answer) => {
      if (!answer.ok) throw new Error(`No sound: ${answer.status}`)
      return URL.createObjectURL(await answer.blob())
    })
    sound.catch(() => loaded.delete(file)) // try again next time
    loaded.set(file, sound)
  }
  return sound
}

async function play(file: string, instead?: string) {
  newest = file
  try {
    const sound = await load(file)
    if (!player || newest !== file || !useSound.getState().on) return // something newer, or off
    player.src = sound
    await player.play()
  } catch {
    if (instead && newest === file) await play(instead) // else it is quiet
  }
}

export const useSound = create<{ on: boolean; toggle: () => void }>((set, get) => ({
  on: false,
  toggle: () => {
    const on = !get().on
    set({ on })
    if (!on) return player?.pause()
    player ??= new Audio()
    player.src = SILENCE // inside the tap, and not after loading: only this unlocks the player
    player.play().catch(() => {})
    void play('/shouts/four-1.mp3') // so the fan hears what they switched on
  },
}))

const PATIENCE = 3500 // ms for the server. It gives up a little earlier itself

const live = new Map<number, string | null>() // ball -> its live shout. null: the server has none
let waiting: { seq: number; recording: string; timer: ReturnType<typeof setTimeout> } | null = null

export const listens = () => useSound.getState().on && useLanguage.getState().language === 'english'

/** Shout about this ball. again: from a replay, which never cuts off a shout that is on. */
export function shout(ball: Ball, again: boolean) {
  const recording = shoutFor(ball)
  if (!recording || !listens() || !player) return
  if (again) {
    if (player.paused) void play(live.get(ball.seq) ?? recording, recording)
    return
  }
  if (waiting) clearTimeout(waiting.timer)
  waiting = null
  // Already here, because the sentence was not new. Or the server doesn't speak for a hidden tab
  if (live.has(ball.seq) || !isVisible()) {
    void play(live.get(ball.seq) ?? recording, recording)
    return
  }
  const timer = setTimeout(() => {
    waiting = null
    if (listens()) void play(recording)
  }, PATIENCE)
  waiting = { seq: ball.seq, recording, timer }
}

/** The server has a live shout for this ball, or knows that there will be none. */
export function voiceArrived(seq: number, clip: number | null) {
  live.set(seq, clip === null ? null : `/api/matches/demo/voice/${clip}`)
  if (waiting?.seq !== seq) return
  const { recording, timer } = waiting
  clearTimeout(timer)
  waiting = null
  if (listens()) void play(live.get(seq) ?? recording, recording)
}
