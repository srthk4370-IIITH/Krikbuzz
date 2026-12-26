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

// A ready-made line comes with every ball. If the AI writes a better one, it follows a second or
// two later, as its own message
type Source = 'template' | 'ai'
export type Commentary = {
  text: string // English
  hinglish?: string
  source: Source // of the English line
  hinglishSource?: Source // the AI writes Hinglish only while a fan reads it. Missing: a template
  voice: 'calm' | 'loud'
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
  shot: string | null // "drive"
  zone: number | null // 1 to 8, see shots.ts
  score: Score // after this ball
  commentary: Commentary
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

// Not listed here, and ignored for now: chat_deleted
export type Message =
  | Snapshot
  | Ball
  | { type: 'status'; status: MatchStatus }
  | { type: 'heartbeat'; latestSeq: number }
  | ({ type: 'commentary'; seq: number } & Commentary)
  | ({ type: 'leaderboard' } & OverResult)
  | ({ type: 'chat' } & ChatMessage)
  | ({ type: 'innings_summary'; loopNo: number } & Summary)
  | ({ type: 'match_preview'; loopNo: number } & Preview)
  | { type: 'voice'; seq: number; clip: number | null } // null: play a recording
  | ({ type: 'win_chance'; loopNo: number } & WinPoint)
  | ChatReply

// Our code picks the three, the AI writes the captions: backend/app/ai/highlights.py
export type Highlight = { caption: string } & (
  | { kind: 'best_over'; over: number; runs: number; bowler: string; balls: number[] }
  | ({
      kind: 'top_knock'
      runs: number
      balls: number
      fours: number
      sixes: number
      out: boolean
      shots: { zone: number; runs: number }[]
    } & Person)
  | ({
      kind: 'best_spell'
      overs: string
      wickets: number
      runs: number
      economy: number
      victims: string[]
    } & Person)
)
export type Summary = { innings: number; text: string; highlights: Highlight[] }

// Written by the AI when a match begins: backend/app/ai/preview.py
export type Preview = { text: string; players: (Person & { team: string; why: string })[] }

/** GET /summary: everything the AI has told about one match. */
export type Told = { preview: Preview | null; summaries: Summary[] }

// After one over: how likely the first of the two teams wins, in per cent, and a sentence why
export type WinPoint = { innings: number; over: number; chance: number; why: string }
export type WinChance = { loopNo: number | null; teams: string[]; points: WinPoint[] }

export type MatchInfo = { teams: { short: string; name: string }[]; viewers: number }

export type AskAnswer = { answer: string; sources: string[]; asOfSeq: number; refused: boolean }

// An over has been scored. points: what each guess gets, such as { '0-5': 3, '6-10': 10, '11+': 3 }
export type OverResult = OpenOver & { loopNo: number; runs: number; points: Record<Bucket, number> }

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
  // By a formula, no AI. Not in the scorecards that were saved before 26 Dec
  playerOfTheMatch?: (Person & { team: string; batting: string | null; bowling: string | null }) | null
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
    wagonWheel: { batterId: number; zone: number; runs: number }[]
    partnerships: { batterIds: number[]; runs: number; balls: number; out: boolean }[]
    batters: Person[]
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

export type Numbers = {
  matches: number
  batting: {
    innings: number
    runs: number
    highest: number
    average: number | null
    strikeRate: number
    fours: number
    sixes: number
    fifties: number
  } | null
  bowling: {
    innings: number
    overs: string
    wickets: number
    economy: number
    best: string
    dots: number
  } | null
}

// Against one bowler, or against one batter
export type Duel = Person & { team: string; balls: number; runs: number; outs: number }

export type PlayerPage = Person & {
  team: { short: string; name: string }
  role: 'batter' | 'bowler' | 'allrounder' | 'keeper'
  bats: 'right' | 'left'
  bowls: string | null
  knownFor: string
  seasonNo: number
  season: Numbers
  career: Numbers
  lastMatches: {
    loopNo: number
    against: string
    live: boolean
    batted: boolean
    runs: number
    balls: number
    out: boolean
    wickets: number
    conceded: number
    overs: string
  }[]
  asBatter: Duel[]
  asBowler: Duel[]
}
