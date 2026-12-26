# Krikbuzz Live: PRD and build guide

A live cricket match centre with AI. This document is the single source for what we are building, why, and how. Someone with intermediate Python and React skills should be able to build the whole project from it.

| | |
|---|---|
| **Deadline** | Sunday 27 December 2026, 11:59 PM IST. Aim to submit by 8 PM |
| **Live link stays up until** | 31 January 2027 |
| **Diagram** | The interactive system design diagram (claude.ai artifact) shows every journey and failure step by step |
| **Status** | Version 2. Architecture final; built from the spec, your notes and our discussion |

---

## 0. How to use this document

**Read sections 1 to 3 first.** They explain the product and the system. After that, read each section when you reach that step in the roadmap (section 25).

**Tags**

| Tag | Meaning |
|---|---|
| **[Spec]** | Required by the problem statement. Never change it |
| **[Agreed]** | Decided in our discussion or your notes. Includes the details in section 28.1, filled in while writing and accepted on 22 Dec |

**Who writes what.** You write the core: engine, ingest, realtime hub, worker jobs, predictions, chat checks, AI agent. This document gives those parts as **pseudo-code, rules, traps and tests**, not finished code. Boilerplate (configs, Docker, CI, seed data) is given in full, because it isn't interesting to write.

### Glossary

| Word | Meaning here |
|---|---|
| **Ball** | One delivery, including wides and no-balls |
| **Legal ball** | A ball that counts towards the six in an over. Wides and no-balls don't |
| **seq** | The ball's number within the `demo` match. 1, 2, 3, forever. Never resets |
| **Loop** | One complete T20 played inside the never-ending `demo` match |
| **Season** | 6 loops: each pair of our 3 teams plays twice |
| **Ingest** | The backend endpoint that receives a ball from the simulator, saves it and announces it |
| **Fan-out** | Sending one message to every connected fan |
| **Window** | The last hour of balls kept in each backend's memory |
| **Snapshot** | The first socket message: the current score |
| **Gap** | A missing `seq`, for example receiving 816 after 814 |
| **Idempotent** | Safe to repeat: doing it twice gives the same result as once |
| **Owner / cursor** | The worker's note of the last ball it finished, so it can continue after a crash |

---

## 1. Product

### The experience

A fan opens one link on their phone. A T20 is in progress between gully teams, and a new ball arrives about every 2.5 seconds. On the tin-scoreboard header, the number plates flip with each ball. Below are tabs for the live feed with commentary, the scorecard, graphs, predictions and chat. An Ask button answers questions about the match. If their network drops, they get every ball they missed, and can tap **Catch me up** for a quick replay.

### Users and powers

| Role | Can | How they get it |
|---|---|---|
| **Guest** | Watch everything: score, feed, scorecard, graphs, chat, leaderboard. Read-only **[Agreed]** | No login |
| **Fan** | Guest powers, plus predict, chat, ask, report a message | Sign up |
| **Admin** | Fan powers, plus `/simulate`, delete messages, ban from chat, view reports | Account created once by a script **[Agreed]** |

### Scope

| ID | Requirement | Points area | When |
|---|---|---|---|
| M1 | Sign up, log in, roles fan and admin enforced on the server | Auth and roles, 10 | Core |
| M2 | Every ball stored with `seq`; scoreboard with runs, wickets, overs (legal balls only) and run rate, correct to the ball | Live feed and data model, 12 | Core |
| M3 | Every ball to every fan within 1 second; reconnecting fan sends last `seq` and gets every missed ball, in order, before live ones | Realtime, 20 | Core |
| M4 | Predict next over's runs bucket; locked when the over starts; one per fan per over; 10 or 3 points; live leaderboard | Predictions, 15 | Core |
| M5 | Realtime chat; 5 messages per 10 seconds; AI moderation blocks abuse with HTTP 422 | Fan chat, 10 | Core |
| M6 | (a) AI line for every ball, from ball data only, never blocking the feed. (b) "Ask the match" from stored data, never inventing a number, refusing what the data can't answer | AI features, 18 | Core |
| M7 | Responsive mobile UI; loading, empty and error states; keyboard and screen reader basics | Engineering, 15 (with tests, docs, commits) | Core |
| G1 | Two backend instances with Redis pub/sub | No separate line | Core, on AWS |
| G2 | AI innings summary with 3 highlights | No separate line | After core |
| Bonus | PWA with offline scorecard, voice Ask, wicket push alerts | Up to +30 | After core, in that order |
| Extras | Catch me up, graphs, reports and admin page | None | After core |

**Scoring rules from the spec:** 100 core points plus up to 30 bonus, capped at 100. Mandatory items count **only if they work on the live link**. Final score is 50% project, 50% a 20-minute AI walkthrough of your code.

### Not building

GIFs (Tenor no longer accepts new developers), free hits, byes, leg-byes, super overs, Kafka, database sharding, user profile pages, password reset, email verification.

**If time runs short, cut in this order:** push alerts, reports and admin page, wagon wheel screen, Catch me up.

---

## 2. Decisions and reasons

| Area | Decision | Why | What we gave up |
|---|---|---|---|
| Backend | FastAPI, Python, managed with **uv** | Your pick; async suits sockets | |
| Database | Supabase Postgres, Mumbai region | Managed; data survives if our VM dies | 500 MB limit |
| DB access | **Tortoise ORM** | Your pick; async models | No composite primary keys |
| Auth | **Pure Firebase**, admin by custom claim | No password storage for us | 1-hour tokens, Firebase on the login path |
| Process shape | **Simulator, backends and worker as separate containers**, same code and image | Each fails alone; no leader election | Six containers to run |
| Ball route | Simulator → Caddy → **one backend saves and publishes** | Production pattern: one ingest, one log | One extra hop |
| Ordered log | The `balls` table in Postgres | Already ordered by `seq`; nothing extra to run | |
| Fan-out | **Redis Pub/Sub** | Simple; named in G1 | Forgets messages, so backends fill gaps from Postgres |
| After-ball work | **One worker** reads balls in order from Postgres | Never loses work; keeps slow AI away from fans | Commentary arrives slightly later |
| Score calculation | Each backend applies every ball itself | Fast reads; self-check against the simulator's score | |
| Truth | Balls are truth; the scorecard is calculated | The score can never disagree with the balls | |
| Stats | Written by the worker after every ball, as absolute values | Season tables and records stay fast and safe to repeat | |
| Replay | Last hour in memory, everything in Postgres | One request can never pull a million balls | Very long gaps get a shortened replay |
| Redis location | **On the AWS VM**, in Docker. Hosted Redis (Redis Cloud free plan) **only if we fall back to Render** | Fast, no outside limits | Render needs one more account |
| Redis down | **Wait** for Docker to restart it, then fill gaps | Least code | Short pause |
| Postgres down | **Pause** the match | A wrong score is worse than a short stop | Short pause |
| Ask | LLM agent with read-only tools | Handles open questions | Slower than one call |
| Commentary | Template line at once; AI line later while someone watches | $2.70 total budget | Unwatched balls keep the template |
| Frontend | React, Vite, TypeScript, Tailwind | Builds to plain files; easy PWA | No server rendering |
| Hosting | **Cloudflare Worker** in front, **AWS VM** in Mumbai | One free HTTPS address; backend can move without changing the link | One more hop |
| Fallback | Render, if AWS isn't live on the night of 23 Dec | Same image | One instance only |

---

## 3. Architecture

### 3.1 Components

