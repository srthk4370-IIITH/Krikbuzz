// Everything the backend sends us. The socket messages are built in
// backend/app/realtime/messages.py, the answers of the API in each routes.py.

export type Person = { id: number; name: string }
export type OpenOver = { innings: number; over: number }
export type MatchStatus = 'live' | 'paused'

export type Score = {
  battingTeam: string
  runs: number
  wickets: number
  overs: string // "12.3"
  runRate: number
  target: number | null // null in innings 1
  requiredRate: number | null
}

export type Ball = {
  type: 'ball'
  seq: number // 1, 2, 3... never stops, also not when a new T20 begins
  loopNo: number // which T20
  innings: number
  over: number
  ball: number
  batter: Person
  nonStriker: Person
  bowler: Person
  runsBat: number
  extras: number
  extraType: 'wide' | 'noball' | null
  wicket: { type: string; playerOut: Person; fielder: Person | null } | null
  score: Score // after this ball
  commentary: { text: string; source: string; voice: string }
  events: string[] // "four", "wicket", "over_end", "innings_end", "match_end"...
  at: string
}

export type Snapshot = {
  type: 'snapshot'
  loopNo: number | null
  latestSeq: number
  status: MatchStatus
  missed: number
  truncated: boolean
  score: Score | null
  batters: Person[]
  bowler: Person | null
  nextPrediction: OpenOver | null
}

export type ChatMessage = { id: number; user: string; text: string; at: string }

// The answer to a message we sent. ref is the number we gave it
export type ChatReply =
  | { type: 'chat_sent'; ref: number; message: ChatMessage }
  | { type: 'chat_error'; ref: number | null; status: number; code: string; message: string }

// Not listed here, and ignored for now: commentary, innings_summary, chat_deleted
export type Message =
  | Snapshot
  | Ball
  | { type: 'status'; status: MatchStatus }
  | { type: 'heartbeat'; latestSeq: number }
  | { type: 'leaderboard'; loopNo: number; over: number }
  | ({ type: 'chat' } & ChatMessage)
  | ChatReply

export type User = { id: string; email: string; name: string; role: 'fan' | 'admin' }

export const BUCKETS = ['0-5', '6-10', '11+'] as const
export type Bucket = (typeof BUCKETS)[number]

export type Prediction = OpenOver & {
  bucket: Bucket
  status: 'pending' | 'scored' | 'void'
  points: number | null
}

export type Leaderboard = {
  loopNo: number | null
  leaderboard: { rank: number; userId: string; name: string; points: number; exact: number }[]
  me: { rank: number; points: number } | null
  lastWinner: { name: string; points: number } | null
}

export type BatterRow = Person & {
  runs: number
  balls: number
  fours: number
  sixes: number
  strikeRate: number
  out: boolean
  howOut: string
  onStrike: boolean
}

export type BowlerRow = Person & {
  overs: string
  runs: number
  wickets: number
  economy: number
  dots: number
  wides: number
  noballs: number
}

export type Scorecard = {
  loopNo: number | null
  finished: boolean
  result: string | null
  innings: {
    number: number
    score: Score // with the full team name
    batting: BatterRow[]
    yetToBat: Person[]
    bowling: BowlerRow[]
    extras: { wides: number; noballs: number; total: number }
    fallOfWickets: { wicket: number; runs: number; overs: string }[]
  }[]
}

export type Graphs = {
  loopNo: number | null
  innings: {
    innings: number
    team: string
    manhattan: { over: number; runs: number; wickets: number }[]
    worm: { over: number; total: number }[]
  }[]
}

export type History = {
  matches: {
    loopNo: number
    seasonNo: number
    matchNo: number
    result: string
    scores: Score[]
    endedAt: string
  }[]
  nextBefore: number | null
}

export type Season = {
  seasonNo: number
  table: {
    team: string
    name: string
    played: number
    won: number
    lost: number
    tied: number
    points: number
    netRunRate: number
  }[]
  topRuns: (Person & { team: string; runs: number })[]
  topWickets: (Person & { team: string; wickets: number })[]
}
