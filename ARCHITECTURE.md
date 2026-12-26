# Krikbuzz Live: architecture

A live cricket match centre. A simulator plays a never-ending T20 match called `demo`, one ball about every 2.5 seconds. Fans watch it live, predict overs, chat and ask questions answered by an AI that can only use our data.

The features, and the thinking behind the big decisions, are in the [README](README.md). This file has the details and the numbers. The full build guide is [`docs/PRD.md`](docs/PRD.md).

## 1. System

```mermaid
flowchart TB
  Fan[Fans' phones] <--> CF[Cloudflare Worker<br/>website files, one address]
  CF <-->|/api and /ws| Caddy
  subgraph VM[Azure VM, Malaysia West, Docker Compose]
    Sim[Simulator] -->|ball, internal port| Caddy[Caddy<br/>HTTPS + load balancer]
    Caddy --> B1[Backend 1<br/>API + sockets]
    Caddy --> B2[Backend 2<br/>API + sockets]
    B1 <--> R[(Redis<br/>Pub/Sub)]
    B2 <--> R
    W[Worker<br/>stats, points, AI] <--> R
  end
  B1 --> PG[(Postgres, Supabase<br/>ordered log of balls)]
  B2 --> PG
  W --> PG
  B1 & B2 --> FB[Firebase Auth]
  B1 & B2 & W --> AI[OpenAI]
```

| Component | Job | Count |
|---|---|---|
| Cloudflare Worker | Serves the website; forwards `/api` and `/ws`. Limits requests per address, and lets outsiders use only the contest's endpoints. One address that survives moving the backend | 1 |
| Caddy | HTTPS, health checks, spreads fans across backends | 1 |
| Backend | REST API, WebSockets, ingest of balls, chat checks, Ask | 2 |
| Simulator | Makes one ball every 2.5 s and hands it to ingest. Knows nothing else | 1 |
| Worker | Everything after a ball: stats, prediction points, leaderboard, wicket alerts, and all AI texts (commentary, win chance, summary, preview) | 1 |
| Redis | Pub/Sub between processes; chat rate limit; viewer counts | 1 |
| Postgres | Every table. The `balls` table is the ordered log | 1 |

All Python processes run the same image; a `ROLE` setting picks what starts. `ROLE=all` runs everything in one process for local development.

## 2. Life of a ball

```mermaid
sequenceDiagram
  participant S as Simulator
  participant B as Backend (ingest)
  participant P as Postgres
  participant R as Redis
  participant H as Both backends
  participant F as Fans
  participant W as Worker
  S->>B: ball 813 (via Caddy, Backend 1 preferred)
  B->>P: transaction: insert ball, update match row
  B->>R: publish
  B-->>S: saved
  R->>H: ball 813
  H->>F: ball + score + template commentary
  R->>W: wake up
  W->>P: read balls after its cursor; write stats and points
  W->>R: AI commentary, leaderboard
  R->>H: forwarded to fans
```

**Rules**
1. `seq` only increases, for the life of the match.
2. Save first, then publish. A ball fans see always exists in Postgres.
3. Ingest is idempotent: the simulator resends a ball until it hears "saved".
4. Every process applies the same balls in the same order with the same pure function, `apply_ball`, so all agree. The simulator's own score travels with each ball as a check.
5. Nothing slow happens between saving and publishing. AI and stats run in the worker.

## 3. Data model

```mermaid
erDiagram
  teams ||--o{ players : has
  matches ||--o{ loops : repeats
  loops ||--o{ balls : contains
  loops ||--o{ player_match_stats : has
  loops ||--o{ innings_stats : has
  loops ||--o{ innings_summaries : has
  loops ||--o{ win_chances : has
  users ||--o{ predictions : makes
  loops ||--o{ predictions : for
  users ||--o{ chat_messages : writes
  users ||--o{ push_subscriptions : has
```

