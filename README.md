# Krikbuzz Live

A live cricket match centre with AI, made for India AI Open, Round 2 (Full Stack Developer, Build).

A T20 between gully teams is always on. A new ball comes every 2.5 seconds, and every fan sees it at the same moment on a drawn 3D ground. Fans guess the next over, chat, and ask questions that an AI answers from our own match data. If the network drops, they get every ball they missed.

**Live:** https://krikbuzz.saarthaksingh0403.workers.dev

How it works inside: [ARCHITECTURE.md](ARCHITECTURE.md). The full plan, with every decision: [docs/PRD.md](docs/PRD.md).

## Test logins

<!-- TO DO (Saarthak), before submitting: put in the two logins -->

| Role | Email | Password | Can also do |
|---|---|---|---|
| Fan | `…` | `…` | Guess, chat, ask, wicket alerts |
| Admin | `…` | `…` | Bowl an extra ball: `POST /api/matches/demo/simulate`, or the admin panel on the page |

These two are public on purpose. You can also sign up with any email address.

## Features

<!-- TO DO, after the last deploy: fill in "Live", only for what was tried on the live link -->

| | Requirement | How | Live |
|---|---|---|---|
| **M1** | Sign up, log in, roles | Firebase keeps the passwords. The role is inside the signed token, and the server checks it on every request | |
| **M2** | Every ball stored, correct scoreboard | Postgres holds every ball under a number, `seq`, that only goes up. The score is always rebuilt from the balls | |
| **M3** | Every ball to every fan, no gaps after a reconnect | WebSocket. A fan sends the last `seq`, gets the missed balls in order, then the live ones | |
| **M4** | Predictions | One guess per fan per over, locked by the database when the over starts. 10 points, or 3 for the group next to it | |
| **M5** | Fan chat | 5 messages in 10 seconds, counted over both backends. Three checks for abuse, in English, Hindi and Hinglish: word lists, OpenAI's moderation, and a language model. Blocked: HTTP 422 | |
| **M6a** | AI commentary | Each ball has a line at once, from a template. The AI's better line follows a moment later, and never holds up a ball | |
| **M6b** | Ask the match | The AI looks things up with read-only tools. Our code checks each number in its answer against the tool results | |
| **M7** | Product quality | Phone and desktop, keyboard, screen reader, reduced motion; loading, empty, error and offline states | |
| **G1** | Two backends with Redis Pub/Sub | Behind Caddy. If one stops, its fans move to the other and miss nothing | |
| **G2** | Innings summary with 3 highlights | Our code picks the highlights, the AI tells the story | |
| **Bonus** | Push alerts for wickets | Web Push, for the T20 that is on | |
| **Bonus** | Offline scorecard (PWA) | Installable. The last scorecard is kept, with its time | |
| **Bonus** | Voice "Ask the match" | The browser's own speech recognition, where it has one | |

**Also there:** commentary in English or Hinglish, a floating score that stays on top of other windows, a commentator's voice at fours, sixes and wickets, win chance after every over with a reason, a preview before each match, "Catch me up" after a break, a replay of any ball on the ground, player pages, five graphs, a season with a points table, old matches, player of the match.

## API

The contest's endpoints are open to everybody. Send the token as `Authorization: Bearer <token>`.

| | |
|---|---|
| `GET /api/health` | |
| `POST /api/auth/signup`, `POST /api/auth/login` | |
| `GET /api/matches` | |
| `GET /api/matches/demo/balls?since=<seq>` | |
| `GET /api/matches/demo/leaderboard` | |
| `POST /api/matches/demo/predictions` | needs a token |
| `POST /api/matches/demo/chat` | needs a token |
| `POST /api/matches/demo/ask` | needs a token |
| `POST /api/matches/demo/simulate` | needs an admin's token |
| `/ws?matchId=demo&since=<seq>` | WebSocket |

The other endpoints are only for our own website, and the Cloudflare Worker answers 404 to anybody else.

**Replay window:** each backend keeps the last 1,500 balls in memory, about an hour. Whoever was away for longer gets those, with `"truncated": true`. Postgres keeps every ball for good.

## Run it on your computer

You need Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 24, Docker, and a free Firebase project with email login switched on.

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

## Tests

```bash
cd backend
uv run pytest tests/unit -q          # rules, odds, AI checks, budget: no database needed
uv run pytest tests/contract -q      # the real app with its own Postgres database
cd ../frontend
npm test
```

About 500 unit, 100 contract and 80 website tests. GitHub Actions runs the backend tests and builds the website on every push.

## How AI is used in the product, and how it is held back

- **The AI never decides a fact.** It gets facts from our code and writes words. Every number it writes must be in those facts, or the text is thrown away. The win chance comes from a formula fitted on 9,000 matches of our own engine; the AI may move it by 10 at most and says why.
- **It never holds up a ball.** All of it runs in a separate worker, after the ball is saved and sent.
- **It has a daily budget.** The tokens are counted in Postgres. When the day's money is spent, templates take over.
- **Hinglish is written only while a fan reads it.** Both languages come from one call.
- **The voice speaks only while somebody listens,** with its own small share of the budget. Each sentence is made once and saved.
- **It only works while somebody watches.** Hidden tabs, and tabs nobody has touched for 10 minutes, don't count.

## AI usage log

I used **Claude Code** (Anthropic) for the whole project, as a mentor, a reviewer and a second pair of hands. In the product itself, the AI is OpenAI's `gpt-6-luna`, and `gpt-4o-mini-tts` for the voice.

| Part | Who did what |
|---|---|
| Idea, scope, architecture | Discussed with Claude, decided by me. Decisions and what we rejected are in [HANDBOOK.md](HANDBOOK.md) |
| Match engine, ingest, WebSocket hub, simulator, worker | Claude wrote skeletons with steps, I wrote core parts, Claude reviewed, corrected and finished them |
| Accounts, predictions, chat, commentary, Ask, budget, push, caching | The same way, but Claude wrote the larger share |
| Win chance, match preview, Hinglish, floating score | My ideas and rules, Claude's code, and one function of the preview by me |
| The commentator's voice | My idea, Claude's code. The voice is OpenAI's `gpt-4o-mini-tts` |
| Website | Claude's code. I decided the look, the placement and what is shown when, and tested it |
| Tests | Almost all by Claude |
| Deployment (Azure, Cloudflare, Supabase, Firebase) | I set it up, with Claude's instructions and files |
| Documents | Written by Claude from our decisions, checked by me |

## Known limits

- One server. Two backends survive a crash, but not the loss of the whole machine.
- The number check can't notice a real number given to the wrong player.
- When Postgres can't be reached, the match pauses. A wrong score would be worse.
- Extras are only wides and no-balls. No byes, no free hits, no super over: a tie stays a tie.
- Voice needs a browser with speech recognition, such as Chrome.
- The teams, players and matches are made up.
