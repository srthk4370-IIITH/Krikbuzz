import { api } from './api'
import type { Scorecard } from './types'

// The scorecard, also without a network. Every scorecard of the live match is kept in this browser,
// with its time, so nobody takes an old score for a live one. PRD 19.12

const KEY = 'krikbuzz-scorecard'

export type Saved = { card: Scorecard; at: number }

export async function liveScorecard(): Promise<Scorecard> {
  const card = await api<Scorecard>('/api/matches/demo/scorecard')
  try {
    localStorage.setItem(KEY, JSON.stringify({ card, at: Date.now() }))
  } catch {
    // Private mode, or the storage is full. Then there is none offline
  }
  return card
}

export function lastScorecard(): Saved | null {
  try {
    const saved: Saved = JSON.parse(localStorage.getItem(KEY) ?? '')
    return saved.card.innings.length > 0 ? saved : null
  } catch {
    return null
  }
}

/** "4:32 PM", or "25 Dec, 4:32 PM" if it wasn't today. */
export function timeText(at: number, now = Date.now()): string {
  const time = new Date(at)
  const today = time.toDateString() === new Date(now).toDateString()
  const clock = time.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }).toUpperCase()
  return today ? clock : `${time.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}, ${clock}`
}