| Table | Purpose | Key constraint |
|---|---|---|
| `matches` | The one `demo` match; last `seq`; the over open for predictions | |
| `loops` | Each T20 played inside `demo`; result, final scorecard, and the AI's preview | unique (`match_id`, `loop_no`) |
| `balls` | Every delivery, never edited | **unique (`match_id`, `seq`)** |
| `commentary` | AI lines, in English and sometimes Hinglish; template lines are rebuilt, not stored | unique (`match_id`, `seq`) |
| `innings_stats`, `player_match_stats` | Fast stats, written as absolute values | unique per loop and innings or player |
| `innings_summaries` | The AI's story of an innings, with its 3 highlights | unique (`loop_id`, `innings`) |
| `win_chances` | Who will win, after every over, and why | unique (`loop_id`, `innings`, `over`) |
| `predictions` | One per fan per over | **unique (`user_id`, `loop_id`, `innings`, `over`)** |
| `chat_messages` | Chat history | index (`match_id`, `id`) |
| `users` | Firebase uid, name, email. After a first login with Google, the row is made by the first request | Role lives in the Firebase token |
| `push_subscriptions` | Browsers that want wicket alerts, for one T20 | unique (`endpoint`) |
| `ai_days` | Tokens and seconds of voice on each day: the AI budget | one row a day |
| `voice_clips` | Sentences the commentator has said, as mp3, to use them again | unique (`text`) |
| `worker_state` | Worker's cursor: last `seq` processed | |

**Balls are the truth.** Scores and stats can always be rebuilt from them. A **loop** is one complete T20 inside the never-ending `demo` match, so innings stay 1 and 2 and predictions are keyed per loop.

## 4. Realtime

**Connecting:** `/ws?matchId=demo&since=<seq>`. The first message is a snapshot with the live score and how many balls were missed.

**Replay without gaps or repeats.** Each backend keeps the last hour of balls in memory, already serialised. On connect:

```
queue = new queue
queue ← snapshot
queue ← every ball in the window after `since`
add queue to the live list        # no await in between
```

Python's event loop only switches tasks at `await`, so no ball can arrive between replay and going live. Each fan has their own queue, so a slow phone delays only itself; a full queue disconnects that fan, who reconnects with `since` and loses nothing.

**Redis forgets.** If a backend sees `seq` jump (814 → 816), it loads 815 from Postgres before sending on. A fan more than an hour behind gets the whole window, marked `truncated`.

## 5. Predictions

Ingest updates the single "open over" on the match row in the same transaction that saves a ball. A prediction locks the same row, checks the open over and inserts. So a prediction either lands before the over's first ball or sees it has started. The unique constraint, not a prior check, stops double predictions. The worker scores each over once it ends (10 points for the right bucket, 3 for the neighbouring one), touching only `pending` rows so repeats are harmless.

## 6. AI and grounding

| Feature | How it stays grounded |
|---|---|
| Commentary | Every ball ships with a template line built from its data. The worker asks the LLM for a better line using only that ball's facts, only while someone is watching. Any number not in the facts → keep the template |
| Ask the match | An agent with read-only tools over a frozen copy of the match state. Code does arithmetic (`calculate` tool). Every number in the answer must appear in a tool result, or it retries once and then refuses |
| Moderation | Our word lists for English, Hindi and Hinglish, then OpenAI's moderation and a language model as a second judge, both at the same time. One "no" blocks. If OpenAI fails, the word lists decide |
| Innings summary | Code picks the three highlights; the LLM tells the story and writes the captions, with the same number check |
| Match preview | Code picks one player to watch from each team, from the saved stats; the LLM writes the words, with the same number check |
| Win chance | A formula for each over (logistic regression over run rate and wickets, fitted on 9,000 matches of our own engine). The LLM may move it by 10 points at most, and says why in one sentence |
| Commentator's voice | A text-to-speech model says a sentence that our code has written. At big moments, while somebody listens. If it can't, the website plays a recording |

**Money:** tokens are counted per day in Postgres (`ai_days`), because three processes spend and Redis forgets. Each day may use what is left divided by the days that are left. No AI is asked while nobody watches: a hidden tab, or one untouched for 10 minutes, doesn't count as a viewer.

## 7. Failure behaviour

| Fails | Fans see | Recovery |
|---|---|---|
| Simulator | Short pause | Docker or its watchdog restarts it; it reloads state from a backend |
| One backend | Reconnect to the other, nothing missed | Caddy health checks; Docker restart |
| Worker | Template commentary only | Restarts and resumes from its cursor |
| Redis | Short pause | Restart; backends fill gaps from Postgres |
| Postgres | "Match paused"; reading still works | Simulator retries the same ball until saved |
| OpenAI | Templates; word-list moderation; Ask unavailable | Automatic |
| Whole VM | The website from Cloudflare, and the last scorecard from the fan's own browser | Point the Worker at the fallback host |

## 8. Trade-offs

