import { create } from 'zustand'
import { WORTH_IT } from '../lib/catchup'
import type {
  Ball,
  Bucket,
  ChatMessage,
  Commentary,
  MatchStatus,
  Message,
  OpenOver,
  OverResult,
  Person,
  Prediction,
  Score,
  Snapshot,
} from '../lib/types'

// The live match, as this browser knows it. The socket puts messages in with receive(), and the
// components read from it:   const score = useMatch((match) => match.score)

const KEEP = 300 // balls in the feed, a bit more than one T20
const KEEP_CHAT = 200

export type GuessResult = OpenOver & { runs: number; guess: Bucket; points: number }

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
  liveSince: number // the newest ball when we connected. Later ones were seen live
  missed: { after: number; upTo: number } | null // while we were away, for "Catch me up"
  guessResult: GuessResult | null // how this fan's guess for the last over went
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
  liveSince: 0,
  missed: null,
  guessResult: null,
}

/** Which over can be guessed after this ball. The same table as PRD 15.2. */
export function openOverAfter(ball: Ball): OpenOver | null {
  if (ball.events.includes('innings_end') || ball.over === 20) {
    return ball.innings === 1 ? { innings: 2, over: 1 } : null
  }
  return { innings: ball.innings, over: ball.over + 1 }
}

/** How this fan's guess went. Null without a guess for that over. */
export function resultOf(over: OverResult, mine: Prediction[] | undefined): GuessResult | null {
  const guess = mine?.find((row) => row.innings === over.innings && row.over === over.over)?.bucket
  if (!guess) return null
  return { innings: over.innings, over: over.over, runs: over.runs, guess, points: over.points[guess] }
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
  const away = !startAgain && state.lastSeq !== null && snapshot.missed
  return {
    ...state,
    connected: true,
    liveSince: snapshot.latestSeq,
    missed:
      away && away >= WORTH_IT
        ? { after: snapshot.latestSeq - away, upTo: snapshot.latestSeq }
        : state.missed,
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

/** The AI's line for a ball we have. Fans who come later get it with the ball itself. */
function afterCommentary(state: MatchState, seq: number, line: Commentary): MatchState {
  const balls = state.balls.map((ball) =>
    ball.seq === seq ? { ...ball, commentary: { ...ball.commentary, ...line } } : ball,
  )
  return { ...state, balls }
}

export function afterMessage(state: MatchState, message: Message): MatchState {
  switch (message.type) {
    case 'snapshot':
      return afterSnapshot(state, message)
    case 'ball':
      return afterBall(state, message)
    case 'commentary': {
      const { type: _, seq, ...line } = message // without Hinglish in it, the ball keeps its own
      return afterCommentary(state, seq, line)
    }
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
  offerMissed: (after: number, upTo: number) => void
  caughtUp: () => void
  showGuessResult: (result: GuessResult) => void
  hideGuessResult: () => void
}

export const useMatch = create<MatchState & Actions>((set) => ({
  ...EMPTY,
  receive: (message) => set((state) => afterMessage(state, message)),
  setConnected: (connected) => set({ connected }),
  addChat: (messages) => set((state) => ({ chat: mergeChat(state.chat, messages) })),
  offerMissed: (after, upTo) => set({ missed: { after, upTo } }),
  caughtUp: () => set({ missed: null }),
  showGuessResult: (guessResult) => set({ guessResult }),
  hideGuessResult: () => set({ guessResult: null }),
  addOlder: (balls) => set((state) => ({ balls: merge(balls, state.balls) })),
}))