| Component | What it is | Count | Talks to |
|---|---|---|---|
| **Fan's browser** | React app, installable PWA | Many | Cloudflare only |
| **Cloudflare Worker** | Serves website files; forwards `/api/*` and `/ws` | 1 (Cloudflare's network) | Caddy |
| **Caddy** | HTTPS, load balancer, health checks | 1 | Backends |
| **Backend** (`ROLE=api`) | REST API, WebSockets, ingest, chat checks, Ask | 2 | Postgres, Redis, Firebase, OpenAI, simulator |
| **Simulator** (`ROLE=simulator`) | Makes one ball every 2.5 seconds | 1 | Caddy (internal port) only |
| **Worker** (`ROLE=worker`) | Stats, prediction points, leaderboard, commentary, summary, push | 1 | Postgres, Redis, OpenAI |
| **Redis** | Pub/Sub channel, chat rate limit, viewer counts | 1 | Backends, worker |
| **Postgres** (Supabase) | Every table, and the ordered log of balls | 1 | Backends, worker |
| **Firebase Auth** | Passwords and tokens | External | Backends |
| **OpenAI** | Commentary, Ask, moderation, summary | External | Backends, worker |

All our Python containers run **the same image**. The `ROLE` setting decides what starts. `ROLE=all` runs everything in one process, for your laptop and for Render.

### 3.2 The whole system

```mermaid
flowchart TB
  Fan[Fans' phones] <--> CF[Cloudflare Worker]
  CF <-->|/api and /ws| Caddy
  subgraph VM[AWS VM, Mumbai]
    Sim[Simulator] -->|ball, internal port| Caddy
    Caddy --> B1[Backend 1]
    Caddy --> B2[Backend 2]
    B1 <--> R[(Redis)]
    B2 <--> R
    W[Worker] <--> R
  end
  B1 --> PG[(Postgres)]
  B2 --> PG
  W --> PG
  B1 --> FB[Firebase]
  B2 --> FB
  B1 --> AI[OpenAI]
  B2 --> AI
  W --> AI
```

### 3.3 Life of one ball

```mermaid
sequenceDiagram
  participant S as Simulator
  participant C as Caddy (internal)
  participant B as Backend 1 (ingest)
  participant P as Postgres
  participant R as Redis
  participant H as Both backends
  participant F as Fans
  participant W as Worker
  S->>C: POST /internal/balls (ball 813)
  C->>B: prefers Backend 1
  B->>P: one transaction: insert ball, update match row
  B->>R: publish ball 813
  B-->>S: 200 saved
  R->>H: ball 813
  H->>F: ball message with score and template line
  R->>W: ball 813 (a wake-up signal)
  W->>P: read balls after cursor, write stats, points
  W->>R: publish commentary, leaderboard
  R->>H: forward
  H->>F: forward
```

### 3.4 The rules that keep it correct

1. **`seq` only goes up**, for the life of the `demo` match.
2. **Balls are never edited or deleted.**
3. **Save first, then publish.** If we crash between them, the ball is in Postgres and the gap check recovers it. The other order could show fans a ball that never existed.
4. **Every ball goes through ingest.** Only the ingest endpoint writes to `balls`.
5. **`engine/` never imports** the database, web, Redis or AI code.
6. **Every process applies the same balls, in the same order, with the same `apply_ball`**, so they all agree.
7. **Anything that may run twice must be idempotent:** ingest, stats, points, summaries.
8. **Nothing slow sits between ingest and publish.** No AI, no stats.
9. **Live messages reach fans only through Redis.** Even the backend that saved a ball or a chat message doesn't send it straight to its own fans; it waits for Redis like the other backend. One path to write and debug. See section 11.

### 3.5 Async and threads

Each process runs **one event loop on one thread**. Tasks switch only at `await`.

| Rule | Why |
|---|---|
| Code without `await` runs without interruption | So no locks are needed around shared memory |
| **Never block the loop.** No `time.sleep`, no blocking HTTP, no heavy loops | While it is blocked, no fan receives anything |
| Blocking libraries (`firebase-admin`) run through `asyncio.to_thread()` | Moves the wait off the loop |
| Threads never touch shared state | Return the result; the loop applies it |
| Use async clients: `redis.asyncio`, `AsyncOpenAI`, `httpx.AsyncClient` | They don't block |
| One Uvicorn worker per container | Each worker would be a separate process with its own memory |
| Keep a reference to every background task | Python may garbage-collect a task nothing refers to |
| In development, run with `PYTHONASYNCIODEBUG=1` | Warns when something blocks the loop for over 100 ms |

### 3.6 Failure behaviour

| What dies | What fans see | How it recovers |
|---|---|---|
| **Simulator** | Score pauses a few seconds | Docker restarts it, or its watchdog exits after 10 seconds frozen. It loads the current match from a backend and continues |
| **Backend 1** | Its fans reconnect to Backend 2 without missing anything | Caddy's health check sends new balls and fans to Backend 2. Docker restarts Backend 1 |
| **Worker** | Template commentary only; leaderboard pauses | Docker restarts it; it continues from its cursor. Nothing lost |
| **Redis** | Pause; chat stops spreading | Docker restarts it, and our clients keep trying to reconnect. Backends see the `seq` jump and load the gap from Postgres. **[Agreed: just wait]** |
| **Postgres** | "Match paused". Score and feed still load from memory; chat history shows an error; sending chat or predictions gets 503 | Simulator retries the same ball every second until saved |
| **OpenAI** | Template commentary; chat checked by word list only; Ask unavailable | By itself |
| **Firebase** | New logins fail. Logged-in fans mostly continue | By itself |
| **Caddy** | Nothing live for a few seconds | Docker restarts it |
| **Whole VM** | Website still opens from Cloudflare with the last saved scorecard | You start Render and change `BACKEND_URL`. Data is safe in Supabase |
| **Cloudflare** | Nothing | Out of our hands |

### 3.7 Growing to 100,000 fans

| Fans | First problem | Fix |
|---|---|---|
| 50 (their test) | None expected; prove it with our load test | |
| 1,000 | One backend process's CPU for sending | More backend containers; Redis already copies to all |
| 10,000 | One VM's network and memory | More VMs behind a managed load balancer; Redis on its own machine |
| 100,000 | **Sending**: 100,000 ÷ 2.5 s = 40,000 sends/s, about 20 MB/s. Reconnect storms after a blip | Many socket servers; random reconnect delays; a managed pub/sub service; snapshot from a CDN |
| Never the problem | Postgres writes: still one ball per 2.5 s | Sharding would not help |

---

## 4. Tech stack and packages

Use the latest stable version of each at setup; `uv.lock` and `package-lock.json` pin them.

### Backend (Python 3.12+)

| Package | Purpose |
|---|---|
| `fastapi`, `uvicorn[standard]` | Web framework and server, with WebSocket support |
| `tortoise-orm[asyncpg]` | ORM on the asyncpg driver |
| (built into Tortoise) | Migrations: `tortoise makemigrations`, then `tortoise migrate`. No extra package |
| `redis` | `redis.asyncio` client, Pub/Sub and Lua scripts |
| `httpx` | Async HTTP: simulator to ingest, Firebase REST sign-in |
| `firebase-admin` | Create users, set claims, verify tokens |
| `openai` | `AsyncOpenAI` for chat, tools and moderation |
| `pydantic-settings` | Settings from environment |
| `pywebpush` | Push alerts. Its async version, so no thread is needed |
| Dev: `pytest`, `pytest-asyncio`, `ruff`, `websockets` | Tests, lint, load test client |

### Frontend (Node 20+)

| Package | Purpose |
|---|---|
| `react`, `react-dom`, `react-router` | UI and routes |
| `@tanstack/react-query` | Data from the REST API: caching, loading and error states |
| `zustand` | Live match state from the socket |
| `tailwindcss` | Styling |
| `recharts` | Manhattan and worm graphs |
| `motion` | Scoreboard flips and highlight cards |
| `firebase` | Web SDK, to keep tokens fresh |
| `vite`, `vite-plugin-pwa` | Build, service worker, manifest |
| Dev: `typescript`, `vitest`, `wrangler` | Types, tests, Cloudflare deploys |

---

## 5. Repository structure

**Owner:** S = you, C = Claude after your approval, both = together.

```
Krikbuzz/
├─ backend/
│  ├─ pyproject.toml, uv.lock          C   packages
│  ├─ Dockerfile                       C   one image for every role
│  ├─ app/
│  │  ├─ main.py                       S   builds the FastAPI app for ROLE=api
│  │  ├─ run.py                        S   entry point: starts the right role
│  │  ├─ config.py                     C   settings
│  │  ├─ db.py                         C   Tortoise setup
│  │  ├─ models.py                     S   every table
│  │  ├─ bus.py                        S   Redis Pub/Sub, plus in-memory version
│  │  ├─ errors.py                     C   one error format
│  │  ├─ logging.py                    C   JSON logs
│  │  ├─ watchdog.py                   S   exits a frozen process
│  │  ├─ engine/                           PURE PYTHON
│  │  │  ├─ types.py                   S   Player, Ball, MatchState...
│  │  │  ├─ rules.py                   S   apply_ball
│  │  │  ├─ odds.py                    S   outcome probabilities
│  │  │  ├─ selection.py               S   next batter, next bowler
│  │  │  ├─ bowl.py                    S   decide one ball
│  │  │  ├─ fixtures.py                S   seasons and fixtures
│  │  │  └─ scorecard.py               S   scorecard views from a state
│  │  ├─ simulator/
│  │  │  ├─ loop.py                    S   the 2.5 second loop
│  │  │  ├─ client.py                  S   sends balls to ingest, retries
│  │  │  └─ control.py                 S   tiny internal server for /simulate
│  │  ├─ ingest/
│  │  │  ├─ routes.py                  S   /internal/* endpoints
│  │  │  └─ service.py                 S   save, update match row, publish
│  │  ├─ realtime/
│  │  │  ├─ window.py                  S   last hour in memory
│  │  │  ├─ state.py                   S   this backend's live match state
│  │  │  ├─ listener.py                S   reads Redis, fills gaps
│  │  │  ├─ hub.py                     S   fans, queues, broadcast
│  │  │  ├─ messages.py                S   builds every socket message
│  │  │  └─ routes.py                  S   /ws
│  │  ├─ worker/
│  │  │  ├─ loop.py                    S   reads balls after cursor
│  │  │  ├─ stats.py                   S   innings and player stats
│  │  │  ├─ scoring.py                 S   prediction points
│  │  │  ├─ finish.py                  S   end of innings and match
│  │  │  └─ viewers.py                 C   is anyone watching?
│  │  ├─ auth/
│  │  │  ├─ firebase.py                C   Firebase calls in threads
│  │  │  ├─ deps.py                    S   current_user, require_admin
│  │  │  └─ routes.py                  S   signup, login, me
│  │  ├─ matches/
│  │  │  ├─ routes.py                  both
│  │  │  └─ service.py                 both  scorecard, graphs, season, history
│  │  ├─ predictions/
│  │  │  ├─ routes.py                  S
│  │  │  └─ service.py                 S   place, leaderboard
│  │  ├─ chat/
│  │  │  ├─ routes.py                  S
│  │  │  ├─ service.py                 S   order of checks
│  │  │  ├─ rate_limit.py              S   sliding window in Redis
│  │  │  ├─ moderation.py              S   word list + OpenAI
│  │  │  └─ wordlist.txt               C
│  │  ├─ ai/
│  │  │  ├─ client.py                  C   one AsyncOpenAI, token logging
│  │  │  ├─ prompts.py                 both
│  │  │  ├─ templates.py               C   template commentary lines
│  │  │  ├─ commentary.py              S
│  │  │  ├─ tools.py                   S   Ask tools
│  │  │  ├─ tool_list.py               C   the tools as the AI sees them
│  │  │  ├─ agent.py                   S   Ask loop
│  │  │  ├─ number_check.py            S
│  │  │  ├─ summary.py                 S   innings summary
│  │  │  └─ routes.py                  S   POST /ask
│  │  ├─ admin/routes.py               S   simulate, reports, bans
│  │  └─ push/service.py               both  wicket alerts, later
│  ├─ migrations/                          generated
│  ├─ scripts/
│  │  ├─ seed.py, seed_data.json       C   teams, 33 players, demo match
│  │  └─ create_admin.py               S
│  └─ tests/
│     ├─ unit/                         both
│     ├─ contract/                     both
│     └─ load/fifty_clients.py         both
├─ frontend/
│  ├─ package.json, vite.config.ts, tsconfig.json, index.html   C
│  ├─ wrangler.jsonc                   C
│  ├─ worker/index.ts                  both  Cloudflare forwarding
│  ├─ public/                          C   icons
│  └─ src/
│     ├─ main.tsx, App.tsx, routes.tsx C
│     ├─ lib/api.ts                    S   fetch wrapper, error type
│     ├─ lib/socket.ts                 S   reconnecting socket
│     ├─ lib/firebase.ts               C
│     ├─ lib/types.ts                  both  every message and response
│     ├─ store/match.ts                S   live match state
│     ├─ pages/                            Home, Match, Login, Signup, Admin
│     ├─ features/                         scoreboard, feed, scorecard, graphs,
│     │                                    predict, leaderboard, chat, ask,
│     │                                    highlights, catchup, voice
│     ├─ components/                       Button, Tabs, Sheet, States, Toast
│     └─ styles/                           tokens.css, flip.css
├─ docker-compose.yml                  C   production
├─ docker-compose.dev.yml              C   local Postgres and Redis
├─ Caddyfile                           C
├─ .env.example                        C
├─ .github/workflows/ci.yml            C
├─ README.md, ARCHITECTURE.md          both
└─ docs/PRD.md
```

**Inside each feature folder:** `routes.py` handles HTTP only (read the request, call the service, return a response). `service.py` holds the logic. Database calls live in services. **Routes stay thin**, so logic can be tested without HTTP.

---

## 6. Setup

### 6.1 Accounts (all free)

| Service | Do | Note what |
|---|---|---|
| GitHub | New **public** repo, created after 21 Dec | Repo URL |
| Supabase | New project, region **South Asia (Mumbai)** | Session pooler connection string (port 5432), from the Connect dialog |
| Redis Cloud | **Only for the Render fallback.** Free database (30 MB, 30 connections), in the region nearest the Render service | Connection URL with its password, for `REDIS_URL` |
| Firebase | New project, enable Email/Password and Google sign-in | Web API key, web app config, a service account JSON (Project settings → Service accounts) |
| OpenAI | Check balance; **auto-recharge off**; check Limits page | API key, requests per minute for your model and for moderation |
| Cloudflare | Free account | Your `workers.dev` subdomain |
| AWS | Already have it; confirm **Free plan** and credit | Credit amount and expiry |
| DuckDNS | Sign in, create a name | e.g. `krikbuzz-api.duckdns.org` and its token |

**Never paste keys into chat, code or commits.** They go in `.env` (local) and the VM's `.env`.

### 6.2 First commands

```bash
# repo root
git init                     # already done
# write .gitignore FIRST (6.4), then:
cd backend && uv init --app && uv add fastapi "uvicorn[standard]" "tortoise-orm[asyncpg]" redis httpx firebase-admin openai pydantic-settings
uv add --dev pytest pytest-asyncio ruff websockets
cd ../frontend && npm create vite@latest . -- --template react-ts
npm i react-router @tanstack/react-query zustand recharts motion firebase
npm i -D tailwindcss @tailwindcss/vite vite-plugin-pwa vitest wrangler
```

### 6.3 Local development

Run Postgres and Redis in Docker locally, so you never touch production data while developing.

```yaml
# docker-compose.dev.yml
services:
  postgres:
    image: postgres:16
    environment: { POSTGRES_PASSWORD: dev, POSTGRES_DB: krikbuzz }
    ports: ["5432:5432"]
  redis:
    image: redis:7
    ports: ["6379:6379"]
```

```bash
docker compose -f docker-compose.dev.yml up -d
cd backend
uv run python -m app.run          # ROLE=all from .env: everything in one process
cd ../frontend && npm run dev     # Vite proxies /api and /ws to 127.0.0.1:8000
```

Vite proxy, so the browser sees one address in development too:

```ts
// vite.config.ts (part)
server: { proxy: { "/api": "http://127.0.0.1:8000", "/ws": { target: "ws://127.0.0.1:8000", ws: true } } }
```

Use a **separate Firebase project for development** if you can, so test users don't mix with real ones.

### 6.4 `.gitignore`, before the first commit

```
.env
.env.*
!.env.example
*firebase*.json
*service-account*.json
desktop.ini
CONTEXT/*
__pycache__/
.venv/
.pytest_cache/
.ruff_cache/
node_modules/
dist/
.wrangler/
```

The spec checks **history** for secrets. If one is ever committed, **revoke and replace the key**. Deleting the file is not enough.

---

## 7. Database

### 7.1 Main idea

**Balls are the truth.** Every score, scorecard and stat can be rebuilt from them. Stats tables exist only so reads are fast.

```mermaid
erDiagram
  teams ||--o{ players : has
  matches ||--o{ loops : repeats
  loops ||--o{ balls : contains
  loops ||--o{ innings_stats : has
  loops ||--o{ player_match_stats : has
  loops ||--o{ innings_summaries : has
  users ||--o{ predictions : makes
  loops ||--o{ predictions : for
  users ||--o{ chat_messages : writes
  chat_messages ||--o{ reports : gets
  users ||--o{ push_subscriptions : has
```

### 7.2 What is a loop?

The spec wants a match `demo` that loops forever. Real matches end. So `demo` is **one row in `matches`**, and each T20 inside it is **one row in `loops`**. Innings stay 1 and 2, and a fan can predict "innings 1, over 3" again in the next loop because predictions are keyed by loop.

### 7.3 Tables

Types are Postgres types. In Tortoise: `SmallIntField`, `IntField`, `BigIntField`, `CharField(max_length=…)`, `TextField`, `JSONField`, `DatetimeField`, `ForeignKeyField`.

**`teams`**

| Column | Type | Rules |
|---|---|---|
| id | smallint PK | |
| name | varchar(60) | unique. Chai Tapri Chargers, Gali No. 7 Gladiators, Terrace Tigers |
| short_name | varchar(4) | CTC, GNG, TT |

**`players`**

| Column | Type | Rules |
|---|---|---|
| id | smallint PK | |
| team_id | FK teams | |
| name | varchar(60) | |
| role | varchar(12) | `batter`, `bowler`, `allrounder`, `keeper` |
| batting_order | smallint | 1 to 11 |
| bat_hand | varchar(5) | `right`, `left` |
| bowl_style | varchar(20), null | `fast`, `medium`, `offspin`, `legspin`, `leftspin`. Null if he doesn't bowl |
| bat_skill, bowl_skill | smallint | 0 to 100 |
| quirk | varchar(160) | One true fact commentary may use |

Each team has **at least 6 players who bowl** (see the bowler trap in 8.6).

**`matches`**

| Column | Type | Rules |
|---|---|---|
| id | varchar(32) PK | `demo` |
| name | varchar(80) | "Krikbuzz Gully League" |
| current_loop_id | int, null | The current loop. A plain number, not a foreign key: `loops` already points here, and Tortoise's migration can't create two tables that point at each other |
| last_seq | int | 0 before the first ball |
| next_innings, next_over | smallint, null | The one over open for predictions. Sent by the simulator with each ball |

No status column: each backend works out `live` or `paused` from the time of the last ball (11.5). It couldn't be saved while Postgres is down anyway.

**`loops`**

| Column | Type | Rules |
|---|---|---|
| id | serial PK | |
| match_id | FK matches | unique with `loop_no` |
| loop_no | int | 1, 2, 3... |
| season_no, match_in_season | int | Calculated, see 8.8 |
| team_a_id, team_b_id, batting_first_id | FK teams | |
| rng_seed | bigint | Lets you replay a loop exactly when debugging |
| first_seq, last_seq | int, null | Range of balls. `last_seq` set when finished |
| status | varchar(10) | `live`, `finished` |
| winner_id | FK teams, null | Null for a tie |
| result_text | varchar(120) | "Terrace Tigers won by 14 runs" |
| scorecard | jsonb, null | Final scorecard, saved once |
| started_at, ended_at | timestamptz | |

**`balls`**: the ordered log

| Column | Type | Rules |
|---|---|---|
| id | bigserial PK | Only because Tortoise needs a single-column key |
| match_id | FK matches | **unique with `seq`** |
| seq | int | |
| loop_id | FK loops | |
| innings | smallint | 1, 2 |
| over | smallint | 1 to 20 |
| ball | smallint | 1 to 6: the legal ball being attempted. A wide repeats the number |
| batter_id, non_striker_id, bowler_id | FK players | |
| runs_bat | smallint | 0 to 6 |
| extras | smallint | |
| extra_type | varchar(6), null | `wide`, `noball` |
| wicket_type | varchar(8), null | `bowled`, `caught`, `lbw`, `runout`, `stumped` |
| player_out_id, fielder_id | FK players, null | |
| shot | smallint, null | 1 to 8, see 8.5 |
| zone | smallint, null | 1 to 8 |
| bowled_at | timestamptz | |

Not stored: legal or not, totals, run rate. All are calculated.

**`commentary`**: AI lines only

| Column | Type | Rules |
|---|---|---|
| id | bigserial PK | |
| match_id, seq | | unique together |
| text | varchar(400) | |
| voice | varchar(5) | `calm`, `loud` |
| created_at | timestamptz | |

Template lines are never stored. They are rebuilt from the ball every time with the same choice (8.10), which saves a lot of the 500 MB.

**`innings_stats`**: unique (`loop_id`, `innings`)

`batting_team_id`, `runs`, `wickets`, `legal_balls`, `wides`, `noballs`, `target` (null), `last_seq`

**`player_match_stats`**: unique (`loop_id`, `player_id`)

| Group | Columns |
|---|---|
| Who | `loop_id`, `player_id`, `team_id` |
| Batting | `batted` (bool), `runs`, `balls_faced`, `fours`, `sixes`, `is_out`, `how_out` (text) |
| Bowling | `legal_balls_bowled`, `runs_conceded`, `wickets`, `wides`, `noballs`, `dots` |
| Safety | `last_seq` |

**`worker_state`**: the worker's cursor

| Column | Type | Rules |
|---|---|---|
| name | varchar(20) PK | `main` |
| last_seq | int | Last ball fully processed |
| updated_at | timestamptz | |

**`users`**

| Column | Type | Rules |
|---|---|---|
| id | varchar(128) PK | Firebase uid |
| email | varchar(255) | unique. Only returned to its owner |
| name | varchar(40) | |
| chat_banned_at | timestamptz, null | |
| created_at | timestamptz | |

No role column: the role lives in the Firebase token.

**`predictions`**

| Column | Type | Rules |
|---|---|---|
| id | bigserial PK | |
| user_id, loop_id, innings, over | | **unique together**: stops double predictions |
| bucket | varchar(4) | `0-5`, `6-10`, `11+` |
| status | varchar(8) | `pending`, `scored`, `void` |
| points | smallint, null | 10, 3, 0 |
| created_at | timestamptz | |

**`chat_messages`**

| Column | Type | Rules |
|---|---|---|
| id | bigserial PK | |
| match_id | FK matches | |
| user_id | FK users | |
| user_name | varchar(40) | Copied at send time, so old messages keep the name used then |
| text | varchar(300) | |
| status | varchar(8) | `visible`, `deleted` |
| checked_by | varchar(8) | `ai`, `wordlist` |
| created_at | timestamptz | |

**`innings_summaries`**: unique (`loop_id`, `innings`). `text`, `highlights` (jsonb), `source` (`ai`, `template`), `created_at`

**Later features**
- `reports`: `id`, `message_id`, `reporter_id`, `reason` (varchar 200), `created_at`; unique (`message_id`, `reporter_id`).
- `push_subscriptions`: `id`, `user_id`, `endpoint` (unique), `p256dh`, `auth`, `created_at`.

### 7.4 Indexes

| Index | Serves |
|---|---|
| `balls` unique (`match_id`, `seq`) | Replay, gap fill, worker reads; blocks saving a `seq` twice |
| `predictions` unique (`user_id`, `loop_id`, `innings`, `over`) | Double prediction check |
| `predictions` (`loop_id`, `innings`, `over`) | Scoring an over, leaderboard |
| `chat_messages` (`match_id`, `id`) | Latest messages and paging |
| `loops` unique (`match_id`, `loop_no`) | Next loop, season pages |
| `player_match_stats` unique (`loop_id`, `player_id`) | Stats upserts, season sums |
| `commentary` unique (`match_id`, `seq`) | Attaching lines to balls |

`balls` needs **no** `loop_id` index: a loop's balls are `first_seq` to `last_seq`. Tortoise 1.2 does not index foreign keys unless you set `db_index=True`, so the unique keys and indexes above are the only ones (checked in Postgres on 22 Dec).

### 7.5 Size

About 34,560 balls a day, about 1.3 million by 31 January. At an estimated 150 to 180 bytes each including indexes: **200 to 240 MB** of 500 MB. Measure after the first full day:

```sql
SELECT relname, pg_size_pretty(pg_total_relation_size(relid))
FROM pg_catalog.pg_statio_user_tables ORDER BY pg_total_relation_size(relid) DESC;
```

If it grows faster than expected: archive old loops' balls (keep their `scorecard` JSON) and delete them. That would be the only exception to rule 2, done by hand, never automatically.

### 7.6 Tortoise notes

- **Connection:** Supabase **session pooler, port 5432**. The transaction pooler (6543) breaks asyncpg's prepared statements.
- **Pool:** at most 4 connections per process (`maxsize`). 2 backends and 1 worker × 4 = 12. The session pooler allows 15 clients by default, so 3 stay free for migrations. Check **Pool Size** in Supabase's database settings.
- **Transactions:** `async with in_transaction():` around grouped writes.
- **Row lock:** `await Match.select_for_update().get(id="demo")` inside a transaction.
- **Conditional update:** `await PlayerMatchStats.filter(loop_id=…, player_id=…, last_seq__lt=seq).update(runs=47, …, last_seq=seq)` returns the number of rows changed.
- **Unique violation:** catch `tortoise.exceptions.IntegrityError`.
- **Raw SQL** is fine when Tortoise gets in the way: `Tortoise.get_connection("default").execute_query(...)`.

### 7.7 Seed data

`seed_data.json` holds 3 teams × 11 players: names, roles, batting order, hand, bowling style, skills and quirks. Example player:

```json
{ "name": "Kabir Menon", "team": "TT", "role": "bowler", "batting_order": 9,
  "bat_hand": "right", "bowl_style": "legspin", "bat_skill": 22, "bowl_skill": 81,
  "quirk": "pauses at the top of his run-up before every ball" }
```

`seed.py` creates teams, players and the `demo` match row with `last_seq = 0`. It must be **safe to run twice** (skip what exists).

---

## 8. Match engine (`engine/`)

Pure Python. No database, network, clock or global random. Pass a `random.Random` into every function that needs chance, so tests can fix the seed and get the same match each time.

### 8.1 Types (`types.py`)

```python
@dataclass(frozen=True)
class Player:  id: int; name: str; team_id: int; role: str; batting_order: int
               bat_hand: str; bowl_style: str | None; bat_skill: int; bowl_skill: int; quirk: str

@dataclass(frozen=True)
class Ball:    seq: int; loop_no: int; innings: int; over: int; ball: int
               batter_id: int; non_striker_id: int; bowler_id: int
               runs_bat: int; extras: int; extra_type: str | None
               wicket_type: str | None; player_out_id: int | None; fielder_id: int | None
               shot: int | None; zone: int | None

@dataclass
class BatterCard:  player_id: int; runs=0; balls=0; fours=0; sixes=0; out=False; how_out=""
@dataclass
class BowlerCard:  player_id: int; legal_balls=0; runs=0; wickets=0; wides=0; noballs=0; dots=0

@dataclass
class InningsState:
    number: int; batting_team: int; bowling_team: int
    runs=0; wickets=0; legal_balls=0; wides=0; noballs=0
    striker: int; non_striker: int; next_batter_index: int
    current_bowler: int | None; previous_over_bowler: int | None
    batters: dict[int, BatterCard]; bowlers: dict[int, BowlerCard]
    over_runs: dict[int, int]          # over number -> runs, for predictions and graphs
    fall_of_wickets: list[tuple[int, int, int]]   # (wicket number, score, legal balls)
    target: int | None; complete=False

@dataclass
class MatchState:
    loop_no: int; teams: dict; players: dict[int, Player]
    innings: list[InningsState]; last_seq: int; result: str | None; finished=False
```

Useful helper properties: `overs_text`, `run_rate`, `required_rate`, `balls_left`, `current_over`, `next_prediction`.

### 8.2 Two functions, kept apart

```python
ball  = bowl(state, rng, forced=None)   # decides what happens; changes nothing
state = apply_ball(state, ball)         # updates the score; no randomness
```

`apply_ball` changes the state **in place** and returns the same object, because copying it for every ball would make tests and restores slow. Where a frozen moment is needed (Ask), use `copy.deepcopy`.

`apply_ball` runs in the simulator, in every backend, in the worker, and when restoring. **If it is correct, everything agrees.** Write it first, test it hardest.

### 8.3 Scoring rules (`rules.py`)

| Delivery | Legal | Team runs | Batter runs | Batter balls | Bowler runs | Bowler wicket |
|---|---|---|---|---|---|---|
| 0 to 6 off the bat | Yes | +n | +n | +1 | +n | |
| Wide | No | +1 | 0 | 0 | +1 | |
| No-ball, n off the bat | No | +1+n | +n | +1 | +1+n | |
| Bowled, caught, lbw, stumped | Yes | 0 | 0 | +1 | 0 | Yes |
| Run out, n completed | Yes | +n | +n | +1 | +n | **No** |

**[Agreed]** simplifications: wickets only on legal balls; a wide is exactly 1 run; a run out completes 0 or 1 run, and either batter can be out (50/50); fours and sixes counted only off the bat.

**Order inside `apply_ball`:**
0. Set `current_bowler = ball.bowler_id`.
1. Add runs and extras to team, batter and bowler, as in the table.
2. If legal: `legal_balls += 1`, bowler's legal balls `+= 1`, batter's balls `+= 1`.
3. No-ball: batter's balls `+= 1` too (they faced it); not a legal ball.
4. Dot: legal ball with 0 team runs → bowler `dots += 1`.
5. Wicket: mark the batter out with `how_out`; `wickets += 1`; record fall of wicket; the next batter takes the dismissed one's place (`player_out_id`: striker or non-striker). On the 10th wicket nobody comes in.
6. Strike: if `runs_bat` is odd, swap. (Wides: 1 run is not run, so no swap.)
7. End of over (legal balls a multiple of 6 and the ball was legal): swap strike; `previous_over_bowler = current_bowler`; `current_bowler = None`.
8. End of innings: 10 wickets, 120 legal balls, or target reached. Set `complete = True`. If it was innings 1, **open innings 2 here**, with its target and opening batters.
9. End of match: after innings 2 completes, set the result and `finished = True`.

**Trap:** after the last ball of innings 1, the state already points at innings 2. A ball's score, events and `checkScore` must use `state.innings[ball.innings - 1]`, not the latest innings.

**Display and calculation**

| Value | Formula |
|---|---|
| Overs text | `f"{legal_balls // 6}.{legal_balls % 6}"`: 75 → `12.3` |
| `over` stored on a ball | `legal_balls_before // 6 + 1`: 1 to 20 |
| Run rate | `runs * 6 / legal_balls`, or 0 if no balls. Never divide by `12.3` |
| Target | First innings runs + 1 |
| Required rate | `(target - runs) * 6 / balls_left` |
| Result | "X won by N runs", "X won by N wickets", "Match tied" |

### 8.4 Odds (`odds.py`)

**Starting weights per delivery [Agreed]**

| dot | 1 | 2 | 3 | 4 | 6 | wicket | wide | no-ball |
|---|---|---|---|---|---|---|---|---|
| 33 | 36 | 7 | 0.5 | 10.5 | 5 | 4.5 | 3 | 0.5 |

About 155 runs and 5 to 6 wickets an innings before adjustments.

**Adjustments [Agreed numbers]:** multiply, then `rng.choices(outcomes, weights)`. No need to make them add up to 100.

1. **Skill:** `edge = (bat_skill - bowl_skill) / 100`
   - four, six: `× (1 + 0.6 × edge)`
   - wicket: `× (1 - 0.6 × edge)`
   - dot: `× (1 - 0.25 × edge)`
2. **Phase**
   - Overs 1 to 6: four `× 1.2`, six `× 0.9`
   - Overs 7 to 15: one `× 1.1`, four `× 0.8`
   - Overs 16 to 20: six `× 1.8`, four `× 1.2`, wicket `× 1.5`, dot `× 0.85`
3. **Chase:** `pressure = clamp(required_rate / 8, 0.6, 1.8)`
   - four, six: `× pressure`
   - wicket: `× 1.15 × pressure`: in proportion to the runs needed per over. Tuned on 26 Dec so that the chase wins 50% (before: 56%)
4. Clamp every weight to at least 0.1, so nothing becomes impossible or negative.

**No-ball, runs off the bat [Agreed]:** fixed odds, no adjustments: 0 runs 50, 1 run 30, four 12, six 8.

**Tune by simulation:** a script that plays 1,000 matches and prints average innings score, wickets, sixes and how batters 1 to 3 compare with 9 to 11. Aim for innings of 140 to 175.

### 8.5 Ball details (`bowl.py`)

After choosing the outcome:

| Detail | Rule |
|---|---|
| Wicket type [Agreed] | caught 60, bowled 18, lbw 10, run out 8, stumped 4. Stumped only off spin |
| Fielder | Caught: a random fielder; keeper for 1 in 4. Run out: random fielder. Stumped: keeper |
| Run-out runs | 0 or 1 |
| Run-out batter [Agreed] | Striker or non-striker, 50/50 |
| `shot` | 1 drive, 2 cut, 3 pull, 4 sweep, 5 flick, 6 loft, 7 defend, 8 edge |
| `zone` (right-hander) | 1 third man, 2 point, 3 cover, 4 long-off, 5 long-on, 6 midwicket, 7 square leg, 8 fine leg |
| Shot to zone | drive: 3, 4, 5 · cut: 2, 1 · pull: 6, 7 · sweep: 7, 8, 6 · flick: 6, 7, 8 · loft: 4, 5, 6 · edge: 1, 8 · defend: none |
| Dots | Usually `defend`; no zone |
| Left-handers | Same numbers; the UI mirrors the drawing |

`forced` (from `/simulate`) skips step one and uses the given outcome.

### 8.6 Selection (`selection.py`)

- **Next batter:** lowest `batting_order` not yet batted.
- **Next bowler:** among the bowling team's bowlers, exclude anyone with 4 overs and the bowler of the previous over. Pick one with `rng.choices`, weight = `bowl_skill * overs_left`.
- **The trap:** with only 5 bowlers, over 20 can have no legal bowler left. With 6 or more it can't: the other five hold 20 overs, and only 19 are gone before over 20. **Test 1,000 innings** and assert no rule breaks.
- **Opening order** is batting order 1 and 2.

### 8.7 Scorecard views (`scorecard.py`)

Functions that turn a `MatchState` into plain dicts for the API, messages, Ask tools and the final `loops.scorecard`. Keep **one** implementation so every screen agrees.

### 8.8 Fixtures and seasons (`fixtures.py`)

```
season_no       = (loop_no - 1) // 6 + 1
match_in_season = (loop_no - 1) % 6          # 0..5
order           = [(A,B), (B,C), (C,A), (B,A), (C,B), (A,C)]
```

Who bats first: `rng` choice ("won the toss and chose to bat"). **Points:** win 2, tie 1, loss 0. **Ties on points:** net run rate = runs scored ÷ overs faced − runs conceded ÷ overs bowled, over the season, where an all-out innings counts as 20 overs. Season champion: top of the table after match 6 **[Agreed: no final]**.

### 8.9 Events and milestones

`events_for(state, ball)` in `rules.py` is called **after** `apply_ball` and returns the `events` list in 11.5. The old state is gone by then, so it works backwards. For example, a fifty happened on this ball if the batter has 50 or more now and had fewer than 50 before `runs_bat`.

Calculated by our code, passed to the AI: batter 50, 100; bowler 3 and 5 wickets; team 100, 150, 200; last-over finish; tie.

### 8.10 Template commentary (`ai/templates.py`)

Plain Python strings per event, several variants each. Pick with `seq % len(variants)` so the same ball always gets the same line. Example:

```python
FOUR = ["{batter} drives through {region} for four.",
        "Four! {batter} finds the gap at {region}.",
        "{bowler} overpitches and {batter} punishes him: four."]
```

Every ball message carries its template line from the start, so **every ball always has a commentary line**, and the AI line replaces it when ready.

---

## 9. Simulator (`simulator/`)

### 9.1 Job

Make one ball every 2.5 seconds and hand it to ingest. It knows nothing about fans, Redis or the database.

**Only one simulator may run at a time [Agreed].** We rely on this and don't check it. Two at once would mix two different matches, because ingest answers `duplicate` for any `seq` it already has, even if the ball is different. In production it is one container of its own, not part of the two backends. Take care on Render, where a deploy can overlap with the old process. If it ever happens: ingest should answer 409 when the ball differs from the saved one.

### 9.2 Starting up

1. `GET http://caddy:8081/internal/state` (with the internal key) returns the teams and players, `lastSeq`, the current loop's settings (`loop_no`, teams, batting first, `rng_seed`) and all its balls. `loop` is null before the first one.
2. Rebuild the state with `apply_ball` over those balls.
3. If there is no loop, or it is finished: `POST /internal/loops` with the next `loop_no` (idempotent). The reply holds the new loop's settings.
4. Create `rng = random.Random(f"{rng_seed}:{last_seq}")`. Seeding with `last_seq` means a restart doesn't replay the same random choices.

### 9.3 The loop (`loop.py`)

```
next_at = monotonic()
forever:
    wait until next_at, or until an admin "bowl now" arrives
    if match finished: create next loop, rebuild state, continue
    forced = next queued admin event, or None
    ball = bowl(state, rng, forced)
    state = apply_ball(state, ball)     # first, so we can send the score after it
    send_until_saved(ball, state)       # client.py; on 409, reload the state
    if this was a normal ball: next_at += 2.5
    else: next_at = monotonic() + 2.5                              # an admin's ball
    if next_at < monotonic() - 2.5: next_at = monotonic() + 2.5   # far behind: don't burst
    watchdog.beat()
```

**Timing trap:** `await asyncio.sleep(2.5)` at the end adds the work time to every gap and can drift past the spec's 3 seconds. Schedule against `time.monotonic()`.

**Admin balls are extra [Agreed].** After one, the next normal ball comes 2.5 seconds later, counted from now. Not `next_at += 2.5`: then it could come almost 5 seconds after the last ball. Admin requests wait in an `asyncio.Queue`, so two quick `/simulate` calls bowl two balls.

**No breaks [Spec]:** "at least one ball every 3 seconds, looping forever". The next innings and the next loop start on the next tick.

### 9.4 Sending (`client.py`)

`POST http://caddy:8081/internal/balls` with the ball, plus from the simulator's state after it: `checkScore` (`{runs, wickets}` of the ball's innings) and `nextInnings`, `nextOver` (the over now open for predictions, or null). Ingest can't work these out, because it doesn't know when an innings ends.

