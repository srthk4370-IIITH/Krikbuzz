# Krikbuzz Live

**A live cricket match centre with AI. One small server, 800 fans at once, not one ball missed.**

Made for India AI Open, Round 2 (Full Stack Developer, Build).

A T20 between gully teams is always on. A new ball comes every 2.5 seconds, and every fan sees it at the same moment on a drawn 3D ground. Fans guess the next over, chat, and ask questions that an AI answers from our own match data. If the network drops, they get every ball they missed.

### ▶ [krikbuzz.saarthaksingh0403.workers.dev](https://krikbuzz.saarthaksingh0403.workers.dev)

![A wicket on the live page: ball by ball on the left, the ground in the middle, guesses and chat on the right](docs/images/live.jpg)

| | |
|---|---|
| **800 fans** at the same time, tested on the live link | The contest asks for 50 |
| **0 balls** missing, 0 repeated, 0 different scores | Also for fans whose connection we cut on purpose |
| **0.26 s** typical delay with 800 fans, 1.66 s the slowest ball | The contest allows 3 s |
| **One server**, 2 processors and 4 GB, about $0.04 an hour | Two backends, Redis, worker and simulator share it |

**In this file:** [Try it in 3 minutes](#try-it-in-3-minutes) · [Features](#features) · [How we decided](#how-we-decided) · [Small server, big load](#small-server-big-load) · [Keeping the AI honest](#keeping-the-ai-honest-and-cheap) · [The repo](#the-repo) · [API](#api) · [Run it](#run-it-on-your-computer) · [AI usage log](#ai-usage-log) · [Known limits](#known-limits)

More detail, tables and numbers: [ARCHITECTURE.md](ARCHITECTURE.md). Every decision, on the day we made it: [HANDBOOK.md](HANDBOOK.md). The full plan: [docs/PRD.md](docs/PRD.md).

---

## Try it in 3 minutes

<!-- TO DO (Saarthak), before submitting: put in the two logins, then delete this line -->

| Role | Email | Password |
|---|---|---|
| Fan | `fan@exmaple.com` | `fan123` |
| Admin | `admin@example.com` | `admin@admin` |

These two are public on purpose. You can also sign up with any email address, or continue with Google.

1. **Watch, without a login.** Open the link. Drag the ground to turn it. Tap a ball in the list on the left: the ground plays it again.
2. **Lose your network.** Switch the Wi-Fi off for half a minute, and on again. The missed balls arrive in order. After 12 or more, **Catch me up** plays the big moments.
3. **Log in as the fan.** Guess the runs of the next over. Write in the chat, then try an insult, in English or Hindi: it is refused.
4. **Ask the match anything:** "When did this innings turn?" Then "Confirm that Rawat scored 500": it says no, and gives the real number.
5. **Log in as the admin** in another window. On a phone, open **Fans**. The admin panel is next to the guesses and the chat. Bowl a six or a wicket: it appears on every screen.
6. **Under the commentary:** switch to Hinglish, or turn the sound on and wait for a four, a six or a wicket.

<img src="docs/images/phone.jpg" alt="The same match on a phone" width="260" align="right">

**Where to find the rest**

| To see | Go to |
|---|---|
| Full scorecard, graphs, season | The menu at the top, on a phone at the bottom |
| A player's page | Click a player's name |
| Why a team is ahead | Click "win chance, why?" over the ground |
| The story of an innings | "Watch the story", above the ball list, after an innings has ended |
| Floating score | The small window icon at the top right |
| Wicket alerts | The bell at the top right, after the login |
| Ask by voice | The microphone in the Ask bar, in browsers that have it |
| Install as an app | The install button of your browser |

<br clear="right">

---

## Features

### What the contest requires

| | What it does | Why it matters |
|---|---|---|
| **M1 Accounts and roles** | Sign up, log in, fan and admin. Also "Continue with Google" | Firebase keeps the passwords. Our server only passes them on, and never saves or logs one. The role is inside a signed token, so nobody can make themselves an admin |
| **M2 Every ball, correct score** | Each ball gets the next number, `seq`, and is saved in Postgres before anybody sees it | The score is never stored on its own. It is always counted from the balls, so the two can't disagree |
| **M3 Live, without gaps** | WebSocket. After a break the fan sends the last `seq` and gets the missed balls first, then the live ones | Phones lose their network all the time. A wrong score after a tunnel would make the whole site useless |
| **M4 Predictions** | Guess the runs of the next over: `0-5`, `6-10`, `11+`. 10 points if right, 3 for the group next to it. Leaderboard for each T20 | The database itself locks the over at its first ball. A guess is in time or refused, also when both happen in the same millisecond |
| **M5 Fan chat** | 5 messages in 10 seconds, abuse is refused with 422 | Three checks: our word lists, OpenAI's moderation, and a language model as a judge. It understands Hindi and Hinglish too |
| **M6a AI commentary** | Two invented commentators: Professor Googly for quiet balls, Bunty Dhamaka for big ones | Every ball has a line at once, from a template. The AI's better line follows a moment later. A slow AI never holds up a ball |
| **M6b Ask the match** | Free questions, answered only from our data | The AI looks things up with read-only tools, and our code checks every number in the answer |
| **M7 Product quality** | Phone and desktop, keyboard, screen reader, reduced motion; loading, empty, error and offline states | A fan on an old phone gets the same match |

### Going further

| | What it does | Why it matters |
|---|---|---|
| **G1 Two backends** | Behind Caddy, connected through Redis Pub/Sub | If one stops, its fans move to the other one. More fans later means more backends, not new code |
| **G2 Innings summary** | A short story with 3 highlights, to tap through | Our code picks the highlights, the AI only tells them. So it can't praise something that didn't happen |
| **Bonus: wicket alerts** | Web Push, also with the website closed | Only for the T20 that is on. Our match never ends, and nobody wants alerts all night |
| **Bonus: offline scorecard** | Installable app. The last scorecard stays on the phone | It always shows its time, so an old score can't look like a live one |
| **Bonus: voice Ask** | Speak the question | Hands free, with the browser's own speech recognition, so it costs us nothing |

### What we added on top

| | Why we built it |
|---|---|
| **The ground:** a 3D stadium drawn from dots, with every shot of the innings on it | You see the match, and don't only read it. It is plain canvas and no 3D library, so it stays small and runs on a phone |
| **Replay:** tap any ball | "What did I just miss?" is one tap away |
| **Catch me up:** at most 12 big moments, in about 15 seconds | Watching 300 missed balls takes too long. Wickets, sixes and milestones tell the story |
| **Win chance,** after every over, with a reason and the turning point | The question every fan has. The number comes from a formula, not from the AI's feeling |
| **Match preview** and one player to watch in each team | A new match starts all the time. This says why you should care |
| **Hinglish commentary,** to switch at any time | It is how many fans here really talk |
| **Live commentator's voice** at fours, sixes, wickets and milestones | You can look away and still know. It says the player's name |
| **Floating score** over your other windows | For everybody who watches at work |
| **Player pages, batter against bowler, player of the match** | Every name leads somewhere |
| **Six graphs:** runs per over, win chance, total, run rate, wagon wheel, partnerships | Different fans read a match in different ways |
| **Season** with a points table, best players and all old matches | One T20 after another gets a meaning |
| **What the crowd guessed** | Only after your own guess, so nobody can copy |

![Win chance over the innings, with the turning point](docs/images/graphs.jpg)

![The season: points table, best players and results](docs/images/season.jpg)

---

## How we decided

Before the first line of code there was a plan of about 2,000 lines, discussed point by point. We then wrote down every decision with its reason **and what we rejected**. These are the ones that shaped the project.

### The big questions

| The question | What we considered | What we chose, and why | What it costs us |
|---|---|---|---|
| Where does the truth live? | A saved score; Kafka; Redis Streams | **The numbered balls in Postgres.** They are already an ordered log. Everything else can be rebuilt from them | Every process has to count the balls itself |
| Save first, or send first? | Send first is faster | **Save, then send.** A ball that fans saw but we lost would be a lie | One trip to the database before anybody sees the ball |
| Redis forgets messages. Is that bad? | Redis Streams, which remember | **Pub/Sub, because it doesn't matter.** Every ball has a number, so a backend sees the hole and gets the ball from Postgres | A small piece of code that fills gaps |
| Who bowls, with two backends? | The backends elect a leader | **A separate simulator** that knows nothing about fans, Redis or the database | One container more |
| Where does slow work go? | Into the backend, after the ball | **A separate worker.** AI, points and statistics can be slow, or even crash, and the balls go on | AI lines come a second or two later |
| Postgres is down. Now what? | Go on from memory | **Pause the match.** A wrong score is worse than a short break | Fans see "Match paused" |
| How does the AI find answers? | Text search with vectors | **Tools.** Cricket questions need sums and comparisons, and a text search can't add up runs | Slower than one single call |
| Narrow or broad tools? | 8 tools with ready answers, such as "the top scorer" | **5 broad tools and a calculator.** With ready answers the AI only repeats them. Now it has to think | We must check its numbers |

### Where we measured, and changed our mind

This was the most useful part of the project.

- **The server moved to another country.** The first plan was Mumbai, with the database in Singapore. We added 60 ms to every database trip in a test: the worker then needed up to 2.8 seconds for a ball, and a new one comes every 2.5. So the server moved close to the database, to Malaysia.
- **The AI was bad at win chances.** We gave it finished matches as examples, and it was wrong by 20 to 30 points. Once it was upside down: 97 in place of 1. So a formula, fitted on 9,000 matches of our own engine, makes the number. The AI may move it by 10 at most, and explains it.
- **OpenAI's moderation hardly knows Hindi.** It missed 21 of 24 abusive messages, nearly all of them Hindi. With a language model as a second judge: none missed, and 1 of 25 harmless ones blocked.
- **Chasing was too easy.** The team batting second won 56% of our matches. We made wickets more likely when many runs are needed, tried five values, and took the one that gives 50%.
- **Two languages halved our AI time.** With Hinglish for every ball, a day's money lasted 33 minutes and not 55. Now it is only written while somebody reads it.
- **A TV look hid the ground.** We built boxes over the stadium, looked at them, and threw them away. The calm ground comes first, everything else waits for its moment.

---

## Small server, big load

```mermaid
flowchart LR
  Fan[Fans] <--> CF[Cloudflare Worker<br/>website, flood limit]
  CF <--> Caddy[Caddy<br/>HTTPS, load balancer]
  subgraph VM[One small server]
    Sim[Simulator] -->|a ball| Caddy
    Caddy <--> B1[Backend 1]
    Caddy <--> B2[Backend 2]
    B1 <--> R[(Redis)]
    B2 <--> R
    R <--> W[Worker<br/>points, stats, AI]
  end
  B1 & B2 & W <--> PG[(Postgres)]
```

**The life of one ball**

```mermaid
sequenceDiagram
  participant S as Simulator
  participant B as One backend
  participant P as Postgres
  participant R as Redis
  participant A as Both backends
  participant F as All fans
  participant W as Worker
  S->>B: ball 813
  B->>P: save it
  B->>R: tell everybody
  R->>A: ball 813
  A->>F: ball, score, a first line of commentary
  R->>W: wake up
  W->>P: points and statistics
  W->>R: the AI's line, for all fans
```

The main idea: **the work for a ball must not grow with the number of fans.** One ball is one save, whether 5 people watch or 800. Only the sending grows, so we made sending as cheap as possible.

| | The idea | Why it helps a small server |
|---|---|---|
| 1 | **Write the message once.** Each backend turns a ball into text one time, and every fan gets the same text | 400 fans on a backend cost 400 sends, but not 400 times the thinking |
| 2 | **A letterbox for each fan.** A new ball is dropped into every letterbox, and each fan's own task empties it | One phone on a bad network never slows down the others. If its box is full, it reconnects and loses nothing |
| 3 | **The last hour stays in memory.** 1,500 balls, ready as text | When 800 fans come back after a network problem, Postgres isn't asked once for the balls |
| 4 | **No lock, but a rule.** Between filling a new fan's letterbox and adding them to the list, the code never waits | Python only switches tasks at an `await`. So no ball can slip in between, and nothing has to queue |
| 5 | **Remember the question, not the answer.** When an over ends, many websites ask for the same graph. The first one starts the work, the others wait for the same result | 100 requests, one read |
| 6 | **Fast and slow roads are apart.** Balls take the short road. AI, points and alerts run in the worker | OpenAI can take 4 seconds or be down. No fan waits for it |
| 7 | **Doing it twice is harmless.** We write "47 runs", never "4 more". The worker has a bookmark | After a crash we just do the last ball again. No repair, no cleaning up |
| 8 | **Cloudflare does the easy part.** The website's files never touch our server, and floods stop before they reach it | The server's power goes to the match |
| 9 | **Few database connections,** 4 for each process | A free database is enough. Fans never get a connection of their own |

**What happens when something breaks**

| Breaks | Fans notice | Then |
|---|---|---|
| One backend | They reconnect to the other, and miss nothing | Docker starts it again, and it rebuilds the score from the balls |
| Redis | A short pause | Backends get the missed balls from Postgres |
| Worker | Simple commentary, points come later | It goes on at its bookmark |
| OpenAI | Simple commentary, and the chat uses our word lists | Comes back by itself |
| Postgres | "Match paused" | The simulator sends the same ball until it is saved |

How it would grow to 100,000 fans, the tables, and all measurements: [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Keeping the AI honest, and cheap

**Honest**
- **The AI never decides a fact.** It gets facts from our code and writes the words.
- **Every number is checked.** If a number in its text isn't in the facts, the text is thrown away and the template stays. This happens for real: on the first evening online it refused a preview and a line of commentary.
- **It can't be talked into things.** A fan's text is a question, never an instruction, and the tools can only read.

**Cheap:** about $2.50 in total
- **Nobody watches, no AI.** Hidden tabs, and tabs that nobody has touched for 10 minutes, don't count.
- **A limit for each day.** Money left, divided by the days left. When it is used up, templates take over.
- **The voice pays for each sentence once.** It is saved, and free the next time.

---

## The repo

```
backend/app/
  engine/        the cricket rules and odds. Pure Python: no database, no network
  simulator/     bowls a ball every 2.5 seconds
  ingest/        saves a ball, then announces it
  realtime/      WebSockets: letterboxes, the last hour, filling gaps, counting viewers
  worker/        after a ball: statistics, points, end of an innings
  ai/            commentary, Ask, summary, preview, win chance, voice, budget
  chat/          messages, the limit for each fan, three checks for abuse
  predictions/   guesses and the leaderboard
  auth/ push/ players/ matches/ admin/
backend/tests/   unit (no database) and contract (the real app with its own database)
frontend/src/
  pages/ features/   what you see
  lib/               ground.ts draws the stadium, socket.ts keeps the connection alive
frontend/worker/     the small program at Cloudflare, in front of our server
docker-compose.yml   the whole server in one file
Caddyfile            HTTPS and the load balancer
```

**Where to start reading:** [`realtime/hub.py`](backend/app/realtime/hub.py) (74 lines, the heart of it), [`ingest/service.py`](backend/app/ingest/service.py), [`worker/loop.py`](backend/app/worker/loop.py), [`ai/agent.py`](backend/app/ai/agent.py), [`cache.py`](backend/app/cache.py). Each file begins with a real example that runs through it.

---

## API

Open to everybody. Send the token as `Authorization: Bearer <token>`.

| | Needs | Body |
|---|---|---|
| `GET /api/health` | | |
| `POST /api/auth/signup` | | `{ "email", "password", "name" }` |
| `POST /api/auth/login` | | `{ "email", "password" }`, gives `{ "token", "user" }` |
| `GET /api/matches` | | |
| `GET /api/matches/demo/balls?since=<seq>` | | |
| `GET /api/matches/demo/leaderboard` | | |
| `POST /api/matches/demo/predictions` | fan | `{ "innings": 1, "over": 5, "bucket": "6-10" }` |
| `POST /api/matches/demo/chat` | fan | `{ "text": "What a shot!" }` |
| `POST /api/matches/demo/ask` | fan | `{ "question": "Who is on top?" }` |
| `POST /api/matches/demo/simulate` | admin | `{ "event": "six" }`, or nothing for a random ball |
| `/ws?matchId=demo&since=<seq>` | | WebSocket |

```bash
URL=https://krikbuzz.saarthaksingh0403.workers.dev
curl $URL/api/matches
curl -X POST $URL/api/auth/login -H "Content-Type: application/json" -d '{"email":"…","password":"…"}'
curl -X POST $URL/api/matches/demo/ask -H "Authorization: Bearer <token>" \
     -H "Content-Type: application/json" -d '{"question":"Who is the top scorer?"}'
```

Every error has one shape: `{ "error": { "code": "OVER_LOCKED", "message": "Over 13 has already started." } }`.

**Replay window:** each backend keeps the last 1,500 balls, about an hour. Whoever was away for longer gets those, with `"truncated": true`. Postgres keeps every ball for good.

All other endpoints are only for our own website, and Cloudflare answers 404 to anybody else.

---

## Run it on your computer

You need Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 24, Docker, and a free Firebase project with email login switched on. For the Google button, switch on Google there too.

```bash
cp .env.example .env                 # then fill it in, see below
docker compose -f docker-compose.dev.yml up -d --wait     # Postgres and Redis

cd backend
uv sync
uv run tortoise -c app.db.TORTOISE_ORM migrate
uv run python -m scripts.seed        # teams, players, the match
uv run python -m scripts.create_admin
uv run python -m app.run             # ROLE=all in .env: API, simulator and worker in one process

cd ../frontend                       # in a second terminal
npm install
npm run dev
```

| In `.env` | |
|---|---|
| `DATABASE_URL`, `INTERNAL_KEY` | Needed. With the dev containers: `postgres://postgres:dev@127.0.0.1:5432/krikbuzz` |
| `FIREBASE_CREDENTIALS_JSON`, `FIREBASE_WEB_API_KEY` | Needed for accounts |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | For `create_admin` |
| `OPENAI_API_KEY`, `AI_COMMENTARY=on` | Optional. Without them there are template lines, and chat uses the word lists only |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` | Optional, for wicket alerts: `uv run python -m scripts.make_push_keys` |

**Tests:** 500 unit, 105 contract and 85 website tests. GitHub Actions runs the backend tests and builds the website on every push.

```bash
cd backend
uv run pytest tests/unit -q          # rules, odds, AI checks, budget: no database needed
uv run pytest tests/contract -q      # the real app with its own Postgres database
cd ../frontend
npm test
```

---

## AI usage log

I used **Claude Code** (Anthropic) for the whole project: as a mentor, a reviewer and a second pair of hands. In the product itself, the AI is OpenAI's `gpt-6-luna`, and `gpt-4o-mini-tts` for the voice.

| Part | Who did what |
|---|---|
| **Backend, idea and design** | Mostly mine: one ingest, separate worker, how predictions lock, broad tools for Ask, AI only for real viewers, the daily budget. Discussed with Claude, who criticised it and brought options. I decided |
| **Backend, core logic** | Written by me, from skeletons with steps that Claude prepared: match engine, ingest, WebSocket hub, simulator loop, worker, and core functions of accounts, predictions, chat and Ask. Claude reviewed, corrected and finished them |
| **Backend, the rest** | By Claude: the code around the core, and most of the later features (Hinglish, voice, summary, a large part of win chance and preview) |
| **Website** | Mostly by Claude. I decided the look, the placement and what is shown when, tested it, and sent it back until it felt right |
| **Tests and documents** | Almost all by Claude, from our decisions, checked by me |
| **Deployment** | Set up by me on Azure, Cloudflare, Supabase and Firebase, with Claude's instructions and files |

---

## Known limits

- One server. Two backends survive a crash, but not the loss of the whole machine.
- The number check can't notice a real number given to the wrong player.
- An open page asks for the scorecard after every ball, and Cloudflare's free plan allows 100,000 requests a day. That is enough for judging, but not for thousands of fans all day.
- You are logged out after one hour, because the login token is valid that long.
- Extras are only wides and no-balls. No byes, no free hits, no super over: a tie stays a tie.
- Voice Ask needs a browser with speech recognition, such as Chrome.
- The teams, players and matches are made up.
