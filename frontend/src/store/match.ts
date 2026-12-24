import { create } from 'zustand'
import type {
  Ball,
  ChatMessage,
  MatchStatus,
  Message,
  OpenOver,
  Person,
  Score,
  Snapshot,
} from '../lib/types'

// The live match, as this browser knows it. The socket puts messages in with receive(), and the
// components read from it:   const score = useMatch((match) => match.score)

const KEEP = 300 // balls in the feed, a bit more than one T20
const KEEP_CHAT = 200

export type MatchState = {
  connected: boolean
  status: MatchStatus | null // null until the first snapshot
  loopNo: number | null
  score: Score | null
  scoreSeq: number // the ball that score belongs to
  batters: Person[]
  bowler: Person | null
  openOver: OpenOver | null // the over fans can guess now
  lastSeq: number | null // the newest ball we have. The next connection asks for the ones after it
  balls: Ball[] // newest first
  chat: ChatMessage[] // oldest first
}

export const EMPTY: MatchState = {
  connected: false,
  status: null,
  loopNo: null,
  score: null,
  scoreSeq: 0,
  batters: [],
  bowler: null,
  openOver: null,
  lastSeq: null,
  balls: [],
  chat: [],
}

/** Which over can be guessed after this ball. The same table as PRD 15.2. */
export function openOverAfter(ball: Ball): OpenOver | null {
  if (ball.events.includes('innings_end') || ball.over === 20) {
    return ball.innings === 1 ? { innings: 2, over: 1 } : null
  }
  return { innings: ball.innings, over: ball.over + 1 }
}

/** Put balls in the feed: newest first, each one once. */
function merge(old: Ball[], more: Ball[]): Ball[] {
  const bySeq = new Map([...old, ...more].map((ball) => [ball.seq, ball]))
  return [...bySeq.values()].sort((a, b) => b.seq - a.seq).slice(0, KEEP)
}

/** The same for the chat, oldest first. A message can come twice: live, and in the last 50. */
export function mergeChat(old: ChatMessage[], more: ChatMessage[]): ChatMessage[] {
  const byId = new Map([...old, ...more].map((message) => [message.id, message]))
  return [...byId.values()].sort((a, b) => a.id - b.id).slice(-KEEP_CHAT)
}

function afterSnapshot(state: MatchState, snapshot: Snapshot): MatchState {
  // The server has fewer balls than we do: its database is new, so what we have is worthless
  const startAgain = state.lastSeq !== null && snapshot.latestSeq < state.lastSeq
  return {
    ...state,
    connected: true,
    status: snapshot.status,
    loopNo: snapshot.loopNo,
    score: snapshot.score,
    scoreSeq: snapshot.latestSeq,
    batters: snapshot.batters,
    bowler: snapshot.bowler,
    openOver: snapshot.nextPrediction,
    // After a break, the missed balls follow this message. So we don't have them yet: if the
    // connection breaks again now, we must still ask for them
    lastSeq: state.lastSeq === null || startAgain ? snapshot.latestSeq : state.lastSeq,
    balls: startAgain ? [] : state.balls,
  }
}

function afterBall(state: MatchState, ball: Ball): MatchState {
  if (ball.seq <= (state.lastSeq ?? 0)) return state // we have it already
  const next = { ...state, lastSeq: ball.seq, balls: merge(state.balls, [ball]) }
  // A missed ball: the snapshot has shown a newer score already, so don't go back in time
  if (ball.seq <= state.scoreSeq) return next
  return {
    ...next,
    status: 'live',
    loopNo: ball.loopNo,
    score: ball.score,
    scoreSeq: ball.seq,
    batters: [ball.batter, ball.nonStriker],
    bowler: ball.bowler,
    openOver: openOverAfter(ball),
  }
}

export function afterMessage(state: MatchState, message: Message): MatchState {
  switch (message.type) {
    case 'snapshot':
      return afterSnapshot(state, message)
    case 'ball':
      return afterBall(state, message)
    case 'chat':
      return { ...state, chat: mergeChat(state.chat, [message]) }
    case 'status':
      return { ...state, status: message.status }
    default:
      return state
  }
}

type Actions = {
  receive: (message: Message) => void
  setConnected: (connected: boolean) => void
  addOlder: (balls: Ball[]) => void // the balls before we arrived, for the feed only
  addChat: (messages: ChatMessage[]) => void
}

export const useMatch = create<MatchState & Actions>((set) => ({
  ...EMPTY,
  receive: (message) => set((state) => afterMessage(state, message)),
  setConnected: (connected) => set({ connected }),
  addChat: (messages) => set((state) => ({ chat: mergeChat(state.chat, messages) })),
  addOlder: (balls) => set((state) => ({ balls: merge(balls, state.balls) })),
}))