| Reply | Meaning | Simulator does |
|---|---|---|
| 200 `saved` | New ball saved | Continue |
| 200 `duplicate` | Already saved earlier | Continue (an earlier reply was lost) |
| 409 `expected: N` | Its `seq` is wrong | Reload state (9.2) |
| 503 or timeout | Database down or backend dead | **Retry the same ball** after 1 second, forever. Never skip |

Timeout 3 seconds. Because ingest is idempotent, retrying is always safe.

### 9.5 Control (`control.py`)

A tiny FastAPI app on port 8100, reachable only inside Docker. `POST /internal/bowl {event}` with the internal key: adds the event to the queue and wakes the loop. Called by the backend when an admin calls `/simulate`.

### 9.6 Watchdog (`watchdog.py`)

A daemon **thread** checks every 2 seconds when the loop last called `beat()`. Over 10 seconds: log and `os._exit(1)`; Docker restarts the container. The retry loop also calls `beat()`, so a Postgres outage doesn't cause restarts. The worker uses the same watchdog.

---

## 10. Ingest (`ingest/`)

Runs in every backend. Reached only through Caddy's internal port, protected by the `X-Internal-Key` header.

### 10.1 `POST /internal/balls`

```
validate the internal key and the body
async with in_transaction():
    match = select_for_update(matches, id)
    if ball.seq <= match.last_seq:
        if a ball with this seq exists: return 200 duplicate (and publish it again)
    if ball.seq != match.last_seq + 1: return 409 {expected: last_seq + 1}
    insert ball, with bowled_at = now            # the engine has no clock
    match.last_seq = seq
    match.next_innings, match.next_over = values sent by the simulator (15.2)
    if it starts a loop: loop.first_seq = seq
    save match
publish raw ball + bowled_at + checkScore to channel match:demo
return 200 saved
```