| Choice | Instead of | Why | Cost |
|---|---|---|---|
| Postgres as the ordered log | Kafka, Redis Streams | Balls already have `seq`; nothing extra to run | Worker polls every 3 s as a fallback |
| Redis Pub/Sub | Streams | Simple; gaps are filled from Postgres anyway | Messages lost while a process is disconnected |
| Separate simulator and worker | Leader election in the backends | Each fails alone; slow AI can't delay balls | More containers |
| Scorecard computed in each backend | Shared copy in Redis | Fast reads; same tested code everywhere | Every process applies every ball |
| A formula for the win chance | Playing the match to its end 400 times after every over | No CPU cost on the server, and no jumps between overs | Has to be fitted again when the odds change |
| Agent with tools | Text retrieval (TF-IDF, vectors) | Cricket questions need sums and comparisons | Slower; more tokens |
| Pause when Postgres is down | Keep bowling from memory | Never show a ball that wasn't saved | Visible pause |
| Template first, AI later | AI only | Never blocks the feed; fits a tiny budget | Unwatched balls keep the template |
| One VM with two backends | Several machines | Fits the budget; proves horizontal fan-out | Not true high availability |

## 9. Scaling to 100,000 fans

Writes stay at one ball per 2.5 seconds, so **the database is not the bottleneck**. Sending is: 100,000 fans ÷ 2.5 s = 40,000 messages a second, roughly 20 MB/s. In order, we would:

1. Add backend containers, then machines, behind a managed load balancer. Redis already copies each ball to all of them.
2. Move Redis to its own machine, or a managed pub/sub service.
3. Spread reconnects with random delays, so a network blip doesn't bring everyone back in the same second.
4. Serve snapshots and history from a CDN.
5. Across machines, add leader election for the simulator and partition the worker by match.

## 10. Measured

**On the live link, 26 December 2026,** from one laptop, through Cloudflare. Each fan is one WebSocket that stays open:

| | 50 fans | 800 fans |
|---|---|---|
| Got in | 50 | 800 |
| Connections we cut on purpose | 7 | 0 |
| Balls missing, or received twice | 0 and 0 | 0 and 0 |
| Fans with a different score for the same ball | 0 | 0 |
| Connections lost by themselves | 0 | 0 |
| Delay from bowled to received, typical | 0.09 s | 0.26 s |
| 95 of 100 under | 0.25 s | 0.54 s |
| Slowest | 0.25 s | 1.66 s |
| Connection tries that failed, and worked later | 1 | 7 of about 807 |

The delays trust the laptop's clock. With 800 fans, the laptop itself was a part of the delay: it has to prepare the encryption for each connection, and to read every message in one program.

**The server** has 2 processors and 4 GB. Shortly after the test with 800 fans, all six containers together used about 440 MB.

**Before that, on copies of the system**

| What we did | Result |
|---|---|
| Killed the simulator 6 times during 4 matches, 797 balls | None missing, none repeated |
| Killed the worker 6 times, cut Postgres and Redis | Every row of statistics is the same as after a clean replay |
| Killed one of two backends behind Caddy | Its fans were on the other one after 0.5 s |
| 240 guesses at the moment an over began | Each one saved in time, or refused |
| 20 chat messages from one fan at the same moment | Exactly 5 passed |
| Added 60 ms to every database trip | Worker needed up to 2.8 s for a ball: too slow. So the server is close to the database |

**Data**

| | |
|---|---|
| Balls | 34,560 a day, 145 bytes each with the index |
| Database on 31 January | About 250 MB, estimated from the measured rows. The free plan has 500 MB |
| Database traffic | About 5.2 KB for a ball, 180 MB a day. The free plan has 5 GB a month, so this is close to the limit |
| AI | About $0.00007 for a line in English, $0.00012 for both languages |

## 11. Security

- **Passwords** are only at Firebase. Tokens are signed, and checked on every request.
- **Admin** is a claim inside the token, set once by a script. Never by email address.
- **The way in:** only Cloudflare knows the key that Caddy asks for. Going straight to the server gives 403, and `/internal` gives 404 to the outside.
- **Limits:** 1,000 requests a minute for one address at Cloudflare, 5 chat messages in 10 seconds and 5 questions a minute for one fan, counted over both backends.
- **Wicket alerts:** only addresses of the real push services are accepted, because our server calls them.
- **Secrets** are only in `.env` files, never in the repo or in the image.