- **Publishing a duplicate again** covers the case "saved, then crashed before publishing". Fans ignore repeats by `seq`.
- If Postgres fails: return 503; publish nothing.
- If Redis fails after saving: return 200 anyway. The ball is safe, and backends fill the gap later.

### 10.2 Other internal endpoints

| Endpoint | Purpose |
|---|---|
| `GET /internal/state` | For the simulator: `lastSeq`, all teams and players (it can't read the database), current loop settings and balls |
| `POST /internal/loops` | Create loop `loop_no` if missing; set `matches.current_loop_id`. The backend picks the teams (8.8), draws `rng_seed` and does the toss with it. Idempotent: asking again returns the same loop and toss |

### 10.3 Caddy for the simulator

The simulator calls `http://caddy:8081`. That port is not published to the internet. Caddy sends to **Backend 1 first** while it is healthy (`lb_policy first`), and to Backend 2 if not. See 21.4.

---

## 11. Realtime (`realtime/`)

**Redis carries live news between processes. The WebSocket is a normal FastAPI one that lives inside its backend [Agreed].** `hub.py` and the `/ws` route never import Redis. Each backend has **one** Redis listener for all its fans, not one per fan.

| Part | Its only job | Must never |
|---|---|---|
| `ingest/` | Check, save, publish | Touch a WebSocket |
| `listener.py` | Take messages from Redis, fill gaps from Postgres, update state and window, call `broadcast` | Touch a WebSocket itself |
| `window.py` | Remember the last hour of balls | Use `await` |
| `hub.py` | Keep the list of fans; put each message in every fan's queue | Read Redis or Postgres |
| `/ws` route | Connect one fan, send from their queue, clean up | Know where balls come from |

| A fan needs | Comes from |
|---|---|
| Balls happening now | Redis → listener → hub → socket |
| Balls missed while disconnected, including Catch me up | This backend's window → socket |
| The current score on connecting | This backend's match state → socket |
| Anything older than the window | Postgres, through the REST API |

**Test for any new feature: does every fan need to see it?** Yes (ball, chat, commentary, leaderboard): publish it to Redis. No (snapshot, Ask answer): this backend replies directly. If Redis is down, fans stay connected and can still get missed balls, but nothing new arrives until it is back.

### 11.1 Each backend's state (`state.py`, `listener.py`)

Each backend keeps a `MatchState` and the window, both updated **only** by the listener.

**Startup order (the trap):** subscribe to Redis **first**, buffer what arrives, then load from Postgres, then apply the buffer skipping `seq` already loaded. Loading first could miss a ball that arrives in between.

**Load:** find the oldest loop whose balls fall inside the window, load from that loop's `first_seq`, and apply everything to rebuild the state.

**For each published ball:**

| Received `seq` | Do |
|---|---|
| `last + 1` | Apply, check score, build message, add to window, broadcast |
| `<= last` | Already have it: ignore |
| `> last + 1` | Load the missing balls from Postgres, handle them in order, then this one |

**New loop:** when a ball's `loop_no` is new, load that loop's row from Postgres (teams, who bats first) and start a fresh `MatchState`.

**Self-check:** compare our `runs`/`wickets` with `checkScore`. If different: log an error and rebuild from Postgres. It should never happen; if it does, the log tells you.

Other message types on the channel (commentary, chat, leaderboard, summary, chat_deleted) are passed straight to `broadcast`. Commentary also updates the window, so replayed balls carry their AI line.

### 11.2 Window (`window.py`)

A `collections.deque(maxlen=REPLAY_WINDOW)` of entries `(seq, json_text)`. The JSON text is made **once** per ball, not once per fan. Methods: `add`, `after(seq)`, `latest_seq`, `oldest_seq`, `replace_commentary(seq, text)`. No `await` anywhere in this file.

### 11.3 Connecting (`routes.py`) [Spec]

`/ws?matchId=demo&since=812`

| `since` | Result |
|---|---|
| A number inside the window | Every ball after it, in order, then live |
| Missing | Live only |
| `0` or negative | The whole window, then live |
| Above our latest | Treated as our latest |
| Older than the window | The whole window, with `truncated: true` |
| Not a number, or match unknown | Connection refused |

### 11.4 One fan, one queue (`hub.py`)

```
on connect(since):
    queue = asyncio.Queue(maxsize=REPLAY_WINDOW + 500)
    queue.put_nowait(snapshot message)
    for text in window.after(since): queue.put_nowait(text)
    clients.add(queue)                       # NO await since the line "queue ="
    run sender: while True: send(await queue.get())

broadcast(text):
    for queue in clients:
        try: queue.put_nowait(text)
        except QueueFull: close that client  # it reconnects with since and loses nothing
```

**Why no lock is needed:** the event loop switches only at `await`. With none between filling the queue and joining `clients`, no ball can arrive in between: nothing missed, nothing repeated.

In the route, run the sender and a receiver (which detects the client closing) together. When either ends, cancel the other and remove the queue **in `finally`**, or dead clients pile up.

### 11.5 Messages (`messages.py`)

The **only** place message JSON is built, so REST and socket balls always match.

**Snapshot, always first**
```json
{ "type": "snapshot", "matchId": "demo", "loopNo": 57, "latestSeq": 826,
  "missed": 14, "truncated": false,
  "score": { "battingTeam": "CTC", "runs": 104, "wickets": 3, "overs": "12.3",
             "runRate": 8.32, "target": null, "requiredRate": null },
  "batters": [ ], "bowler": { }, "nextPrediction": { "innings": 1, "over": 14 } }
```
`missed` drives the "Catch me up" button. **[Agreed]** `truncated` here replaces the separate `resync` message we discussed.

**Ball**
```json
{
  "type": "ball", "seq": 812, "matchId": "demo", "loopNo": 57,
  "innings": 1, "over": 13, "ball": 3, "legal": true,
  "batter": { "id": 4, "name": "A. Rawat" },
  "nonStriker": { "id": 6, "name": "S. Bhatt" },
  "bowler": { "id": 19, "name": "K. Menon" },
  "runsBat": 4, "extras": 0, "extraType": null, "wicket": null,
  "shot": "drive", "zone": 3,
  "score": { "battingTeam": "CTC", "runs": 104, "wickets": 3, "overs": "12.3",
             "runRate": 8.32, "target": null, "requiredRate": null },
  "commentary": { "text": "Rawat drives through cover for four.", "source": "template", "voice": "calm" },
  "events": ["four"],
  "at": "2026-12-23T10:15:02.500Z"
}
```
- With a wicket: `"wicket": { "type": "caught", "playerOut": {…}, "fielder": {…} }`.
- `events` can include `four`, `six`, `wicket`, `fifty`, `hundred`, `over_end`, `innings_end`, `match_end`, `new_loop`. The frontend uses them for announcements and animations.

**Others**
```json
{ "type": "commentary", "seq": 812, "text": "...", "voice": "loud", "source": "ai" }
{ "type": "chat", "id": 991, "user": "Asha", "text": "What a shot", "at": "..." }
{ "type": "leaderboard", "loopNo": 57, "innings": 1, "over": 13, "runs": 8, "points": { "0-5": 3, "6-10": 10, "11+": 3 }, "top": [ { "rank": 1, "name": "Asha", "points": 33, "exact": 3 } ] }
{ "type": "innings_summary", "loopNo": 57, "innings": 1, "text": "...", "highlights": [ ] }
{ "type": "match_preview", "loopNo": 57, "text": "...", "players": [ ] }
{ "type": "status", "status": "paused" }
{ "type": "heartbeat", "latestSeq": 826 }
{ "type": "chat_deleted", "id": 991 }
```

`status` is sent when the match pauses (no ball for 6 seconds) and resumes. Each backend works this out itself and sends it to its own fans; it is not stored. This is the one shared message that doesn't go through Redis, because Redis may be what is down.

### 11.6 Client rules (frontend `lib/socket.ts`)

- No message for 10 seconds, heartbeats included: close and reconnect. The server sends a fan a `heartbeat` after 4 seconds with nothing else to send, so a paused match doesn't cause reconnects.
- A heartbeat never changes the highest `seq`. If its `latestSeq` is above ours, we missed something: reconnect with `since`.
- Wait before reconnecting: 1, 2, 4, 8, then at most 15 seconds, each × a random 0.5 to 1.5. Reset after a good connection.
- Remember the highest `seq`; ignore any ball at or below it.
- Reconnect immediately when the phone comes online or the tab becomes visible.
- Never let one message's error break the socket: catch per message.

### 11.7 Viewer count

Each backend writes `SET viewers:<backend id> <count> EX 10` every 3 seconds. The worker adds them up for "is anyone watching?".

**Only active fans count [Agreed 25 Dec].** The website sends `{ "type": "watching", "on": false }` through its socket when its tab is hidden or nobody has touched it for 10 minutes, and `true` when the fan is back. There is no answer. A new connection counts as active until it says otherwise. The page shows the same number.

### 11.8 Redis keys

| Key | Type | Purpose |
|---|---|---|
| `match:demo` | channel | Everything for fans, in order |
| `viewers:<backend id>` | string, 10 s expiry | Active fans per backend |
| `rl:chat:<uid>` | sorted set | Chat rate limit |

`bus.py` has an in-memory version with the same interface, used when `REDIS_URL` is empty.

---

## 12. Worker (`worker/`)

### 12.1 Job

Everything that follows a ball and may be slow: stats, prediction points, leaderboard, end of innings and match, commentary, summary, later push alerts. One worker process, so everything happens **in order**.

### 12.2 The loop (`loop.py`)

```
on start: cursor = worker_state.last_seq; state = rebuild from the loop containing cursor
forever:
    wait for a Redis "ball" message, or 3 seconds, whichever is first
    rows = balls where seq > cursor order by seq limit 200
    for ball in rows:
        state = apply_ball(state, ball)
        run jobs for this ball (12.3)
        cursor = ball.seq; save worker_state.last_seq = cursor
    watchdog.beat()
```

Redis is only the **wake-up signal**. Postgres is the source. A missed Redis message only means waiting up to 3 seconds.

### 12.3 Jobs per ball, in this order

| # | Job | Where | Notes |
|---|---|---|---|
| 1 | Stats | `stats.py` | Write **actual values** with the `last_seq < seq` guard |
| 2 | Points, if an over ended | `scoring.py` | Section 15.4. Then publish the top 10 |
| 3 | Innings end | `finish.py` | Void unplayed overs; start the summary task |
| 4 | Match end | `finish.py` | In **one transaction**: save scorecard, result, winner, `last_seq`, `ended_at`, status |
| 5 | Commentary | `ai/commentary.py` | Background task. **Only for recent balls**: skip if `latest_seq - seq > 2`, so catching up after a crash doesn't spend AI money on old balls |
| 6 | Push, if a wicket | `push/service.py` | Later |

```python
# Right: repeating it changes nothing
await PlayerMatchStats.filter(loop_id=l, player_id=p, last_seq__lt=seq).update(runs=47, balls_faced=31, last_seq=seq)
# Wrong: repeating it adds again
await PlayerMatchStats.filter(...).update(runs=F("runs") + 4)
```

Create the stats rows when a player first appears (`get_or_create`). Write the cursor **after** the jobs. If the worker dies in between, the jobs repeat, which is safe because each is idempotent.

**Failures** (changed 23 Dec), in jobs 1 to 4:
- **The database is away:** don't move the cursor. Wait 1 second, load again, and do the same ball again. The next ball would not repair it: after a wicket, no later ball touches the batter who is out.
- **A bug in our code:** log it and continue with the next job. It would fail every time, and one bad ball must never stop the worker.

---

## 13. REST API

### 13.1 Rules for every endpoint

- JSON in camelCase. Times in UTC ISO 8601.
- Login: `Authorization: Bearer <Firebase ID token>`.
- CORS: any origin, no credentials. Safe because we use tokens, not cookies.
- **One error shape:**
  ```json
  { "error": { "code": "OVER_LOCKED", "message": "Over 13 has already started." } }
  ```
- **FastAPI trap:** invalid input returns **422** by default, but in our spec 422 means abuse. Override `RequestValidationError` to return **400** `INVALID_INPUT`.
- Every response has an `X-Request-Id` header, also written in logs.

| Status | Codes |
|---|---|
| 400 | `INVALID_INPUT` |
| 401 | `NOT_LOGGED_IN`, `WRONG_CREDENTIALS` |
| 403 | `ADMIN_ONLY`, `CHAT_BANNED` |
| 404 | `NOT_FOUND`, `MATCH_NOT_FOUND` |
| 409 | `EMAIL_TAKEN`, `ALREADY_PREDICTED`, `OVER_LOCKED`, `OVER_NOT_OPEN` |
| 422 | `ABUSIVE_CONTENT` |
| 429 | `TOO_FAST`, with `Retry-After` in seconds |
| 503 | `AI_UNAVAILABLE`, `AUTH_UNAVAILABLE`, `MATCH_PAUSED`, `SIMULATOR_UNAVAILABLE` |

### 13.2 Required endpoints [Spec]: names exactly as written

**`GET /api/health`** → `200 { "status": "ok" }`. Always, if the process is up.

**`POST /api/auth/signup`**
```json
// request
{ "email": "asha@example.com", "password": "secret123", "name": "Asha" }
// 201
{ "token": "eyJ...", "user": { "id": "uid", "email": "asha@example.com", "name": "Asha", "role": "fan" } }
```
Errors: 400 (bad email, password under 6, name not 2 to 40), 409 `EMAIL_TAKEN`, 422 abusive name, 503. **Any `role` in the body is ignored.**

**`POST /api/auth/login`** `{ email, password }` → 200, same shape. 401 `WRONG_CREDENTIALS`, with the **same message** whether email or password is wrong.

**`GET /api/matches`**
```json
{ "matches": [ { "id": "demo", "name": "Krikbuzz Gully League", "status": "live",
  "loopNo": 57, "teams": [ {"short": "CTC", "name": "Chai Tapri Chargers"}, {"short": "TT", "name": "Terrace Tigers"} ],
  "latestSeq": 826, "score": { } } ] }
```

**`GET /api/matches/:id/balls?since=<seq>`**
```json
{ "balls": [ /* same objects as socket "ball" messages, oldest first */ ],
  "latestSeq": 826, "truncated": false }
```
From the window; `commentary` holds the AI line if one exists, otherwise the template. `since` missing = 0. 404 for an unknown match.

**`POST /api/matches/:id/predictions`** (fan)
```json
// request
{ "innings": 1, "over": 14, "bucket": "6-10" }
// 201
{ "prediction": { "innings": 1, "over": 14, "bucket": "6-10", "status": "pending" } }
```
400 bad bucket or numbers. 401. 409 `ALREADY_PREDICTED`, `OVER_LOCKED` (started or past), `OVER_NOT_OPEN` (further ahead). 503 `MATCH_PAUSED`.

**`GET /api/matches/:id/leaderboard`**
```json
{ "loopNo": 57,
  "leaderboard": [ { "rank": 1, "userId": "uid", "name": "Asha", "points": 33, "exact": 3 } ],
  "me": { "rank": 12, "points": 13 },
  "lastWinner": { "name": "Ravi", "points": 61 } }
```
`me` only with a token. Top 50.

**`POST /api/matches/:id/chat`** (fan) `{ text }` → 201 `{ "message": { "id": 991, "user": "Asha", "text": "...", "at": "..." } }`. 400, 401, 403, 422, 429, 503.

**`POST /api/matches/:id/ask`** (fan) `{ question }` →
```json
{ "answer": "Rawat is the top scorer with 48 off 31 balls.",
  "sources": ["scorecard"], "asOfSeq": 826, "refused": false }
```
A refusal is still 200 with `refused: true`. 400 (empty or over 300 characters), 401, 503.

**`POST /api/matches/:id/simulate`** (admin), optional `{ "event": "wicket" }`
- Events: `dot`, `one`, `two`, `three`, `four`, `six`, `wicket`, `wide`, `noball`. No body: a normal random ball.
- 202 `{ "status": "accepted" }`. 401, 403 for fans, 503 if the simulator doesn't answer.
- No rate limit **[Agreed]**. The backend calls the simulator's control port.

**`WS /ws?matchId=<id>&since=<seq>`**: section 11.

### 13.3 Our extra endpoints

| Endpoint | Access | Returns |
|---|---|---|
| `GET /api/me` | Fan | `{ user }` |
| `GET /api/matches/:id` | All | Teams, score, batters, bowler, `latestSeq`, `historyFromSeq`, `nextPrediction`, `viewers`, `status` |
| `GET /api/matches/:id/scorecard?loop=` | All | Both innings: batting, bowling, extras, fall of wickets. Default current loop |
| `GET /api/matches/:id/graphs?innings=&loop=` | All | Below. Both innings if `innings` missing |
| `GET /api/matches/:id/summary?innings=&loop=` | All | Summary text and highlights |
| `GET /api/matches/:id/chat?before=&limit=` | All | `{ messages, nextBefore }`, newest first, limit 50 default, 100 max |
| `GET /api/matches/:id/predictions/me` | Fan | `{ loopNo, predictions }`: my predictions in this loop |
| `GET /api/matches/:id/history?before=&limit=` | All | `{ matches, nextBefore }`: finished loops, newest first, with result and both scores. `before` is a `loopNo`. The full card: `/scorecard?loop=` |
| `GET /api/season?season=` | All | Points table with NRR, top run scorers, top wicket takers. Default current |
| `GET /api/health/live` | All | Later: 503 if no ball for 30 seconds, for an uptime monitor |

**Graphs**
```json
{ "loopNo": 57, "innings": [ {
  "innings": 1, "team": "CTC",
  "manhattan": [ { "over": 1, "runs": 7, "wickets": 0 } ],
  "worm": [ { "over": 1, "total": 7 } ],
  "wagonWheel": [ { "batterId": 4, "zone": 3, "runs": 4 } ] } ] }
```

**Chat paging:** page by message ID, not page number. New messages would shift page numbers and cause repeats.

**Later features**

| Endpoint | Access |
|---|---|
| `POST /api/chat/:messageId/report` `{ reason }` | Fan |
| `GET /api/admin/reports?before=` | Admin |
| `DELETE /api/admin/chat/:messageId` | Admin: status `deleted`, publish `chat_deleted` |
| `POST`, `DELETE /api/admin/users/:id/chat-ban` | Admin |
| `GET /api/push/key`, `POST`, `DELETE /api/push/subscriptions` | Fan. Built 26 Dec |
| `GET /api/matches/:id/win-chance?loop=` | Our website. Built 26 Dec: a chance after each over, with a sentence why |
| `GET /api/players/:id` | Our website. Built 26 Dec: season, career, last matches, duels |
| `GET /api/matches/:id/predictions/crowd` | Fan, after their own guess. Built 26 Dec |

### 13.4 Internal endpoints

`POST /internal/balls`, `GET /internal/state`, `POST /internal/loops` on the backends; `POST /internal/bowl` on the simulator. All require `X-Internal-Key`. The public site returns 404 for `/internal/*` (Caddy and the Cloudflare Worker both block it).

---

## 14. Auth (`auth/`)

### 14.1 Signup

1. Validate: email format, password ≥ 6, name 2 to 40 after trimming.
2. Moderate the name (16.3). Abusive: 422.
3. `auth.create_user(email=…, password=…, display_name=…)` in a thread. `EmailAlreadyExistsError` → 409.
4. Sign in through Firebase REST to get a token:
   ```
   POST https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=<WEB_API_KEY>
   { "email": "...", "password": "...", "returnSecureToken": true }
   → { "idToken": "...", "refreshToken": "...", "expiresIn": "3600", "localId": "uid" }
   ```
5. Insert the `users` row. Return `{ token: idToken, user }`.

### 14.2 Login

Step 4. Firebase errors (`INVALID_LOGIN_CREDENTIALS`, `EMAIL_NOT_FOUND`, `INVALID_PASSWORD`) → 401. `TOO_MANY_ATTEMPTS_TRY_LATER` → 429. Network failure → 503. Make sure the `users` row exists.

### 14.3 Checking requests (`deps.py`)

| Dependency | Rule |
|---|---|
| `optional_user` | No header: guest. Bad token: 401 |
| `current_user` | Must have a valid token: 401 |
| `require_admin` | Token claims must contain `role: "admin"`: 403 |

`auth.verify_id_token(token)` runs in a thread. It caches Google's public keys, so it rarely uses the network. A valid token with no `users` row means signup happened directly through Firebase: create the row, and if the name fails moderation use "Fan" plus four digits.

### 14.4 On the website

- Sign up through **our** endpoint (so the name is checked), then `signInWithEmailAndPassword` with the Firebase web SDK.
- Before each request: `await auth.currentUser.getIdToken()`. The SDK refreshes it automatically. Don't store tokens in `localStorage` yourself.

**Sign in with Google [Agreed 23 Dec], as an extra.** Email and password stay, because the spec requires signup and login endpoints.
- Website only: a "Continue with Google" button, `signInWithPopup(auth, new GoogleAuthProvider())`. It gives the same kind of token, so every request after that is the same.
- Backend: no new endpoint. The first request with the token has no `users` row, and 14.3 creates it, with the name check.
- Firebase console: enable Google, and add our `workers.dev` address under Authentication → Settings → Authorized domains, or the popup is refused.
- **Trap:** we don't verify emails. If someone signs up with a password and later uses Google with the same address, Firebase removes the password. So the admin and the testers' accounts must not use an address somebody signs in to Google with.

### 14.5 Admin

`create_admin.py` reads `ADMIN_EMAIL` and `ADMIN_PASSWORD` from the environment, creates the user if needed (or, if the account exists, sets this password, because somebody else may have made it), and calls `auth.set_custom_user_claims(uid, {"role": "admin"})`. Run once per environment. **Never give admin because an email matches**: if that account didn't exist yet, anyone could register the email first.

### 14.6 Signup limit

Firebase lists **100 new accounts per hour per IP**, and all our signups come from one server. Not tested [Agreed 24 Dec]: the testers won't create that many accounts.

---

## 15. Predictions (`predictions/`)

### 15.1 Rules [Spec]

Predict the runs in the **next over only**: `0-5`, `6-10`, `11+`. Locked when that over starts. One per fan per over. Right bucket 10 points; neighbouring bucket 3; else 0. **Extras count** as runs in the over.

### 15.2 Which over is open

The simulator works this out with the `next_prediction` helper and sends it with each ball. Ingest saves it in `matches.next_innings` and `next_over`:

| After this ball | Open |
|---|---|
| Any ball of over N (N < 20), innings not over | Same innings, N + 1 |
| Any ball of over 20 of innings 1, or innings 1 just ended | Innings 2, over 1 |
| Any ball of over 20 of innings 2, or the match just ended | Nothing |
| First ball of a new loop | Innings 1, over 2 |

Over 1 of a loop can't be predicted, because it starts at once **[Agreed]**.

### 15.3 Placing a prediction (`service.place`)

```
async with in_transaction():
    match = select_for_update(matches, id)
    if (innings, over) == (next_innings, next_over): ok
    elif (innings, over) is before it: 409 OVER_LOCKED
    else: 409 OVER_NOT_OPEN
    try insert prediction
    except IntegrityError: 409 ALREADY_PREDICTED
```

Before the transaction: if this backend sees the match as paused, return 503 `MATCH_PAUSED`. A Postgres failure also returns 503.

Ingest locks **the same row** when saving a ball. So a prediction is either saved completely before the over's first ball, or it sees the over has started. This works on both backends because the lock is in Postgres.

**Don't** check "does a prediction exist?" and then insert: two requests at once would both pass. Insert and let the unique constraint decide.

### 15.4 Scoring (worker, `scoring.py`)

When an over ends, or an innings ends mid-over:

```python
BUCKETS = {"0-5": 0, "6-10": 1, "11+": 2}
def bucket(runs): return "0-5" if runs <= 5 else "6-10" if runs <= 10 else "11+"
def points(guess, actual):
    return [10, 3, 0][abs(BUCKETS[guess] - BUCKETS[actual])]
```

1. Runs in the over come from the worker's state (`over_runs`).
2. Update every `pending` prediction for (loop, innings, over): `points`, `status = scored`.
3. If the innings ended: predictions for later overs of that innings → `void`, 0 points.
4. Publish the top 10.

Touching only `pending` rows makes it safe to repeat.

### 15.5 Leaderboard

Current loop only **[Agreed]**. Order: points, then exact hits, then earliest last prediction **[Agreed]**.

```sql
SELECT user_id, SUM(points) AS points, COUNT(*) FILTER (WHERE points = 10) AS exact, MAX(created_at) AS last_at
FROM predictions WHERE loop_id = $1 AND status = 'scored'
GROUP BY user_id ORDER BY points DESC, exact DESC, last_at ASC LIMIT 50;
```

`lastWinner` is the top row of the previous loop, shown until the new loop has scores.

---

## 16. Chat (`chat/`)

### 16.1 Order of checks

```
logged in? → not banned? → 1 to 300 chars? → under limit? → clean? → save → publish
   401          403              400              429           422
```

Rate limit **before** moderation, so spam never costs AI calls. Blocked messages count towards the limit. Strip control characters before checking length.

### 16.2 Rate limit [Spec]: 5 in any 10 seconds

Sliding window, one sorted set per fan, as **one Lua script** so two messages at once can't both pass:

```lua
-- in Python: client.eval(SCRIPT, 1, "rl:chat:<uid>", now_ms, window_ms, limit, member)
redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
if redis.call('ZCARD', key) >= limit then
  local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')[2]
  return oldest + window - now        -- refused: ms to wait
end
redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, window)
return 0                              -- allowed
```

`member` must be unique (time plus a random suffix). `Retry-After` = ms ÷ 1000, rounded up. With Redis down: allow, and log. Without `REDIS_URL` (tests), the same logic in Python.

### 16.3 Moderation (`moderation.py`)

1. **Word list:** lowercase; undo tricks (`@`→a, `0`→o, `1`→i, `3`→e, `$`→s; collapse letters repeated 3+ times; remove spaces between single letters). Match **whole words** so innocent words containing a bad one pass. Hindi (`wordlist_hindi.txt`) is compared by sound, because it has no fixed spelling in English letters, and may contain phrases.
2. **OpenAI:** `client.moderations.create(model="omni-moderation-latest", input=text)`, 2 second timeout. Use `category_scores`:

   | Category | Block above [Agreed] |
   |---|---|
   | hate, hate/threatening, harassment/threatening, sexual/minors | 0.4 |
   | harassment, sexual, self-harm | 0.6 |
   | violence | 0.85, because "kill it" and "smash him" are cricket talk |

3. **Judge [Agreed 25 Dec]:** the text model answers OK or ABUSE, at the same time as 2, also within 2 seconds. It knows Hindi and Hinglish; OpenAI's moderation hardly does. One "no" from 1, 2 or 3 blocks.
4. **Both AIs fail or time out:** the word list decides; save `checked_by = "wordlist"` **[Agreed]**.

Returns `Verdict(allowed: bool, checked_by: str)`. Used for messages and names.

**Test set:** 127 messages in English, Hinglish and Hindi script, abusive and harmless, with cricket slang. Keep them in `tests/unit/moderation_cases.json` and run them as a test (marked so it only runs when an API key is present).

### 16.4 Display

React escapes text: keep chat as plain text and never use `dangerouslySetInnerHTML`.

### 16.5 Sending through the WebSocket [Agreed 24 Dec]

The website sends chat through its open socket. `POST /chat` stays: the contest's tests use it, and the website falls back to it when the socket is closed. Both call the same `service.send`, so the checks and the shared limit in Redis are the same.

```json
// fan → server. ref: a number the website picks, to recognise the answer
{ "type": "chat", "ref": 1, "token": "<Firebase ID token>", "text": "What a shot!" }
// server → only this fan
{ "type": "chat_sent", "ref": 1, "message": { "id": 991, "user": "Asha", "text": "...", "at": "..." } }
{ "type": "chat_error", "ref": 1, "status": 429, "code": "TOO_FAST", "message": "..." }
```

- The token comes with every message, never in the address: the socket is opened without a login, and tokens change every hour.
- Everyone else gets the message as before, through Redis.
- Order on the website: connect the socket first, then `GET /chat` for the last 50, and keep each `id` once. The other way round, a message written in between would be lost.
- POST only if the socket is surely closed. If it breaks after sending, the fan is asked to look: a second try could post the message twice.

---

## 17. AI (`ai/`)

**Model:** `gpt-6-luna` in settings (check the name on OpenAI's pricing page). About $0.10 per million input tokens, $0.50 per million output. **Budget $2.70; auto-recharge off.** In development, `AI_COMMENTARY=off`.

`client.py`: one shared `AsyncOpenAI` with a timeout; every call logs model, input and output tokens, and milliseconds. You'll need those for the Limits phase.

### 17.1 Commentary (worker)

**When:** recent balls only, someone watching, `AI_COMMENTARY=on`. Otherwise the template line stays.

**Voice [Agreed]:** **loud** for wickets, fours, sixes and milestones; **calm** for the rest.

**Facts sent** (more context added 25 Dec, Saarthak's idea)
```json
{ "ball": { "over": "12.3", "event": "FOUR", "shot": "drive", "region": "cover", "milestones": [] },
  "batter": { "name": "Arjun Rawat", "position": 1, "runs": 48, "balls": 31, "fours": 6, "sixes": 1, "strikeRate": 154.84 },
  "bowler": { "name": "Joseph Kurian", "overs": "2.3", "runs": 24, "wickets": 1, "economy": 9.6 },
  "match": { "battingTeam": "Chai Tapri Chargers", "innings": 1, "score": "104/3", "runRate": 8.32, "ballsLeft": 45 },
  "previousBalls": { "balls": ["0", "1", "4", "W", "0", "wd"], "runs": 6 } }
```
In a chase also `target`, `runsNeeded` and `requiredRate`; after a wicket `out`; after the last ball `result`. We do the sums, not the AI. **The price:** more facts mean more allowed numbers, so the number check catches a little less. The facts are collected in the job itself, before the task starts: the state changes with the next ball.

**Prompt:** in `ai/commentary.py`. First what happened, then what it means: the batter's innings, the bowler's figures, the last few balls, or the state of the match. Only the facts, no stock phrases. Two invented commentators **[Agreed 25 Dec]**:

| Voice | Name | Length | Style |
|---|---|---|---|
| calm | Professor Googly | One sentence, at most 25 words | Measured and analytical, dry humour |
| loud | Bunty Dhamaka | 2 or 3 short sentences, 30 to 50 words | Excited and dramatic, at most one exclamation mark |

The spec says "one line of AI commentary for every ball". We read that as one entry per ball, so a big moment may be longer. The polished website can show the name: the message carries the voice.

**Thinking off:** `reasoning_effort="none"`. With the default, 13 of 41 replies were empty, because hidden thinking used up the token limit. Measured without it, with the prompt of 25 Dec: about 540 tokens in, 50 out (half of the balls big moments), median 1.5 s.

**Website, with the polished one (not in the basic website):** the normal (template) line is shown at once, with a small tag next to it: "AI commentary coming…". When the AI line arrives, it replaces the normal line and the tag goes. If none comes within 5 seconds, the tag goes and the normal line stays. The browser doesn't know if the AI is switched on, so the tag only shows if one of the last ten lines came from the AI.

**After the reply:** trim; reject if empty, over 400 characters, or the number check (17.3) fails. Then save to `commentary` and publish a `commentary` message. Timeout 4 seconds **[Agreed 24 Dec, was 2]**: a line usually takes 1.5 s, the slowest took 4.3 s, and nobody waits, because the template line is already shown. On failure the template line stays.

**README must say:** AI lines are written only while someone is watching; otherwise a template built from the same ball data is used.

### 17.2 Ask the match (backend)

**The idea [Agreed 25 Dec, Saarthak's]:** a few broad tools that fetch real data. The AI decides what to fetch, compares, judges and explains; our code only guards the numbers. Rejected: 8 narrow tools with ready answers such as "the top scorer", because then the AI only repeats them.

```
state = frozen copy of this backend's MatchState      # one moment for the whole answer
messages = [system prompt, user question]
for round in 1..6:
    reply = client.ask(messages, tools)
    if reply asks for tools:
        for each call: run it, add its result to messages (and to results, if it isn't an error)
        continue
    if reply is empty or REFUSE: return refusal
    problem = nothing was looked up, or unknown_numbers(reply, results)
    if no problem: return answer
    if this was the retry: return refusal
    add the problem to messages, and loop
return refusal
```

**Tools (read-only)**, in `ai/tools.py`; their descriptions for the AI are in `ai/tool_list.py`

| Tool | Arguments | Returns |
|---|---|---|
| `get_current_match` | | Both scorecards, who is batting, balls and wickets left, runs needed |
| `get_past_match` | `match_no?` (default: the previous one) | Its scorecard, and the last 5 results |
| `get_season` | `season_no?` | Points table, top run scorers and wicket takers |
| `get_player` | `name` | Style, this match, this season's totals, the last 6 matches |
| `get_balls` | `innings`, `from_over?`, `to_over?`, `batter?`, `bowler?`, `match_no?` | The balls, their totals, and runs per over |
| `calculate` | `operation` (add, subtract, multiply, divide), `a`, `b` | The result, rounded to 2 places |

**Tool rules**
- `get_balls` returns totals, because the AI miscounts long lists and the number check can't always see that. Never later than the frozen ball.
- `calculate` only takes numbers from earlier tool results (and 2, 6, 100). Otherwise the AI could make up 500, add 0, and pass the number check. No `eval`.
- No ids, ball numbers (`seq`) or skill ratings in a result: they would let made-up numbers pass, and the skills are secret.
- Loose name matching (case, initials, surnames). Several matches: return up to 3. None: an error that lists the names.
- Bad arguments: `{"error": "..."}` as the result, so the AI can correct itself. An error proves nothing, so its numbers don't count.
- Never return users, emails or chat.

**System prompt:** in `ai/agent.py`. Think like an analyst, and give an opinion with its evidence. "Who will win?" gets a judgement, never a made-up percentage. No outside knowledge. Without a time, a question means the match that is on. If the data can't answer it: the one word REFUSE, which we turn into the refusal text. At most 3 short sentences.

**Refusal text:** "I can only answer from our match data, and it doesn't cover that."

`sources` in the response = the tools used, in plain words ("this match", "player stats").

**Limits from the start:** 6 rounds, 15 seconds total, 300 characters. Per-fan rate limits come in the Limits phase. Thinking is off: OpenAI's chat endpoint refuses `reasoning_effort` together with tools for this model.

**Measured 25 Dec**, 24 questions with the real AI: 1 to 8 seconds, usually 2 to 5. About 3,000 to 6,000 tokens in and 50 to 100 out, so well under a tenth of a cent per question.

### 17.3 Number check (`number_check.py`)

1. Find numbers in the answer: digits (`48`, `8.32`, `104/3` splits into 104 and 3) and number words (`four`, `six`, `fifty`, `hundred`, `hat-trick` = 3, `twice` = 2).
2. Collect every number in the tool results, including repeated arguments.
3. Compare with rounding to 2 decimal places.
4. Return the numbers not found.

**Numbers from the question don't count.** Otherwise "Confirm he scored 500" would pass.

**Its limit:** it can't catch a real number given to the wrong player. Clearly labelled tool results reduce that risk. Say so in the walkthrough.

### 17.4 Innings summary (worker)

1. Our code picks three highlights: **best over** (most runs), **top knock** (most runs, then fewest balls), **best spell** (most wickets, then fewest runs).
2. The LLM writes the summary and three captions:
   ```
   You are {name}, a cricket commentator. {style}
   Tell the story of the innings in 100 to 150 words [Agreed 25 Dec], then write one caption of at
   most 12 words for each highlight, in the order given.
   Use only the facts in the JSON. Do not add numbers, records or history.
   Reply as JSON: {"summary": "...", "captions": ["...", "...", "..."]}
   ```
3. Parse the JSON; number check; one more try on any failure. No template [Agreed 25 Dec]: then there is no summary. Only while somebody watches.
4. Save to `innings_summaries` (unique, so a repeat does nothing) and publish.

The exact prompt is in `ai/summary.py`. `highlights` also stores the animation data: runs per ball of the best over, zones of the top knock's scoring shots, the best spell's wickets.

### 17.5 Is this RAG?

In a sense: we fetch facts first, then generate. But we fetch with **functions over structured data**, not text similarity. TF-IDF or vector search finds text that looks similar; it can't add up runs, which is what cricket questions need.

---

## 18. Caching

| What | Where | Updated when |
|---|---|---|
| Last hour of balls, as ready JSON | Each backend's memory | Each ball; commentary replaces its line |
| Current match state | Each backend, worker, simulator | Each ball |
| Teams and players | Memory, every process | Startup |
| Top 10 leaderboard | Backend memory | `leaderboard` message |
| Website files | Cloudflare | Deploy; names contain a hash |
| `index.html` | Cloudflare, no cache | Deploy |
| Last scorecard | The browser's `localStorage` | Each connection and each over |
| Graphs of the live T20 | Backend memory, `cache.py` | Each ball (its number is in the key) |
| Season | Backend memory | After 5 seconds |
| Finished T20s: scorecard, graphs | Backend memory 1 hour, browser 1 day | Never change |

**One read for many [Agreed 26 Dec]:** when an over ends, all fans ask in the same moment. `remember()` saves the running task, so only the first one goes to Postgres.

**Not cached:** Ask answers (the match changes every 2.5 seconds). **Not in Redis:** the scorecard (each backend already builds it; a Redis copy would be slower and could disagree).

---

## 19. Frontend

### 19.1 Look: a floodlit ground at night [Built 25 Dec]

Almost black, with one living thing in the middle: the cricket ground, drawn in dots, under four floodlights. Every ball is played on it live, sixes land in the stands, and the shots of the innings stay as a wagon wheel. Above it the tin scoreboard: dark metal plates with white numerals that **flip**. Everything else is quiet glass around it. The feel comes from tryfarsight.space (Saarthak's reference): calm, precise, always slightly moving. Nothing is copied from it.

- **Colour only has meanings:** green a four, gold a six, red a wicket. Tokens in `src/index.css`.
- **One font:** Archivo, narrow for the scoreboard, wide for the name.
- **Motion:** no bouncing. The intro (2.6 s, big screens, once per tab, any key or click ends it) switches the lights on. Reduced motion turns it all off.
- **Dark only.** A night match has no light mode.

### 19.2 Routes

| Path | Page | Notes |
|---|---|---|
| `/`, `/match/demo` | Live | Main screen |
| `/match/demo/scorecard`, `/match/demo/graphs`, `/season` | The same page | The ground flies into the corner, the details open over the left and the middle |
| `/match/demo/fans` | Phone only | Guess, best guessers, chat. A big screen always has them on the right |
| `/match/demo/history/:loopNo` | Old match | From the season |
| `/player/:id` | Player | From every name |
| `/login`, `/signup` | Auth | |

Admin is part of the fans panel, for admins only; **the server still checks**.

### 19.3 Match screen [Rebuilt 26 Dec]

**Every place answers one question.** One menu, no tabs.

```
┌ Krikbuzz      Live | Scorecard | Graphs | Season      Log in ┐
│ ball by ball        TIN SCOREBOARD         ┌ Guess        ┐ │
│                     win chance             └──────────────┘ │
│ What just           ( THE GROUND )         ┌ best guessers┐ │
│ happened?           commentator, large     │ chat         │ │
│                     [ Ask the match ]      └──────────────┘ │
└──────────────────── What is happening? ──── What about me? ──┘
```

Phone: score, ground, commentator, guess, ball by ball; the menu at the bottom, Ask above it.

**TV decides when something appears, the calm look decides how:** words come out of the dark in front of the ground, without a box, and dissolve (`lib/broadcast.ts`, `features/Broadcast.tsx`).

| Moment | Shown | Seconds |
|---|---|---|
| Any ball | Nothing extra | |
| Over ends | Runs and how the win chance moved; every second over a partnership, batter against bowler, or key numbers | 6 to 7 |
| Wicket | Who, how, runs; then the next batter with the season so far | 10 |
| Fifty, hundred | The innings in numbers | 8 |
| Innings break | Target, and the story once the AI has written it | 20 |
| Match ends | Winner, player of the match, turning point, best guesser, next match | 20 |

The ground is `lib/ground.ts` (canvas, no library), and can be turned by dragging. Cameras flash in the stands, a ring of light runs at the end of an over, the camera leans in after a four, a six or a wicket. The batters' and the bowler's numbers are counted in the browser from the balls of the innings (`lib/stats.ts`), so not every ball costs a request.

### 19.4 State

| Where | Holds |
|---|---|
| `store/match.ts` (Zustand) | Snapshot, latest score, balls list, commentary per `seq`, chat list, top 10, status, `missed`, connection state |
| TanStack Query | Everything from REST, keyed like `["scorecard", loopNo, innings]` |
| Component state | Form inputs, open sheets |

**Store rules:** one function per message type; ignore balls already held; on `new_loop`, keep the previous loop's balls for the feed but start a new scorecard; components select **only the fields they need**, or every ball redraws the whole app.

### 19.5 Components

`Scoreboard`, `FlipDigit`, `BallChip` (0 to 6, W, Wd, Nb), `FeedItem`, `OverSeparator`, `ScorecardTable`, `Manhattan`, `Worm`, `WagonWheel`, `PredictPanel`, `Leaderboard`, `ChatList`, `ChatInput`, `AskSheet`, `HighlightStories`, `CatchUpBanner`, `ConnectionBar`, `StateView` (loading, empty, error), `Toast`.

### 19.6 States: every data view needs four

| State | Example |
|---|---|
| Loading | Grey blocks the size of the content, so nothing jumps |
| Empty | "No predictions yet. Over 14 is open." |
| Error | What failed, plus Try again |
| Connection | Thin bar "Reconnecting…" with the last score still showing; "Match paused" on `status` |

### 19.7 Predict

Shows "Over 14 · 6 balls" with three buttons. After choosing: "Locked in: 6-10". When over 14 starts, move to over 15 automatically. On `OVER_LOCKED`: "Over 14 just started. Try over 15." Logged-out: buttons open login.

### 19.8 Catch me up [Agreed]

On reconnect or return, the snapshot shows the live score immediately. If `missed > 0`, a banner offers "Catch me up · 14 balls". Tapping it shows "14 balls: 31 runs, 1 wicket" and plays the balls quickly (about 300 ms each). The fan can close it any time.

### 19.9 Graphs

- **Manhattan:** bars of runs per over, dots for wickets (Recharts).
- **Worm:** running totals, one line per innings (Recharts).
- **Wagon wheel:** SVG lines from the pitch to each zone; later.
- Each has a short text summary for screen readers.

### 19.10 Highlights

Written: `features/Story.tsx`. Four full-screen slides: first the AI's text, which waits for a tap, then three of 5 seconds each; tap to advance, hold to pause, Escape to close. A card in the feed opens it. Best over: bars rise ball by ball. Top knock: runs count up while the wagon wheel draws. Best spell: wickets drop in. CSS animations.

### 19.11 Accessibility (M7)

- Everything works by keyboard with a visible focus ring; tabs use proper tab roles.
- Real `<button>`s, labels on inputs, one `<h1>` per page.
- **Announce only wickets and end-of-over scores** in an `aria-live="polite"` region. Every ball would talk non-stop.
- Contrast at least 4.5:1. Never colour alone: "W" plus red.
- Reduced motion: no flips, still cards.
- Touch targets at least 44px.

### 19.12 PWA (bonus)

`vite-plugin-pwa` generates the manifest and service worker. Precache the app files; save the last scorecard response. The last scorecard is in `localStorage`, not in the service worker. Offline: show it with "Offline · score from 4:32 PM". Never cache `/ws` or show old data as live. Icons 192 and 512 px.

### 19.13 Voice Ask (bonus)

`window.SpeechRecognition || window.webkitSpeechRecognition`, language `en-IN`. Fills the question box; the fan reviews and sends. Hide the mic where unsupported.

### 19.14 Wicket push (bonus)

VAPID keys (`scripts/make_push_keys.py`); only the known push services are accepted as an address; `GET /api/push/key`; after a tap, `Notification.requestPermission()`, subscribe, `POST` the subscription. Alerts are for one T20 and end with it. The worker sends on wickets with `tag: "wicket"` so new alerts replace old ones. iPhone requires the app to be installed first.

---

## 20. Cloudflare Worker

Written and tried locally: `frontend/worker/index.ts` and `frontend/wrangler.jsonc`, with comments. It serves the website, passes `/api` and `/ws` on to our server, answers 404 for `/internal`, stops floods (1,000 requests a minute per address), and adds the secret `EDGE_KEY`, without which Caddy answers 403.

Free plan: 100,000 Worker requests a day; static files are free; a WebSocket counts once. **Test on 23 Dec:** sockets through the Worker, and the `workers.dev` address on Indian mobile networks.

---

## 21. Deployment

### 21.1 Settings (`.env.example`)

```bash
ROLE=all                         # api | simulator | worker | all
BACKEND_ID=local                 # unique per backend container
DATABASE_URL=postgres://user:pass@host:5432/postgres
DB_POOL_MAX=4
REDIS_URL=redis://127.0.0.1:6379/0   # redis://redis:6379/0 on the VM; hosted URL on Render. Empty = in-memory bus (tests)
INTERNAL_KEY=change-me               # shared secret for /internal
INGEST_URL=http://127.0.0.1:8000     # simulator → ingest (Caddy :8081 in production)
SIMULATOR_CONTROL_URL=http://127.0.0.1:8100
FIREBASE_CREDENTIALS_JSON=           # whole service-account JSON on one line
FIREBASE_WEB_API_KEY=
OPENAI_API_KEY=
OPENAI_MODEL=gpt-6-luna
AI_COMMENTARY=off
BALL_INTERVAL_SECONDS=2.5
REPLAY_WINDOW=1500
ADMIN_EMAIL=
ADMIN_PASSWORD=
VAPID_PUBLIC_KEY=
VAPID_PRIVATE_KEY=
LOG_LEVEL=INFO
```

### 21.2 Dockerfile (one image)

Written and tested: `backend/Dockerfile`, with comments. Runs `python -m app.run` directly with `STOPSIGNAL SIGINT`, because a worker that gets SIGTERM as process 1 ignores it and is killed after 10 seconds. Runs as a user without root rights.

### 21.3 `docker-compose.yml` (production)

Written and tested: `docker-compose.yml`, with comments. Caddy, two backends, one simulator, one worker, Redis. Only Caddy's 80 and 443 are published. Redis has no persistence because nothing in it needs to survive. Logs are limited to 3 files of 10 MB per container. `SITE_ADDRESS` and `APP_IMAGE` come from `.env`.

### 21.4 `Caddyfile`

Written and tested: `Caddyfile`, with comments. Caddy gets the HTTPS certificate for `SITE_ADDRESS` automatically. Port 8081 is reachable only inside Docker. Connecting to a backend times out after 0.2 s: with 1 s, a crash of backend 1 made a ball 3.75 s late; with 0.2 s the worst of 6 crashes was 2.80 s.

**Known limit:** a backend that hangs without crashing causes one gap of about 6.5 s, and nothing restarts it.

### 21.5 AWS VM

1. EC2 → Launch instance: **t3.small**, Ubuntu LTS, Mumbai, 8 GB gp3, a new key pair.
2. Credit specification: **standard** (no surprise charges).
3. Security group: 22 from **your IP only**; 80 and 443 from anywhere.
4. Elastic IP is optional; a plain public IP changes on stop/start, so **don't stop the VM**, or use an Elastic IP.
5. Point the DuckDNS name at the public IP.
6. Install Docker and the compose plugin. Copy `docker-compose.yml`, `Caddyfile` and `.env` to the VM (`scp`). `chmod 600 .env`.
7. First time only: `docker compose run --rm backend1 tortoise -c app.db.TORTOISE_ORM migrate`, then `docker compose run --rm backend1 python -m scripts.seed`. Then `docker compose up -d` and `docker compose logs -f`.
8. Root account MFA; a billing alert; check credit weekly.

### 21.6 CI/CD (`.github/workflows/ci.yml`)

On every push: Ruff, pytest (unit and contract with Postgres and Redis service containers), TypeScript check, frontend build. On `main`: build and push the image to GitHub Container Registry. **Deploy is manual [Agreed]:**

```bash
ssh ubuntu@<vm>
docker compose pull && docker compose up -d
docker compose run --rm backend1 tortoise -c app.db.TORTOISE_ORM migrate   # when there are migrations, before code that needs them
```

Website: `cd frontend && npm run build && npx wrangler deploy`.

### 21.7 Render fallback

Use if AWS isn't live by the night of **23 Dec**. One web service from the same image, `ROLE=all`, with `REDIS_URL` pointing at a free **Redis Cloud** database, so the chat limit works there too. Stop the AWS containers first if they still run: two simulators must never feed the same match. Paid ($7/month) stays awake; the free plan sleeps after 15 minutes without incoming traffic and has 0.1 CPU. Change `BACKEND_URL` in Cloudflare; **the submitted link doesn't change**.

### 21.8 Running it day to day

| Task | How |
|---|---|
| Logs | `docker compose logs -f --tail 100 backend1` |
| Restart one piece | `docker compose restart worker` |
| Is the match moving? | `curl https://<link>/api/matches` twice, compare `latestSeq` |
| Database size | Query in 7.5 |
| AI spend | OpenAI usage page; token logs |

---

## 22. Testing

### 22.1 Unit tests (no network)

| File | Must cover |
|---|---|
| `test_rules.py` | Every row of 8.3; single off ball 6 keeps strike; wide doesn't count; run out isn't the bowler's; all out; target reached mid-over; tie |
| `test_numbers.py` | 75 balls → `12.3`; run rate from balls; zero balls |
| `test_match.py` | 1,000 seeded matches: bowler limits hold; team runs = batters + extras; wickets ≤ 10; legal balls ≤ 120 |
| `test_restore.py` | Play 500 balls; rebuild from the balls; states equal |
| `test_selection.py` | Bowler trap never triggers |
| `test_fixtures.py` | Seasons, order, NRR |
| `test_predictions.py` | 10, 3, 0; buckets at 5/6 and 10/11; shortened over; void; next-over table in 15.2 |
| `test_window.py` | `since` middle, end, 0, too old, too high |
| `test_number_check.py` | Digits, words, `104/3`, decimals, numbers only in the question |
| `test_moderation.py` | Word list tricks; the 40 cases (with API key) |

### 22.2 Contract tests (against a running app, local Postgres and Redis)

Each required endpoint: success shape; no token; wrong role; bad input. Plus: 6th fast chat message → 429; same prediction twice → 409; fan calling `/simulate` → 403; `/internal/balls` without the key → 401 or 404; the same ingest ball twice → one row.

### 22.3 Load test (`tests/load/fifty_clients.py`): on the live link

1. Open 50 sockets; run 5 minutes.
2. For each ball, record arrival time on every client; compare with `at` and with each other. **Every arrival under 1 second.**
3. Each client sees `seq` rise by exactly 1.
4. Disconnect 10 clients for 30 seconds; reconnect with `since`; check none missing or repeated.
5. All 50 with `since=0` at once (about 72,000 messages). If the VM struggles, lower `REPLAY_WINDOW`.

### 22.4 Break it on purpose

| Action | Expect |
|---|---|
| `docker compose stop backend1` | Fans move to Backend 2; balls continue |
| `docker compose kill simulator` | Pause of a few seconds; continues with the next `seq` |
| `docker compose kill worker` | Template lines; on restart, stats and points catch up |
| `docker compose stop redis` for 20 s | Pause; then every missed ball arrives in order |
| Wrong `OPENAI_API_KEY` | Balls and templates continue; Ask returns 503 |

---

## 23. Logging and monitoring

- **JSON logs**, one line per event, with `role`, `backend_id`, `request_id`, and `seq` where relevant.
- Log: each ingest (`seq`, ms), gaps filled, clients connected and disconnected (count only), slow sends, AI calls (tokens, ms, outcome), moderation decisions (no message text), errors with stack traces.
- **Never log:** tokens, passwords, emails, chat text, API keys.
- Later: `/api/health/live` plus a free uptime monitor emailing you **[Agreed: if time allows]**.

---

## 24. Security checklist

- [ ] Roles checked on the server for every admin action
- [ ] Signup ignores any `role` field
- [ ] Admin created by script. Its login is public on purpose, in the README (the spec asks for test logins)
- [ ] `/internal/*` blocked publicly and protected by `INTERNAL_KEY`
- [ ] Redis and backend ports not published
- [ ] SSH only from your IP; key login only
- [ ] No secrets in code, logs, commits or history
- [ ] Emails never returned except to their owner
- [ ] Chat rendered as plain text
- [ ] Ask tools read-only; no raw SQL from model output; no `eval`
- [ ] Inputs validated and length-limited everywhere
- [ ] Login errors don't reveal whether an email exists

---

## 25. Roadmap

**How to follow it**
- Go top to bottom; each step uses the ones before it. Tick the box when its "Done when" is true.
- **Who:** S = Saarthak writes, Claude guides and reviews. C = Claude writes after approval. B = both.
- **Read** = PRD sections to read just before that step.
- After every step: run the tests, update `HANDBOOK.md`, commit. The spec wants commits spread across the days.
- At 5 to 8 hours a day the core fits; extras are tight. If a day overflows, move the unfinished steps to the top of the next day, and cut in the order given in section 1.

**New order [Agreed 23 Dec].** It replaces the order of the days below. The step numbers stay the same:

1. **Rest of the backend:** 3.1 to 3.6
2. **AI:** 5.1 commentary, 5.2 Ask, 5.3 innings summary (the backend parts; their screens come with the website)
3. **Basic website:** 4.1 to 4.5
4. **Put it online:** 2.8, 3.7, 4.7, with Supabase (1.7)
5. **Polish website and backend:** 4.6, 5.4 graphs, 5.5 PWA, 6.1 limits
6. **Finish:** 6.2, 5.6 and 6.4 docs, 6.5 submit
7. **Anything extra, if there is time:** 6.3

**Limit:** online by the night of 25 Dec, even if the website is still ugly, because AWS is new to us and points only count on the live link.

**Plan for the last days [Agreed 25 Dec, at night].** Where it differs, it wins:

1. **Deploy** (25 Dec, first thing): 1.7, 2.8, 3.7, 4.7. A limit on Ask before the link is public
2. **Finish backend and AI:** 5.3 innings summary, AI limits (6.1), Hindi abuse in the chat (below), player quirks in the commentary
3. **Polish the backend:** every endpoint exactly as in the spec, called in Postman on the live link (28.3)
4. **Polish the website:** the list below
5. **New features** (26 and 27 Dec): 5.5 PWA, then the rest of 6.3. No new features after 4 PM on 27 Dec, submit by 8 PM

**Saarthak's list after seeing the new website (25 Dec)**

| What | Notes |
|---|---|
| ☑ Result of your guess, as soon as the over ends | A clear moment, such as "Over 12: 8 runs. You said 6-10: +10". The worker already scores the guess and sends `leaderboard`; then the website asks for `predictions/me` again. Perhaps the over's total has to be added there |
| ☑ Chat lets Hindi abuse through | Seen: a common three-word Hindi insult. The word list only has longer forms, and OpenAI's moderation gives it 0.02, while the same in English gets 0.89. So: more words, and try the text model as a second judge for what isn't English. Test with `moderation_cases.json` |
| Google sign-in | 14.4. Needs the Firebase web settings |
| Chat design | Better than a plain list |
| The ground takes too much of the screen | Rethink the balance between the ground, the numbers and the graphs |
| Settings | None yet. For example: intro, motion, the AI's lines, sound |
| ☑ More kinds of graphs, from a list: click one to see it | Runs per over, total, run rate, wagon wheel, partnerships |

### Tue 22 Dec: the cricket engine

| ☐ | Step | Who | Read | Done when |
|---|---|---|---|---|
| ☑ 1.1 | Folders, `.env.example`, `docker-compose.dev.yml`; start Postgres and Redis in WSL | C | 5, 6.3, 21.1 | Windows reaches both at `127.0.0.1` |
| ☑ 1.2 | `engine/types.py` | S | 8.1 | It imports; Ruff is clean |
| ☐ 1.3 | `engine/rules.py`: `apply_ball`, `events_for`; `test_rules.py`, `test_numbers.py` | S | 8.2, 8.3, 8.9 | Every row of 8.3 has a passing test |
| ☑ 1.4 | `odds.py`, `selection.py`, `bowl.py`; `seed_data.json` (C) for real players to test with | S | 7.7, 8.4 to 8.6 | A script plays one full match |
| ☑ 1.5 | `fixtures.py`, `scorecard.py` | S | 8.7, 8.8 | The script prints a believable scorecard |
| ☐ 1.6 | 1,000-match test and tuning script | B | 8.4, 22.1 | No rule breaks; innings average 140 to 175 |
| ☑ 1.7 | Supabase project; `config.py`, `db.py` (C); `models.py` (S); first migration; `seed.py` (C) | B | 7 | Tables and players exist locally and on Supabase |

**If today runs out:** 1.7 moves to tomorrow morning. 1.2 and 1.3 must be finished today.

### Wed 23 Dec: live and deployed

| ☐ | Step | Who | Read | Done when |
|---|---|---|---|---|
| ☑ 2.1 | `main.py`, `errors.py`, `logging.py`, `GET /api/health` | B | 13.1, 23 | Health returns 200; bad input returns 400, not 422 |
| ☑ 2.2 | `bus.py`, then ingest | S | 10, 11.8 | The same ball sent twice makes one row |
| ☑ 2.3 | Template lines (C), `messages.py`, `window.py`, `state.py`, `listener.py`, `hub.py`, `/ws` | S | 8.10, 11 | A test client gets balls, and gets missed ones after reconnecting |
| ☑ 2.4 | Simulator loop, client, `watchdog.py` | S | 9 | Kill and restart it: the match continues |
| ☑ 2.5 | Worker loop with stats only; `run.py` roles | S | 12 | Stats rows update; `ROLE=all` runs everything |
| ☑ 2.6 | `GET /matches`, `/balls`; first contract tests | B | 13.2, 22.2 | Contract tests pass |
| ☑ 2.7 | Dockerfile, `docker-compose.yml`, Caddyfile, `ci.yml` | C | 21.2 to 21.6 | GitHub builds the image; two backends run locally |
| ☐ 2.8 | **AWS, half a day maximum:** VM, DuckDNS, Caddy, Cloudflare Worker with a simple test page | B | 20, 21.5 | Balls reach your phone through the `workers.dev` link, on mobile data too |

**Not live by tonight? Move to Render (21.7), with Redis Cloud for Redis.**

### Thu 24 Dec: fans, chat and all APIs

| ☐ | Step | Who | Read | Done when |
|---|---|---|---|---|
| ☑ 3.1 | Firebase project (and one for dev); `moderation.py`, needed for names at signup | S | 6.1, 16.3 | Clean and abusive examples get the right verdict |
| ☑ 3.2 | Signup, login, `deps.py`, `create_admin.py` | S | 14 | Fan and admin tokens work |
| ☑ 3.3 | Predictions: place, scoring in worker, leaderboard; `finish.py` (end of innings and match) | S | 12.3, 15 | Points appear after each over; a finished T20 has its result and scorecard saved |
| ☑ 3.4 | Chat: rate limit, send, history | S | 16 | 6th message gets 429; abuse gets 422 |
| ☑ 3.5 | `/simulate` with the control port | S | 9.3, 9.5 | Admin forces a wicket; a fan gets 403 |
| ☑ 3.6 | Read endpoints: match, scorecard, graphs, history, season | B | 13.3 | Contract tests pass |
| ☐ 3.7 | Deploy; load test on the live link; measure database size | B | 7.5, 22.3 | 50 clients, all under 1 s; size noted |

### Fri 25 Dec: the app

| ☐ | Step | Who | Read | Done when |
|---|---|---|---|---|
| ☑ 4.1 | Tailwind, Vite proxy, routes, colours and fonts | C | 6.3, 19.1, 19.2 | Empty pages open on a phone |
| ☑ 4.2 | `types.ts`, `socket.ts`, `api.ts`, store | S | 11.6, 19.4 | Balls arrive in the store; reconnect works |
| ☑ 4.3 | Scoreboard with flips, live feed, scorecard | B | 19.3, 19.5 | Live match on screen |
| ☑ 4.4 | Login, signup, Predict tab, leaderboard | B | 14.4, 19.7 | A fan can predict and see points |
| ☑ 4.5 | Chat tab; Home page | B | 16.4, 19.2 | Two phones can chat |
| ☐ 4.6 | Loading, empty, error, connection states; accessibility | B | 19.6, 19.11 | Keyboard-only use works |
| ☐ 4.7 | Deploy | B | 21.6 | It all works on the live link |

### Sat 26 Dec: AI and polish

| ☐ | Step | Who | Read | Done when |
|---|---|---|---|---|
| ☑ 5.1 | `ai/client.py` (C), `number_check.py`, commentary in the worker | S | 17.1, 17.3 | AI lines appear while someone watches |
| ☑ 5.2 | Ask: tools, agent (AskSheet comes with the polished website) | S | 17.2 | Top scorer is answered; nonsense is refused |
| ☑ 5.3 | Innings summary and highlight cards | B | 17.4, 19.10 | They appear when an innings ends |
| ☑ 5.4 | Manhattan and worm graphs | B | 19.9 | Both show live data |
| ☑ 5.5 | PWA with offline scorecard | C | 19.12 | It works offline after one visit |
| ☐ 5.6 | Deploy; README and ARCHITECTURE first drafts | B | 26.1, 26.2 | **Every mandatory item works on the live link** |

### Sun 27 Dec: finish

| ☐ | Step | Who | Read | Done when |
|---|---|---|---|---|
| ☐ 6.1 | Limits phase, mainly AI spending. **Don't skip it** | S | 27.1 | One open tab can't use up the budget |
| ☐ 6.2 | Break it on purpose; load test again | B | 22.3, 22.4 | Everything recovers |
| ☐ 6.3 | Bonuses, only if the core is solid: voice Ask, Catch me up, wagon wheel, reports and admin, push | B | 19.8, 19.13, 19.14 | Each works live, or is left out |
| ☐ 6.4 | **Stop adding features at 4 PM.** Finish the docs; security checklist | B | 24, 26 | Checklists ticked |
| ☐ 6.5 | Submit by about 8 PM | S | 26.3 | Submitted |

---

## 26. Docs and submission

### 26.1 README.md outline

1. What it is, the live link, a screenshot
2. Test logins: one fan, one admin
3. Feature status table: M1 to M7, G1, G2, bonuses, with ✅ or notes
4. Setup: requirements, `.env.example`, dev compose, run commands, tests
5. How AI is used and limited: commentary only while watched, template otherwise; Ask's guardrails; the budget
6. Replay window: one hour in memory, everything in Postgres
7. **AI usage log:** which tools you used, for what, and what you wrote yourself. Keep it as you go
8. Known limitations

### 26.2 ARCHITECTURE.md outline

1. Diagram (system and life of a ball)
2. Components and roles
3. Data model (ER diagram, key tables)
4. Realtime: replay, gap filling, one queue per fan
5. Failure behaviour table
6. Trade-offs (section 2)
7. Scaling to 100,000 fans

### 26.3 Submission checklist

- [ ] Public repo, created after 21 Dec, commits across the days
- [ ] No secrets in repo or history
- [ ] Live link works in an incognito window, on phone and desktop
- [ ] README and ARCHITECTURE as above
- [ ] Required endpoint names exactly as in the spec
- [ ] AWS credit and OpenAI balance checked
- [ ] "What you built, in 3 lines", up to 600 characters

---

## 27. Limits phase, risks, walkthrough

### 27.1 Limits phase [Agreed: after most code works]

| Limit | Suggested |
|---|---|
| AI per day **[Agreed 25 Dec, built]** | Money left (from about $2.50) divided by the days until 12 January, so about $0.14 a day. `ai/budget.py` counts the tokens |
| Commentary and summaries | 70% of the day. Ask and the chat judge may use all of it |
| Ask per fan | 5 a minute |
| Login attempts per IP | To decide |
| Sockets per IP | To decide; their test opens 50, maybe from one IP |

**Why:** one forgotten open tab could spend the whole $2.70 in about 36 hours, before judging. **Built from the start, not here:** chat's 5 per 10 seconds **[Spec]** and the agent's 4 rounds.

### 27.2 Risks

| Risk | Plan |
|---|---|
| AWS setup drags | Render on the night of 23 Dec |
| Firebase signup limit hits tests | Accepted, not tested (14.6) |
| Credit or AI budget runs out before 31 Jan | Weekly check; templates keep working |
| DuckDNS outage | Point `BACKEND_URL` at Render |
| `since=0` × 50 overloads the VM | Lower `REPLAY_WINDOW` |
| Database nears 500 MB | Measure early; archive old loops by hand |
| `workers.dev` blocked on some network | Test early; a cheap domain as backup |

### 27.3 Walkthrough answers

**How does a reconnecting fan get missed balls?**
The app sends its last `seq`. The backend fills that fan's own queue with every later ball from its in-memory window, then adds the queue to the live list with no `await` in between, so nothing slips through. If Redis dropped a message, the `seq` gap shows it and we load the missing balls from Postgres, which is our ordered log.

**How do you stop the AI from inventing stats?**
Commentary gets only that ball's facts and has a template as backup. Ask uses read-only tools over our data, frozen at one moment; arithmetic is done by code. Every number in an answer must appear in a tool result, or we retry once and then refuse. Its known limit is a real number attached to the wrong player.

**What breaks first at 100,000 fans?**
Sending, not the database. 40,000 sends a second, about 20 MB/s, while Postgres still saves one ball every 2.5 seconds. We'd add socket servers behind Redis, make reconnects random, and serve snapshots from a CDN. Then reconnect storms. Sharding wouldn't help.

**Why a separate simulator and worker?**
Each fails alone. A backend crash doesn't stop the match; slow AI never delays a ball; the worker resumes from its cursor. On one machine Docker restarts them; across machines I'd add leader election.

### 27.4 Worth reading

| Read | Before |
|---|---|
| MCC Laws: wides and no-balls | `rules.py` |
| Python docs: "Coroutines and Tasks", "Developing with asyncio" | `hub.py` |
| *Use The Index, Luke*, first chapters | `models.py` |
| Tortoise docs: models, transactions, `select_for_update` | `models.py` |
| Redis docs: Pub/Sub, Lua scripting | `bus.py`, `rate_limit.py` |
| FastAPI docs: WebSockets, dependencies, lifespan | `routes.py`, `deps.py` |
| OpenAI: "Function calling" guide, Moderation guide | `agent.py`, `moderation.py` |
| MDN: "Progressive web apps", Web Push | PWA, push |
| Cloudflare: Workers static assets, WebSockets | `worker/index.ts` |

---

## 28. Open items

### 28.1 Details filled in while writing: accepted 22 Dec

1. Wickets only on legal balls; wide always 1 run; run out 0 or 1 run.
2. All odds adjustment numbers, wicket split, shot-to-zone table.
3. `truncated` in the snapshot replaces `resync`; new `status` message.
4. Leaderboard ties: exact hits, then earliest last prediction.
5. Templates rebuilt, never stored; every ball carries its template line.
6. `/simulate` returns 202 with nine events.
7. Internal endpoint names and ports (8081, 8100), `INTERNAL_KEY`, `ROLE`.
8. Worker cursor table `worker_state`; commentary only for the latest 2 balls.
9. Simulator's `checkScore` self-check.
10. Moderation thresholds per category.
11. Match name "Krikbuzz Gully League", team short names, 6 bowlers per team.
12. Local Postgres and Redis for development; a separate Firebase dev project.
13. `rng_seed` per loop.

**Second review, also agreed 22 Dec:** hosted Redis only with the Render fallback; admin balls are queued (their timing changed on 23 Dec, see 9.3); apply before send; the simulator sends the next open over; paused is worked out, not stored; 4 database connections per process; Dockerfile copies `migrations/`; `apply_ball` works in place and opens innings 2; `events_for`; ingest sets the ball's time; no-ball odds; run out 50/50; no chat history while Postgres is down.

### 28.2 Not yet proven: test early

| Item | When |
|---|---|
| WebSockets through the Cloudflare Worker | 23 Dec |
| `workers.dev` on Indian mobile networks | 23 Dec |
| DuckDNS name with Caddy's certificate | 23 Dec |
| Caddy `lb_policy first` with health checks on 8081 | 23 Dec |
| Exact AWS price; credit covers everything | At launch |
| Firebase signup limit via Admin SDK | Not checked, accepted (14.6) |
| OpenAI requests per minute on your account | 24 Dec |
| Current Tortoise migration tool | Done 22 Dec: built into Tortoise 1.2 |
| `balls` table real size | 24 Dec |
| Moderation quality on Hinglish | 25 Dec |
| Contest rules page: anything about hosting | Done 22 Dec: nothing new |
| Redis Cloud free plan: region, monthly traffic (about 5 GB), 100 operations a second | Only if we move to Render |
| Supabase session pooler's Pool Size | When creating it |

### 28.3 Remember while polishing: the spec's endpoints, exactly [Added 24 Dec]

The judges will most likely call the REST endpoints directly, with Postman or a script, and not only through our website. So these must match the spec letter for letter: method, path, field names and status codes. Details: 13.2.

| Endpoint | Who | Built |
|---|---|---|
| `GET /api/health` | All | Yes |
| `POST /api/auth/signup` | All | Yes |
| `POST /api/auth/login` | All | Yes |
| `GET /api/matches` | All | Yes |
| `GET /api/matches/:id/balls?since=<seq>` | All | Yes |
| `POST /api/matches/:id/predictions` | Fan | Yes |
| `GET /api/matches/:id/leaderboard` | All | Yes |
| `POST /api/matches/:id/chat` | Fan | Yes. Keep it, although our website sends through the WebSocket |
| `POST /api/matches/:id/ask` | Fan | Yes |
| `POST /api/matches/:id/simulate` | Admin | Yes |
| `WS /ws?matchId=<id>&since=<seq>` | All | Yes |

**Only these are open [Agreed 25 Dec].** The Cloudflare Worker answers 404 to outsiders for everything else, and recognises our own website by the header `Sec-Fetch-Site`. A script can fake it: a fence, not a lock.

Before submitting, on the **live link** (through Cloudflare, not only on the laptop):

- [ ] Compare this table with the spec page once more
- [ ] Call each one in Postman: a good request, no token, a wrong role, bad input
- [ ] Never rename or remove one of these while polishing
- [ ] README: list them, with the test logins and how to send the token (`Authorization: Bearer <token>`)
