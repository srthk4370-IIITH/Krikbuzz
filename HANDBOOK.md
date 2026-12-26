# HANDBOOK

Our working memory. Read this first in every session. `docs/PRD.md` says what to build; this file says where we are, what we decided and why, and what we tried.

**Rules for this file:** short entries, newest last in the logs, no secrets or personal details (the repo is public).

---

## 1. Where we are

**Updated:** Fri 25 Dec 2026

| | |
|---|---|
| **Done** | All 11 endpoints (PRD 28.3), all AI features (commentary, Ask, innings summary), the website, the Cloudflare Worker. Committed and pushed up to `cc7e2dc` (Prediction Panel Added), CI green. Not committed: `.gitignore` (`.ssh/`) and this file |
| **Just finished** | The real website (PRD 19.1, 19.3): the live 3D ground, tin scoreboard, AI lines with their tag, Ask with voice, Catch me up, season, admin, phone and desktop. Saarthak: "looks really nice, but polishing needed". Tests: 275 unit, 96 contract, 27 website, all pass. The voice button was never tried with a microphone |
| **Next** | Batch A is written: A1 committed (`d2608f2`), A2 idle tabs written. A3 (migrate Supabase, deploy, key on the server) waits for a deploy. **Now batch H, Bonus:** committed on 26 Dec (`0417f3e`): app install, offline scorecard, wicket push. Saarthak still has to make the push keys, on the laptop and on the server. Batch C, API, is committed (`ca8d4e0`). Batches D and F are committed (`3a1473f`). Batch E, win chance, is written and looked at in the browser (26 Dec). The match page has a new placement (26 Dec, see the end). Catch me up and ground replay are done. **Now, all on 26 Dec: G (AI preview, done), I (documents), a brainstorm, the final deploy (migrate Supabase first, up to 0006), B (proof on the live link).** Nothing since 25 Dec is deployed yet. Still to test by Saarthak: a real wicket alert (needs the push keys), installing the app, voice Ask with a microphone. All batches A to I, in order: end of this file. Submit on 27 Dec, 8 PM |
| **Deploying now** | **The app is online, steps 1 to 7 of 9 done on 25 Dec** (section 2, "Deploying on Azure"): `https://krikbuzz.saarthaksingh0403.workers.dev`. **Next: step 8, the tests.** The server has no OpenAI key yet, on purpose. AWS is only the backup: support case sent on 25 Dec, 15:49 (settings.aws.com, Support). Never run both, and never the laptop against Supabase: two simulators would mix two matches |
| **Ask limit** | Done on 25 Dec: 5 questions a minute per fan, `ASK` in `chat/rate_limit.py`, the sixth gets 429. Contract tests were not run on the laptop (Saarthak's choice), so check that CI is green before the server takes the new image. With Redis away, chat and Ask count in each backend's memory (Saarthak, 25 Dec) |
| **5.3 innings summary** | Backend done on 25 Dec: `ai/highlights.py`, `ai/summary.py`, `GET /summary`, a worker job. The AI gets everything (both scorecards, phases, quirks, season) and decides itself; 100 to 150 words. 16 short and 8 long summaries tried with the real AI: 23 accepted at once. CI is green for `d16331d`. **Website part written on 25 Dec:** `features/SummaryCard.tsx` in the feed, `features/Story.tsx` with 4 slides (text, best over, top knock, best spell). The text waits for a tap, the others move on after 5 s; hold pauses; never opens by itself. Tried in Chrome on phone and desktop with made-up data, not yet with a real match and the real AI. The newest card stays on top of the feed (Saarthak), older ones at their ball |
| **Result of your guess** | Written on 25 Dec: `features/GuessResult.tsx`, 6 seconds above the Ask bar. The worker's `leaderboard` message now has `innings`, `runs` and `points` for each group; the website looks up its own guess, because after the last over the server already gives the guesses of the next T20. Tried in Chrome with made-up data |
| **Hindi abuse in chat** | Done on 25 Dec, 3 layers in `chat/moderation.py`: word lists (Hindi compared by sound, and phrases), OpenAI's moderation, and `gpt-6-luna` as a judge, the last two at the same time |
| **Pushed** | `e47a127`: Worker, story, guess result, chat abuse. CI green. Not committed: the last guess result now also stays in the Predict panel (he didn't see the pop-up; with a real match on a copy it did show, cause not found, perhaps an old backend process) |
| **AI only for real viewers** | His rule: nobody watching, no AI, and only for what somebody can see. Today: no open page, no AI; but a hidden or forgotten tab counts as a viewer. **Agreed:** deploy with the AI off, then Claude builds this, then the AI goes on. The website reports when it is hidden or idle for 10 minutes, and a daily limit. His `.env` has `AI_COMMENTARY=on`: remind him. Test without the key where possible |
| **Cloudflare Worker** | Online since 25 Dec. `frontend/worker/index.ts`, `frontend/wrangler.jsonc`: 1,000 requests a minute per address (many people share one on mobile networks, and the contest connects 50 clients), and it adds the secret `EDGE_KEY`; Caddy answers 403 without it. Rejected: a limit in Caddy (normal Caddy has none and sees Cloudflare's address), and `pages.dev` (Pages has no rate limiting, says Cloudflare's docs, and the program would need a rewrite) |
| **Commits** | Saarthak commits and pushes. Check `git status` and `git log` for what is in. **Branches (25 Dec):** work goes to `features`; `main` is production, and we merge into it only when CI is green and we want it live |

**Dates:** submit Sun 27 Dec, aim for 8 PM (deadline 11:59 PM IST). Link stays up until 31 Jan 2027. Day-by-day plan with owners: PRD 25.

---

## 2. Project in short

Live cricket match centre with AI, for India AI Open Round 2 (AccioJob). The spec is the HTML page in `CONTEXT/` (git-ignored) and must be followed exactly.

Simulator → Caddy → one backend → **Postgres, then Redis** → both backends → fans. A separate worker reads balls from Postgres for stats, points, commentary and summaries.

**Who writes what:** Saarthak writes the core. Claude guides, reviews, and writes agreed boilerplate. Working rules: `CLAUDE.md`.

---

### How Saarthak wants to work

- **Build first, test in bigger chunks (25 Dec).** After each piece only its own quick test; the full suites and the browser after several pieces, because time is short.

`CLAUDE.md` has the rules. This is what came up while working together:

- **Goal: win.** Everything is decided up front so that writing code is the easy part. Small details get settled while coding; big changes are not expected.
- **Don't assume.** Ask when something isn't obvious, but don't ask about what is. Don't overthink, and don't invent facts: check, or say it's unverified.
- **Be very critical** of the design, then give a clear recommendation. If a new tool doesn't make life easier, say no.
- **Saarthak writes the core;** Claude gives hints and reviews. Later Claude may fill in bigger chunks, with approval each time.
- **Keep parts separate.** Each file has one job with little overlap, because that makes the code easier to write.
- **Follow the spec page exactly.** Page 3 of the handwritten notes is to be ignored.
- **Think about who tests it:** judges use it normally, so don't over-engineer against extreme use.
- **Spend no money:** no domain, free plans and free credit only.
- **Explain in short, plain sentences.** For architecture, use a real drawn diagram, not ASCII.
- **Experience:** knows Cloudflare; knows of AWS but hasn't used it much; new to Caddy and nginx. Go step by step on 23 Dec.
- **Context gets cleared often.** This file is the only memory we share, so keep it current.
- When Saarthak's words could mean two things, check first. Claude once took "Redis on another server" to mean always; it meant only for the Render fallback.

### How we do each step

1. Claude explains what the step does, lists its files with their difficulty, and suggests who writes what. Saarthak decides.
2. Claude writes the files. **The harder the file, the less Claude writes.** Hard and core files are skeletons with TODOs. Boring files come almost complete, with READ comments.
3. Before handing over, Claude fills in the TODOs on a **throwaway copy** and tests it with its own temporary database, so we know the design works. The real files keep their TODOs.
4. Claude gives an order to work in: small functions first, and a function before the ones that call it.
5. Saarthak fills in what he can, and says "wrap up". Claude keeps his code, fixes mistakes, finishes the rest, connects it in `main.py` and runs the checks again.
6. Claude shows his mistakes in a table: what he wrote, the problem, what it is now. Also what he got right.
7. Claude ticks the PRD step, updates this file, and gives the `git add` and `git commit` commands. Saarthak commits and says "committed". Then the next step.

He may read an earlier file while Claude writes the next skeleton. If he says he doesn't follow, explain the idea first, with a small example, and only then the code.

**How it really went, 24 and 25 Dec** (time is short, so the split moves):
- Saarthak decides the split again for every step. Lately: Claude writes nearly everything and leaves the core lines of the interesting files, or Saarthak reads the skeleton, checks the flow, and says "fill this" or "wrap up". Then Claude fills in the rest without asking again.
- **Before a big step, discuss it.** Say what each part does and how it works on one example, then wait. For Ask, the discussion changed the whole design, for the better: Saarthak wants the AI to do the thinking, not only repeat ready answers.
- "First tell me what it is" means: explain, no code yet. "Is this mandatory?" means: look it up in the spec page, and say what is a rule and what is our reading of it.
- "Wrap up" means: fill in, fix, test, tick the PRD, update this file, give the commit commands, say what comes next.
- Finished work always comes with commands to try it, from which folder, and what to look for.
- When something fails or is slow, find the cause first. Then fix.
- Long messages with several wishes: go through them one by one, and put what isn't done now into PRD 25, so nothing gets lost.

### Comment format

**In short:** `STEP` or `TODO` for what Saarthak writes, `READ` for what Saarthak should notice in finished code, and after the wrap-up only short comments that say **why**. Every file starts with a docstring that follows one real example through it: `ai/tools.py` and `ai/agent.py` show how. The website's files do the same with `//` at the top. Lines up to 100 wide, plain English, short sentences.

**STEP**, in files Saarthak fills in. Changed on 23 Dec: the old IDEA / WHY / EXAMPLE notes with a tea shop were too vague for him. He wants to write whole files, with much more detail. `chat/moderation.py` is the model to copy (in git, before he filled it in):
- The top of the file shows the finished file at work: one real input, followed through every function.
- One real value goes through all the small changes, with the result after each line: `"You 1 D 1 0 T"` → `"you 1 d 1 0 t"` → `"you i d i o t"`.
- For each line, name the exact Python tool and show what it gives. Syntax he can't guess (regex, asyncio) is there to copy.
- Real cricket data from this project, not another topic.
- Say what goes wrong if it's done differently, with an example.
- Steps are numbered, and each has its own tests: `pytest ... -k step1`.

```python
#   b) swap the fake letters back                  "you i d i o t"
#      Tool: text.translate(SWAPS). SWAPS is above: @ to a, 0 to o, 1 to i, 3 to e, $ to s
```

**READ**, in finished code he reviews. It says why, not what. He may delete it after reading.

```python
# READ: finally runs after an error too. Without it, fans who left would stay in the list
```

When Claude wraps up a TODO, the notes shrink to a short comment saying why. Until all TODOs in a file are done, he shouldn't run `ruff --fix`: it deletes imports he still needs.

### Running the simulator

Everything at once, from `backend/`: `uv run python -m app.run` (`ROLE=all`). Or only the simulator, next to a backend on 8000: `uv run uvicorn app.simulator.control:app --port 8100`. `control.py` starts the loop as a task; imports go one way, `control` → `loop` → `client`.

### Testing on a copy

Copy `app/`, `scripts/` and `migrations/` to a temporary folder with its own `.env`, create a temporary database in the local Postgres (`createdb`), migrate, seed, test, then drop it. Never test on the real `krikbuzz` database. Two copies can run at once with different ports and a different channel name in `bus.py`.

Browser checks use `playwright-core` with the installed Chrome, on a copy of the backend with `tests/contract/fake_app.py` (a stand-in for Firebase, token `admin-token`), another port, and `BACKEND_URL` for Vite. The scripts were in Claude's temporary folder and may be gone. Stop the servers and drop the database afterwards.

Real AI: tests never use it. Try prompts on the copy with the key from `.env`, about 30 balls or 15 questions at a time, and read every answer: the number check can't see a wrong word.

**Before every commit:**
- From `backend/`: `uv run pytest tests/unit -q`, `uv run pytest tests/contract -q` (a minute, needs Postgres), `uv run ruff check --exclude migrations .`
- From `frontend/`: `npm test`, `npm run lint` (3 warnings about "fast refresh" are known), `npm run build`

### Trying the whole app on the laptop

1. Keep an Ubuntu terminal open. Repo root: `wsl docker compose -f docker-compose.dev.yml up -d`
2. `backend/`: `uv run tortoise -c app.db.TORTOISE_ORM migrate` after a new migration, then `uv run python -m app.run`
3. `frontend/`: `npm install` after a new package, then `npm run dev`
4. AI lines need `AI_COMMENTARY=on` in `.env`. Set it back to `off` afterwards: it costs about 11 cents per watched hour, of $2.70.

### Deploying on Azure

**How Saarthak wants it:** one step per message, assume he knows nothing (what each thing is, and why), numbered clicks or commands to copy. Put commands and explanations in normal text and end the message there: a question window covers the text above it, and he missed a whole block that way. Open Chrome only when he asks. Passwords and keys are typed by Saarthak, never by Claude.

**What exists**

| Thing | Value |
|---|---|
| Subscription | Azure for Students, ₹9,291 of credit on 25 Dec, valid past 31 January. Never click Upgrade or give a card |
| Resource group | `Krikbuzz` |
| Server | `krikbuzz`, Malaysia West, B2als_v2 (2 processors, 4 GB, x86), Ubuntu 24.04 LTS, no availability zone, no auto-shutdown (Azure recommends it: don't, it would stop the match) |
| Cost | $0.0428 an hour, about $39 until 31 January, about $48 with disk and address. Running since 25 Dec, 18:40 |
| Disk | Standard SSD, 30 GB |
| Address | `krikbuzz.malaysiawest.cloudapp.azure.com`, on the static public IP `krikbuzz-ip` |
| Firewall | `krikbuzz-nsg`: 80 and 443 open to all, 22 only for his own address |
| Login | User `azureuser`, key `~/.ssh/krikbuzz-key.pem` in his Windows user folder. Azure gives the key only once |
| On the server | `~/krikbuzz` with `docker-compose.yml`, `Caddyfile`, `.env` |
| Database | Supabase, Singapore, session pooler on port 5432. Migrated and seeded; Data API and RLS off |

**Commands**, from PowerShell on the laptop:

```powershell
$key = "$HOME\.ssh\krikbuzz-key.pem"
$server = "azureuser@krikbuzz.malaysiawest.cloudapp.azure.com"
ssh -i $key $server                                             # log in
scp -i $key docker-compose.yml Caddyfile "${server}:krikbuzz/"  # after changing one of them
```

On the server, in `~/krikbuzz`: `docker compose pull && docker compose up -d` (start, or take the new image), `docker compose ps`, `docker compose logs -f`.

**Why Malaysia:** the account may only use some regions (Azure, Policy, Assignments, "Allowed resource deployment regions": Malaysia West, UAE North, Southeast Asia, Korea Central and one more we couldn't read). In Singapore the small sizes we looked at (B, D2, F2, A2) say "NotAvailableForSubscription". Kuala Lumpur is close to the database; the distance is not measured yet.

**`.env` on the server** has 9 lines: `DATABASE_URL` in single quotes (so a `$` in the password stays a `$`), `DB_POOL_MAX=4`, `INTERNAL_KEY` and `EDGE_KEY` (new, made there with `openssl rand -hex 32`), `SITE_ADDRESS`, `APP_IMAGE=ghcr.io/srthk4370-iiith/krikbuzz-backend:latest`, `AI_COMMENTARY=off`, and the two `FIREBASE_` lines, copied from the laptop. Left out: `OPENAI_API_KEY`, so testing costs nothing. Until it is added, the chat has only the word lists, and Ask has no AI. `ADMIN_` isn't needed there: only `scripts/create_admin.py` reads it.

**Steps**

- [x] 1. Repo and image on GitHub public (history searched: no secrets)
- [x] 2. VM made, port 22 limited to his address
- [x] 3. Azure name set, checked with two DNS lookups
- [x] 4. SSH login, Docker installed (`get.docker.com`), `hello-world` runs
- [x] 5. The two files copied, `.env` written, names and address format checked
- [x] 6. Started on 25 Dec. HTTPS works, 403 without the key, 404 for `/internal`. The live match moves: 4 balls between two requests, saved in Supabase. Still to check: `docker compose ps` and the worker. Quick test there: `. ./.env`, then `curl -H "X-Edge-Key: $EDGE_KEY" https://$SITE_ADDRESS/api/matches/demo`
- [x] 7. Website online on 25 Dec: `https://krikbuzz.saarthaksingh0403.workers.dev`. `BACKEND_URL` points at the Azure name, `EDGE_KEY` is set as a secret (piped from the server with `ssh ... "grep ^EDGE_KEY= krikbuzz/.env | cut -d= -f2" | npx wrangler secret put EDGE_KEY`). Before the secret was there: 403 everywhere, and the browser only said "WebSocket failed". GitHub build at Cloudflare: name `krikbuzz`, folder `frontend`, `npm run build`, `npx wrangler deploy`
- [ ] 8. Phone with mobile data; load test with 50 fans (script not written yet); distance to the database; stop `backend1` during a match; restart the VM and see if everything comes back
- [ ] 9. Build "AI only for real viewers", then add the OpenAI key and switch the AI on

**When something fails**
- Login says "timed out": his internet address changed (other Wi-Fi, router restart). Azure, VM, Networking, Network settings, rule SSH, Source "My IP address", Save. The website isn't affected.
- "UNPROTECTED PRIVATE KEY FILE": `icacls $key /inheritance:r /grant:r "${env:USERNAME}:R"`.
- Azure fails altogether: AWS if reopened, Google Cloud trial, Render (PRD 21.7).

### What can break in production (thought through on 25 Dec, nothing changed yet)

- **Number overflow: no.** `seq` is INT, up to 2,147,483,647; at 34,560 balls a day that lasts about 170 years. Table ids are INT or BIGINT, `rng_seed` is BIGINT and never goes to the browser. SMALLINT holds only small things (runs, overs, 33 players).
- **Cloudflare: 100,000 requests a day, the nearest limit.** After that `/api` and `/ws` fail with error 1027 until 5:30 AM IST; the website's files still load. A WebSocket counts once, its messages don't. But the website polls: match every 30 s, guesses every 15 s (logged in), leaderboard every 30 s (tab open): up to 480 an hour per fan, so 50 fans for about 4 hours. Proposed: refetch when the WebSocket says something changed, poll rarely.
- **Supabase: 500 MB.** Estimated 200 to 240 MB of balls by 31 January (PRD). Measure after the first full day. No backups set up: proposed, a dump to the laptop.
- **Cleaning Postgres (Saarthak wants it, details open):** proposed: measure after one full day (PRD 7.5), then once a day delete balls and AI lines older than 7 days, in small batches, never the current T20 or anything the worker has not processed. Results, scorecards and career stats stay, they are saved apart. Lost: the graphs of T20s older than that. It changes the rule "nothing is ever deleted" (PRD 7.5 says by hand only)
- **A backend update restarts both backends together:** a few seconds without a feed, fans reconnect. Not during judging. Change the database before the code, and only add columns, so the old image still works.
- **Rollback:** CI also tags every image `sha-...`. Put that tag into `APP_IMAGE` on the server, `docker compose up -d`.
- **Never** `docker compose down -v` (deletes the HTTPS certificates; Let's Encrypt limits new ones), and never two simulators.
- **One server, one database:** if either is away, the match pauses, and continues where it was. `/api/health` says ok even when the match stands still; `/api/health/live` (planned) would notice.
- **Disk 30 GB:** logs are limited, old images are not: `docker image prune -f` after updates.
- **Preview builds at Cloudflare** for `features`: off, they would show unfinished work on the live match.

### Things that are easy to get wrong

- After the last ball of innings 1, the state already points at innings 2. Use `state.innings[ball.innings - 1]` for that ball's score and events.
- Save to Postgres, then publish to Redis. Never the other way round.
- In a task that must run forever, put the `try` inside the `while`, not around it.
- Never remove from a set while looping over it. Loop over `list(...)`.
- Never use a bare `except:` in async code. It also catches the cancel signal that `asyncio.timeout` and shutdown rely on.
- A forgotten `await` gives a coroutine, which always counts as true in an `if`.
- No `await` between filling a fan's queue and adding it to the live list.
- `Tortoise.init` needs `_enable_global_fallback=True`, or database calls inside requests fail with "No TortoiseContext is currently active".
- FastAPI returns 422 for bad input by default; in our spec 422 means abuse. Return 400 instead.
- Three strike cases given to Saarthak as practice for `rules.py` (answers not discussed yet):
  1. Single off the last ball of an over: the same batter faces next (two swaps).
  2. 50/2 after 7.3 overs, then a wide: 51/2, still 7.3 overs, next delivery is still over 8, ball 4.
  3. One run completed, non-striker run out, not the end of the over: the new batter takes the non-striker's place, then the ends swap, so the new batter faces.

---

## 3. Decisions

Full detail is in the PRD. This table keeps the reasons and what we rejected.

| Topic | Decided | Why, and what we rejected |
|---|---|---|
| Backend | FastAPI, Python 3.12, uv, Tortoise ORM | Saarthak's pick |
| Migrations | Tortoise's built-in commands | Aerich removed: Tortoise 1.2 has its own |
| Database | Supabase Postgres, session pooler 5432 | Survives if the VM dies. The 6543 pooler breaks asyncpg prepared statements |
| Database region | Singapore, with AWS in Mumbai (25 Dec) | Made there by accident; a region can't be changed. Saarthak: 60 ms doesn't matter for a contest. Counted, not measured: a ball needs about 7 trips (0.4 s, fine), the worker 20 or more per ball (1 to 2 s of its 2.5 s, tight). **Measured later that day, see the log: so the server goes to Singapore too, on Azure.** Rejected: a new project in Mumbai |
| Auth | Pure Firebase; admin by custom claim, set once by script | No password storage. Roles never change |
| Signup limit | Not tested (Firebase: 100 new accounts per hour per IP) | Saarthak, 24 Dec: testers won't create that many |
| Admin login | Public, in the README. `create_admin.py` makes it with the fixed id `admin` and can be run again to repair the account | The contest asks for test logins. Whoever has the login can change its password or delete it through Google |
| Prediction buckets | Exactly `0-5`, `6-10`, `11+` | Saarthak asked for more, up to 30+. The contest lists these three under "Required contract (our tests use it)" |
| Sending chat | The website sends through the WebSocket, and with a POST when that is closed (PRD 16.5) | Saarthak's idea. POST must stay for the contest, and the count in Redis too: a fan can have two sockets, one to each backend |
| `/simulate` without an answer | 503, no second try | If only the answer was lost, a second try would bowl two balls |
| History list | Result and both scores, without the scorecards | Ten full cards would be about 80 KB; `/scorecard?loop=` gives one |
| `viewers` in `GET /matches/demo` | Counts the fans of this backend only | The count over both backends comes with 5.1 (PRD 11.7) |
| Chat limit in tests | Without `REDIS_URL` it counts in Python, in this process. The Redis script has its own tests, with a real Redis | The contract tests use the in-memory bus, so that a running match doesn't get their balls |
| Website | First a plain one for testing (24 Dec), then the real one (25 Dec), as in PRD 19.1. The token is still in `sessionStorage` for one hour, until the Google button brings the Firebase package | Saarthak's references: tryfarsight.space for the feel, jamiandcorp.pages.dev. Rejected: a 3D library, because a canvas with a few thousand dots is enough and much smaller |
| Who writes 3.3 | Claude writes the files and leaves only the core lines open | Saarthak, 24 Dec, to go faster |
| Database away | `errors.py` turns a lost connection into 503 `MATCH_PAUSED` for every address | The guard reads `users` before the route starts, so a try in each route would not be enough |
| Extra messages to fans | `tell_fans` in `bus.py`: never raises. For the leaderboard, later commentary | In the worker, a Redis timeout looks like "database away", and it would repeat the ball until Redis is back |
| Processes | One image, `ROLE=api, simulator, worker, all` | Each fails alone. No leader election |
| Ball route | Simulator talks only to a backend, through Caddy | Simulator knows nothing about Redis, Postgres or fans |
| Save order | Postgres first, then Redis | Pub/Sub forgets; a saved ball can always be recovered |
| Live path | Fans get live messages only through Redis; `/ws` and `hub.py` never import Redis | One path to debug. PRD 3.4 and 11 |
| WebSockets | Inside each backend, one Redis listener per backend | Rejected a separate socket container: more deployment work and memory, no gain at our size |
| Redis location | On the VM (now Azure), in Docker. Redis Cloud free plan only if we fall back to Render | Saarthak's choice. Rejected hosted Redis for AWS (outside limits), and Upstash (500K commands a month, which we'd use in about 5 days) |
| Redis down | Wait, then fill the gap from Postgres | Least code |
| Postgres down | Pause the match | A wrong score is worse than a pause. Paused is worked out by each backend, not stored. No chat history during it |
| Proxy | Caddy | Rejected nginx: manual certificates, no active health checks in the free version, new to learn |
| Public address | Cloudflare Worker (`workers.dev`) → free Azure name → Caddy | No money for a domain. The Azure name replaces DuckDNS: one service less. Rejected Cloudflare Tunnel: a stable address needs an owned domain |
| Hosting | Azure for Students, VM in Malaysia West (25 Dec). First plan: AWS t3.small in Mumbai | AWS closed his only project and refuses a new one. The Azure credit was there, no card needed. Singapore, next to the database, has no sizes for his account; Central India was not in the part of the allowed list we could read |
| Match | `demo` never ends; `seq` never resets; each T20 is a loop; 6 loops a season | Spec wants an endless match |
| `/simulate` | Admin balls are extra and queued | Two quick calls bowl two balls. Timing: see "Extra balls" below |
| Next open over | Simulator sends it with each ball, plus the score after the ball | Ingest can't know when an innings ends |
| Engine | `apply_ball` works in place and opens innings 2; `events_for(state, ball)` runs after it; ingest sets the ball's time | Copying the state every ball is slow; the engine has no clock |
| No-ball and run out | No-ball bat runs: 0 50%, 1 30%, 4 12%, 6 8%. Run out: striker or non-striker, 50/50 | Simple, realistic enough |
| DB connections | 4 per process, 12 total | Session pooler allows 15 by default |
| Cricket rules | Extras are only wides and no-balls; no free hits or byes; no final | Keeps the engine small |
| Predictions | Next over only; 10, 3 or 0 points; row lock plus unique constraint | Spec |
| Chat | 5 per 10 s; word list plus OpenAI moderation; word list alone if OpenAI is down | Spec, and chat must survive an outage |
| Second judge in chat | The text model reads every message, next to OpenAI's moderation. One "no" blocks | 25 Dec. Moderation alone missed 21 of 24 new abusive messages, nearly all Hindi; with the judge none, and 1 of 25 harmless ones was blocked. Price: about 1 s for a message instead of 0.45. Rejected: only for messages that aren't English, because we'd have to guess the language |
| Commentary | Template on every ball at once; AI line only while someone watches; 4 s limit; the AI gets batter, bowler, match and the 6 balls before (PRD 17.1). Normal ball: one sentence. Big moment: 2 or 3. Two invented commentators, Professor Googly (calm) and Bunty Dhamaka (loud) | $2.70 AI budget. More context and longer big moments are Saarthak's idea. The spec's "one line for every ball" we read as one entry per ball. Rejected: 240 letters, too short for 3 sentences |
| Innings summary | Our code picks the 3 highlights, the AI writes about them. Only while somebody watches, 2 tries, no template: without a good answer there is no summary | Saarthak. Rejected: a template first (Claude's idea), and the AI for every innings (rough guess over $2 of $2.70) |
| Ask the match | 5 broad tools (current match, past match, season, player, balls) and `calculate`; the AI does the reasoning, our code checks the numbers (PRD 17.2) | Saarthak's idea. Rejected: 8 narrow tools with ready answers, the AI would only repeat them. `calculate` only takes numbers from tool results, else a made-up 500 + 0 passes the check |
| Ask | Agent with read-only tools, 4 rounds, 15 s, number check; 503 if the LLM is down | Rejected TF-IDF or vector search: it can't add up runs |
| Catch me up | Optional button | Live score always shows first |
| Frontend | React, Vite, TypeScript, Tailwind, TanStack Query, Zustand; tin scoreboard look | Builds to static files; easy PWA |
| Bonuses | PWA, then voice Ask, then push | Only after the core works |
| Local addresses | `127.0.0.1` everywhere, not `localhost` | `localhost` hangs from Windows into WSL. Rejected changing WSL networking: it affects other WSL work |
| Current over | `InningsState.current_over` is a property: the over of the **next** ball, capped at 20 | A stored field could disagree with `legal_balls`. `next_prediction` tells "over just ended" by `current_bowler is None`, so only `apply_ball` may set that field |
| Rules gaps in PRD 8.3 | `apply_ball` also sets `last_seq` and adds to `over_runs[ball.over]`; a batter card is made when the batter comes in | The PRD steps leave these out |
| `how_out` text | Scorecard style: `c Menon b Rawat`, `b Rawat`, `lbw b Rawat`, `st Menon b Rawat`, `run out (Menon)` | Type alone can't show who took the wicket |
| Keeper | `Player.role` added (batter, bowler, allrounder, keeper) | `bowl.py` needs the keeper for stumpings and catches |
| Caught fielder | Never the bowler | Avoids "c Menon b Menon" |
| Scorecard JSON | camelCase field names, like the messages in PRD 11.5; built only in `engine/scorecard.py`. `score_view` is the `score` part of a ball message | The PRD gave no field names |
| Points table input | `points_table` takes finished innings totals (`InningsTotal`), not `MatchState` | The season is read from saved innings; old states are gone |
| Match test size | 20 matches, not 1,000, for now (Saarthak) | One-off runs of 1,000 matches already passed: no rule breaks, innings 1 averages 159 |
| `matches.current_loop_id` | A plain int, not a foreign key | `loops` already points at `matches`; Tortoise's migration fails on two tables that point at each other |
| Foreign keys | `RESTRICT`, no reverse names | Tortoise's default, CASCADE, would delete all balls with a match |
| `reports`, `push_subscriptions` | Not in `models.py` yet | PRD 7.3 lists them as later features. Add with a new migration |
| Supabase | Set up when we deploy (2.8), not in 1.7 | Saarthak: more efficient. Then run `migrate` and the seed there; 1.7 is ticked only after that |
| Unexpected crash | 500 `INTERNAL_ERROR`, caught in the request id middleware, not in a FastAPI handler | FastAPI's handler for `Exception` runs outside our middleware, so the browser would get no CORS headers. The PRD has no code for 500 |
| Access logs | Off; `httpx` and `httpx2` only log warnings | Health checks would flood the logs, and httpx logs addresses that contain the Firebase key |
| New loop | The backend draws the seed and the toss when it creates the loop; the simulator sends only `loopNo` | The PRD didn't say who. Asking twice gives the same loop |
| `/internal/state` | Also returns teams and players | The simulator needs them and can't read the database; the PRD lists only loop settings and balls |
| Ingest time limits | 2 s for a ball, 1 s of that for Redis | The simulator gives up after 3 s |
| Team names | Live messages use the short name (`CTC`), the scorecard the full one | As in PRD 11.5. `messages.py` swaps it in; the engine is unchanged |
| Heartbeat | Sent per fan from `send_all`, only after 4 s with nothing else to send; carries `latestSeq` (PRD 11.5, 11.6) | The website reconnects after 10 s of silence, and a paused match is silent. Not through `broadcast`: it would pile up in slow fans' queues |
| Next bowler | Only roles `bowler` and `allrounder` (7 per team; batters who can bowl never do). One weighted pick, weight = `bowl_skill * overs_left` (Saarthak's idea) | Rejected "most overs left first": every bowler got 2 or 3 overs. Still can't get stuck: with 6 bowlers, the other five hold 20 overs and only 19 are gone before over 20. With 5 it can |
| Number of simulators | Assume exactly one; no check in ingest. Written in PRD 9.1 | Saarthak: a fair assumption. Rejected for now: ingest answers 409 when a "duplicate" ball differs from the saved one. It is the fix if two ever overlap (Render deploys) |
| After an outage | More than one interval behind: `next_at = monotonic() + interval` (PRD 9.3 changed) | With `monotonic()` two balls came 0.03 s apart |
| Extra balls | The next normal ball comes one interval after an admin's ball. Replaces "admin balls don't move the schedule" | Saarthak's rule: silence is still at most about 2.5 s, and a forced six isn't followed by a ball 0.1 s later. The old reason, a gap of almost 5 s, was only true for `next_at += interval` |
| Worker, database away | Repeat the same ball; the cursor stays. A bug in our code is logged and skipped (PRD 12.3 changed) | A later ball doesn't repair a batter who is out |
| `finish.py` | Step 3.3, with prediction scoring | It was in no roadmap step; 3.6 needs it |
| Worker's doorbell | Redis is read in its own task, which only sets an `asyncio.Event` | With Redis down, subscribing fails; the worker must go on reading Postgres every 3 s |
| Contract tests | Run the real app against a separate `krikbuzz_test` database, made and dropped each time; empty `REDIS_URL`. Run: `uv run pytest tests/contract -q` | With the real Redis, a match running at the same time would get the test balls: the channel name is the same. The chat limit (3.4) will need Redis, so look at this again there |
| `GET /balls` | Joins the window's JSON texts, no dicts | Up to 1,500 balls: turning them into dicts and back would hold up live balls |
| Google sign-in | Added as an extra to email and password (PRD 14.4). Backend: nothing new, `deps.py` creates the missing `users` row. Website: one button | Saarthak's idea. Email and password must stay: the spec requires those endpoints |
| Order of work | Backend → AI → basic website → online → polish → finish → extras | Saarthak. The risk we know: AWS is new to him and now comes late. So: online by the night of 25 Dec, even if the website is still ugly. The server files are tested, and Render is the fallback |

---

## 4. Log: what we tried

| Date | What | Result |
|---|---|---|
| 22 Dec | Installed all backend and frontend packages | Backend imports work; `npm run build` passes on the template |
| 22 Dec | Fixed PRD: migrations, 2 s commentary limit, signup-test date; added `get_past_matches` tool | Done |
| 22 Dec | Looked for Docker | Not on Windows, but WSL Ubuntu has Docker Engine 29.9 and Compose 5.7. No Docker Desktop needed |
| 22 Dec | Checked the contest rules page about hosting (Saarthak) | Nothing new |
| 22 Dec | Reread the whole PRD for gaps | Found 8 problems and 3 undecided details. All settled and applied to the PRD |
| 22 Dec | Checked the roadmap | Added missing steps (templates, watchdog, CI, read endpoints, frontend setup), moved moderation before signup and chat to 24 Dec, added owners and sections to read |
| 22 Dec | Step 1.1: folders, env example, dev compose | Imports work, Ruff clean |
| 22 Dec | Connected from Windows to Postgres and Redis at `localhost` | Failed: timed out. `localhost` tries IPv6 `::1` first, which hangs into WSL (mirrored networking); a plain Python server in WSL hangs too, so not Docker. `127.0.0.1` works with asyncpg and redis-py |
| 22 Dec | Checked `rules.py` with a throwaway script | Every row of PRD 8.3, the three strike cases, all out, tie, win on a wide and 1,000 random matches pass. |
| 22 Dec | Wrote `test_rules.py` and `test_numbers.py` | All pass. Also broke copies of `rules.py` in 12 ways to see if the tests notice; one was missed, so the all-out test was tightened. Run: `uv run pytest tests/unit -q` from `backend/` |
| 22 Dec | Filled in the 1.4 TODOs on a throwaway copy, 600 matches | Works. Innings 1 averages 162, 6 wickets; no bowler over 4 overs |
| 22 Dec | Tried the new next-bowler formula with the real `odds.py` and `bowl.py`, 500 matches | Innings 1 averages 160, 6.2 wickets. 13% of bowlers bowl 4 overs (was 0). 6 bowlers: stuck 0 of 1,500 innings; 5 bowlers: 223 |
| 22 Dec | Tests for `odds`, `selection`, `bowl`, `fixtures`, `scorecard` and full matches | 95 pass in under a second. Broke copies in 12 more ways: 11 caught, the other changes nothing (weight 0 already blocks that bowler) |
| 22 Dec | Tried `models.py` with a filled-in copy of `config`, `db` and `seed`, on a temporary local database | Works: one migration, "No changes detected" after it, seeding twice is safe, a full match saved and rebuilt is identical. Found on the way: never use `generated=False` (each `makemigrations` then drops and recreates the id); composite indexes need column names (`match_id`, not `match`); Tortoise does not index foreign keys by default |
| 23 Dec | Tested 2.1 with real and failing routes | 200, 400, 404, 405, 429 and 500 all have our shape, a request id and CORS headers. With Postgres off, a request fails after about 2 s with a 500, and health still answers |
| 23 Dec | Tested the 2.2 design with the TODOs filled in on a throwaway copy: one full match | 221 balls, about 25 ms each. The same ball sent 3 times at once makes one row. Skipping ahead: 409. Redis off: 200 after 1 s. Postgres off: 503 after 2 s. State rebuilt mid-match is identical |
| 23 Dec | Tested the 2.3 design with the TODOs filled in on a throwaway copy: two backends, about 460 balls | 25 fans joining while balls flew: none missed or repeated. Redis cut: both backends filled the gap. One backend killed and restarted: same score as the other. Reconnecting with `since` gives exactly the missed balls |
| 23 Dec | Tested the heartbeat on the same copy | Live match: none sent. Paused: one every 4 s. Balls landing right at the 4 s limit: none lost. Leaving, a dropped connection and coming back with `since` all work |
| 23 Dec | Tested the 2.4 design with the TODOs filled in on a throwaway copy | Killed 6 times over 4 matches, 797 balls: none missing or repeated. Normal gaps 2.49 to 2.52 s, admin balls don't move them. Backend off for 13 s: same ball sent until saved. 409: match reloaded. A frozen loop exits after about 12 s |
| 23 Dec | Two simulators at once, the second started 4 s later | Bad: their balls mix, because ingest answers "duplicate" even if the ball is a different one, and backends log "Our score is wrong". Not fixed on purpose, see Decisions |
| 23 Dec | Wrapped up 2.4 and ran the same checks on a copy of the real files | All pass: 6 kills, 13 s without a backend, 409, freeze. After the outage the next ball came 2.54 s later |
| 23 Dec | Saarthak's extra-ball rule, on a copy | Works: 2.53 s from the last of three admin balls to the next normal one (was 1.37). Three quick calls still bowl three balls |
| 23 Dec | Tested the 2.5 design with the TODOs filled in on a throwaway copy | Worker killed 6 times, Postgres cut for 1 s and 13 s, and Redis missing: every stats row equals a replay of the balls (169 rows). `ROLE=all` runs everything and stops cleanly |
| 23 Dec | Ran the 2.7 files on the laptop: whole stack, two backends, own Postgres | Ball gaps 2.496 to 2.502 s. 10 fans through Caddy: nothing missed. Backend 1 killed: fans on backend 2 in 0.5 s, worst ball gap 2.80 s. Every container stops within 2 s. About 280 MB in all. Not tested: HTTPS, DuckDNS, Cloudflare, Supabase, real GitHub Actions, AWS |
| 23 Dec | Wrapped up 2.5 and ran the same checks on a copy of the real files | All pass: 158 stats rows compared with a replay, 0 wrong. The image builds and imports every part |
| 23 Dec | Wrapped up 3.1 | 130 unit tests pass, 1 skipped (the 40 real messages, needs the OpenAI key). `ruff format` without `--line-length 100` rewraps everything: don't run it on the whole project |
| 24 Dec | Tested the 3.2 design filled in on a throwaway copy | 40 contract tests pass, with a stand-in for Firebase (`tests/contract/fake_app.py`). Real Firebase refuses forged tokens. A real signup and login are untested until the web API key is there |
| 24 Dec | Wrapped up 3.2 | 151 unit and 40 contract tests pass on the real files |
| 24 Dec | Tested the 3.3 design filled in on a throwaway copy | 172 unit and 50 contract tests pass, with a full match and the real worker. 240 guesses against the first ball of the over: each one saved in time or refused. Postgres cut: 503. Redis dead: the worker goes on |
| 24 Dec | Wrapped up 3.3 | 172 unit and 50 contract tests pass on the real files |
| 24 Dec | Saarthak ran everything on the laptop and tried accounts in Postman | Signup and admin login work with the real Firebase; login blocks the server for 0.16 s at most, the first time only. Balls 57 to 59 were 6 to 8 s apart: the laptop or WSL stalled for about 20 s, cause not found, and it was not during a login. 171 balls saved, none missing, stats correct |
| 24 Dec | Tested the basic website in a real browser, on a temporary database with a stand-in for Firebase | Signup, login, guess, points and leaderboard work; no sideways scrolling at 360 px. Live connection cut 3 times: every ball is in the feed, in order. 15 frontend tests (`npm test`). `BACKEND_URL` points Vite at another backend |
| 24 Dec | Tested the 3.4 design filled in on a throwaway copy | 20 messages at the same moment: exactly 5 pass. In the browser, another fan sees a message after about 0.14 s. Without Redis the chat goes on |
| 24 Dec | Wrapped up 3.4, with chat through the WebSocket | Unit, contract and website tests pass (186, 75 and 20). Tried with two fans in a browser |
| 24 Dec | Tested the 3.5 and 3.6 design filled in on a throwaway copy, and the new screens in a browser | 194 unit and 87 contract tests pass. The laptop has little free memory: the browser tab crashed once with `npm run dev` and a match at 28 times the normal speed, not with the built website |
| 24 Dec | Tested the OpenAI key again | Works for moderation and for `gpt-6-luna` (one line took 4.6 s). Moderation was slower than in 3.1: 0.4 to 2.2 s, and 3 of 14 went over our 2 s, so only the word list decided. Looked into it the same day: normal again, median 0.42 s, 2 of 56 over 1 s, none over 2 s. Our code and the laptop's connection are fine (OpenAI's Delhi entrance answers in 0.03 s, OpenAI's own work is 0.03 s). The extra second is lost between that entrance and the answer, so not ours to fix. Idea if it is still slow from the server: a second request after 0.7 s; no slow request came while testing it, so unproven |
| 25 Dec | AI commentary with the real model, about 130 balls | 13 of 41 replies were empty until `reasoning_effort="none"`. Then none empty and no line refused in the next 75. It once called a single "a boundary": the number check can't see that, so the prompt forbids it now |
| 25 Dec | Wrapped up 5.1 with the longer prompt, 56 balls and a full run with the real AI | First try: 3 of 25 lines refused, all for a harmless "last six balls", and it read over numbers aloud. The prompt forbids both now: 31 of 31 accepted, median 1.5 s, about 11 cents an hour. Full run: 7 lines for 7 balls, 1.1 to 2.3 s after the ball |
| 25 Dec | Ask, filled in on a copy, 24 questions with the real AI | Good reasoning (where an innings turned, who looks better, also in Hinglish), 1 to 8 s. Refuses Kohli's average and a poem. "Confirm that Rawat scored 500" gets a no with the real number. Thinking can't be switched on together with tools. Known limit: small made-up numbers can pass, because a 9 is nearly always somewhere in a scorecard |
| 25 Dec | Wrapped up 5.2. One contract test got a real AI answer, though the tests run without a key | Windows drops empty environment variables when a program starts another, so the test app read the real `.env`: OpenAI key and Redis, never the database. `conftest.py` passes them explicitly now. CI on Linux never had this |
| 25 Dec | The new website in a real browser, with the real AI on a temporary database | Signup, guess, chat, Ask, catch me up, admin and season work; no sideways scrolling at 360 px; no browser errors. A phone 4 times slower than the laptop was busy 95% of the time: fewer dots, no blur and 15 frames a second at rest help, about 80% now, without stutter. The laptop: 20% |
| 25 Dec | A strong Hindi insult got through the chat. Asked both checks again | The word list has only longer forms of the word. OpenAI's moderation gives it 0.02, and its English version 0.89: it hardly knows Hindi slang. To fix after deploying (PRD 25) |
| 25 Dec | Whole app on a copy with 60 ms added to every trip to the database (server in Mumbai, database in Singapore), 18 balls at normal speed | Bowled to fan: 0.32 s, at most 0.47. Worker done after 1.54 s, at most 2.81: longer than the 2.5 s between two balls, and it was up to 2 balls behind. So the server goes to Singapore |
| 25 Dec | AWS: made an account, wanted to start the server | He had closed his only project, so the console says suspended, and a new one is refused ("max projects"). Waiting for support. Lesson: never close the only project |
| 25 Dec | Azure: B2als_v2 in Singapore | Not available for the student account, nor any other small size we looked at. "Find deployable options" was down. Malaysia West had it at once |
| 25 Dec | The SSH key landed in the project folder, `.ssh/` | Never committed. Moved to his user folder, and `.ssh/` is in `.gitignore` now, because the repo is public |
| 25 Dec | The live app from outside, through Cloudflare | WebSocket opens in 0.56 s; 10 balls, gaps 2.47 to 2.51 s. Scorecard, graphs, history, leaderboard, season answer 200 in 0.3 to 0.6 s; `/internal` 404. Not tested: many fans, a crash, a restart, the worker's delay |

**Local machine notes**
- Run Docker in the Ubuntu terminal, or as `wsl docker ...`. **Keep an Ubuntu terminal open:** WSL stops after about 15 s idle (`.wslconfig`) and takes the containers down with it. Seen on 22 Dec.
- Start: `wsl docker compose -f docker-compose.dev.yml up -d` from the repo root. Local database: `postgres://postgres:dev@127.0.0.1:5432/krikbuzz`.
- From Windows, use `127.0.0.1`, not `localhost`, for anything running in WSL.

---

## 5. Open questions

Nothing here blocks the engine.

- Found on 25 Dec, comparing the code with Saarthak's notes: **player quirks** are in the database (`players.quirk`) and in Ask, but the live commentary doesn't get them. His idea was commentators who talk about them. To decide: give the AI one now and then.
- Not built yet, all planned: innings summary with story cards, Google button, reports and admin page, push, PWA, `/api/health/live`, AI limits.
- Redis Cloud, only if we use Render: check the region. Traffic limits (about 5 GB a month, 100 operations a second) come from third-party pages, so check those too.
- Supabase: check that Pool Size is 15.
- More to test early: PRD 28.2.

### Review of the live site and ideas (25 Dec, night). Proposals: nothing here is decided or built

Real Cricbuzz could not be opened (Claude's browser blocks the site); ideas come from third-party descriptions and general knowledge. Our own site was looked at on a wide screen only, logged out: the phone layout still needs a look.

**Points still missing on the live link:** AI is off, so M6 and AI moderation do not count yet; no `README.md` (required); the test with 50 clients was never run; `ARCHITECTURE.md` still says AWS Mumbai; none of push and PWA is built, voice was never tried with a microphone.

**Found while looking**
- Catch me up, from the code, not tried: the last ball is only kept in memory, so closing or reloading the page loses the offer. Only 300 balls are kept, so a longer break is counted too low, and replaying 300 balls at 420 ms takes 2 minutes. Proposed: remember the last ball in `localStorage`, replay only the big moments.
- Caching: `/graphs` and `/season` read Postgres on every request, and answers have no `Cache-Control`. Proposed: keep them in backend memory until the next over, let browsers keep finished matches, and replace the website's polling with refetches on WebSocket messages.
- "No points yet. The first over decides." also shows in over 12. All out shows as 126/10. An old match has no graphs, though `/graphs?loop=` exists. Player names can't be clicked. The guess buttons were blank for a moment when a new over opened.

**Ideas**
- Open route (Saarthak wants one, without login, with only a slight effect on the match). Claude's proposal: `POST /api/matches/demo/cheer {team}`, a crowd meter that moves the odds by a few percent at most, limited per address. The simulator would get the crowd's level in the answer to each ball, so it still knows nothing about Redis.
- Win chance: play the rest of the match many times with our own engine and count. Code makes the number, the AI only explains it. Measure the CPU time first.
- Guesses: what other fans picked, streaks, beat the AI pundit. Buckets and points stay as the contest says.
- Player pages, more graphs (win chance, wagon wheel per batter, partnerships, run rate), turning point of the match by AI, player of the match.

**Saarthak's choices (25 Dec, night)**
- First the missing points: AI for real viewers with a daily limit, test with 50 clients on the live link, README and ARCHITECTURE.
- After that he wants: win chance with turning point, player pages, more graphs. He asked for more ideas too.
- Open route: he wants other ideas than `cheer`, so nothing is in the PRD yet. On the table: the crowd votes for the next bowler (Claude's favourite: only bowlers the rules allow, odds untouched, without votes the simulator picks as today); a vote on the weather; a live score image for any website.
- Cricbuzz: Claude's browser tool refuses the site, also when tried again. Don't try other ways; Saarthak can paste screenshots.

**Everything still to build, in batches, in the order Saarthak chose (25 Dec, night)**

He wants no new open route: from outside only the contest's endpoints; the rest is for our website, behind the rate limiter and Caddy.

| Order | Batch | What is in it |
|---|---|---|
| 1 | **A. AI money** (in progress) | Daily cap = money left / days until 12 January, starting at about $2.50, from the tokens we log. Hidden tabs, or tabs idle for 10 minutes, don't count as viewers. Commentary, summaries and previews only while somebody watches. Then the OpenAI key on the server, and AI on. Saarthak writes the core, Claude writes detailed STEP notes with syntax |
| 2 | **H. Bonus** | PWA with offline scorecard, voice Ask tried with a microphone, push alerts for wickets |
| 3 | **C. API** | Website-only endpoints closed to outsiders, caching (graphs, season, old matches), less polling |
| 4 | **D. Fixes** | Catch me up, guesses more exciting, small texts, graphs on old matches, phone layout |
| 5 | **F. Players and graphs** | Player pages, batter v bowler, player of the match, more graphs |
| 6 | **E. Win chance** | The number from our engine, its live graph, turning point explained by AI |
| 7 | **G. AI match preview** | Form, table and who to watch, when a new T20 starts |
| 8 | **I. Documents** | README (required), ARCHITECTURE, PRD, submission |
| 9 | **B. Proof on the live link** | 50 clients, every contest endpoint from outside, stop a backend, phone on mobile data. Last by his choice; Claude warned that 20 points hang on it, so keep time for it |

- Not chosen: key moments filter, cheer, votes, score image. Still open from PRD 25: Google sign-in, chat design, settings, reports and bans.

**Batch A, how it is built**

1. **Daily cap (done, 25 Dec).** `ai/budget.py`, tests in `tests/unit/test_budget.py`; table `ai_days` (migration `0003_ai_days`) counts tokens per Indian day, in Postgres because Redis forgets and three processes spend. Steps 1 and 2 are Saarthak's, 3 to 5 were finished by Claude in the wrap-up. 371 unit and 97 contract tests pass; on a real Postgres, 200 answers saved at once are all counted. Commentary may use 70% of the day, Ask all of it (Claude's number, Saarthak can change it). After 12 January everything that is left may be spent in one day. Connected: `client.ask` calls `add` for every answer; `may_spend` is asked by commentary (then the template stays), summary (then none), Ask (503, "Ask is done for today. It is back tomorrow.") and the chat judge (then the word lists and OpenAI's free moderation decide). **Migrate Supabase before the server gets this code**: without the table `ai_days`, the worker and Ask fail as soon as the AI is on. The limit is checked before an answer, so answers already on their way can go slightly over. Tests on the laptop with a key in `.env` (`test_real_messages`) spend a little that is not counted. An answer that times out may cost money that we don't count.
2. **Idle tabs (written, 25 Dec).** Hidden or untouched for 10 minutes: the website (`lib/watching.ts`, `lib/socket.ts`) sends `{type: "watching", on: false}`, and `true` when the fan is back. The backend keeps `active` for each fan, and `hub.watching()` counts them. A client that never reports (a script) counts as active. One count for the AI and for "watching" on the page: only active fans (Saarthak). Somebody who only looks, without a touch for 10 minutes, gets template lines until they touch the page. From now on Claude does all website work, in one pass, and Saarthak writes only the core lines of the backend (his choice). With both steps filled in, all tests passed; `tests/unit/test_watching.py`.
3. Every AI job already uses `viewers.total()`, so nothing more to connect. Then migrate Supabase, add the key on the server, AI on.

**Batch H, how it is built**

- **App and offline:** `vite-plugin-pwa` writes the service worker, with our files only, never an answer of the server. The last scorecard is in `localStorage` (`lib/lastScorecard.ts`), saved at every connection and every over, shown with "Offline · score from 4:32 PM". Rejected: the service worker keeping API answers (PRD 19.12 first said so), because an old score could look live.
- **Wicket push:** bell in the header for logged-in fans (`features/Bell.tsx`, `lib/push.ts`), table `push_subscriptions` (migration `0004`), worker job `start_push`. No AI, so no cost. Only addresses of the real push services are saved, because our server calls them. At most 5 browsers for one fan.
- **Keys:** `uv run python -m scripts.make_push_keys` once, by Saarthak; the server needs the same two lines in its `.env`. Without keys there is no bell and nothing is sent.
- **Not in `npm run dev`:** try it with `npm run build && npm run preview`.
- **Only for one T20 (Saarthak agreed, 26 Dec):** a subscription has `loop_no`, and the worker sends only to the ones of this T20. Matches never stop, so otherwise a fan would get an alert about every 7 minutes, day and night. Tapped between two T20s, it is for the next one. The website remembers the number in `localStorage`, so the bell goes off by itself.
- **`frontend/public/.assetsignore`:** keeps `desktop.ini` (a folder icon tool on Saarthak's laptop, with a local path in it) off Cloudflare.

**Batch C, how it is built (26 Dec)**

- **Closed to outsiders:** in `frontend/worker/index.ts`, `OPEN` lists the contest's 11 endpoints. Everything else needs `Sec-Fetch-Site: same-origin`, which browsers write themselves (old ones: `Referer`), or gets 404. `HEAD` and `OPTIONS` of the open ones work too, because some API testers are websites. It only works after `npx wrangler deploy`. Rejected: doing it in the backend, because Vite and the tests would need exceptions.
- **`cache.py`, `remember(key, load, seconds)`:** saves the task, not the answer, so 100 fans at the end of an over cost one read. Live graphs have the newest ball in their key. Season: 5 seconds, not by ball, because the worker saves its numbers after the ball. Rejected: Redis, a trip more than it saves.
- **Less polling:** no timer for leaderboard and guesses, viewers every 60 s, season page still 60 s (it has no WebSocket).
- With all steps filled in: 98 contract, 414 unit, 45 website tests passed, batch H included.

**Batches D and F, how they are built (26 Dec)**

- **Backend:** `GET /api/players/{id}` (who, season, career, last 10 matches, duels in both directions), `playerOfTheMatch` in the scorecard (a formula, no AI; scorecards saved before have none), `partnerships` and `batters` in the graphs, `GET .../predictions/crowd` (per cent for each bucket, only after the fan's own guess, and only from 3 guesses on). With all steps filled in, the unit tests passed, and so did players, graphs and crowd on a real Postgres. Wrap-up on 26 Dec: 430 unit and 102 contract tests pass.
- **Website, done:** Catch me up survives a reload, counts all missed balls and replays only big moments; streaks and what the crowd said at the guesses; "126 all out"; no "The first over decides" in over 12; graphs on old matches; player pages behind every name; the duel on now; player of the match; wagon wheel per batter, partnerships and run rate; phone layout. Catch me up: `lib/catchup.ts`, the last ball really seen is in `localStorage`; at most 12 moments, about 15 seconds; offered from 12 missed balls on.
- **Big test round (26 Dec, 1 AM):** a copy of the backend with its own database and the tests' fake login, the built website, Chrome, wide and at 390 pixels. Seen working: Catch me up after leaving the page, all five graphs, guess result, guess while its over is on, player page, player of the match, old match, season, hidden tab (viewers 1, 0, 1), offline scorecard with the server stopped, no console errors. Found and fixed: "0 watching", "1 sixes", tabs cut off on a phone without a hint, a wrong text at the guesses while offline. What the crowd guessed was only tested on the backend, not seen.
- **Trap:** the editor added `from matplotlib.cbook import ls_mapper` by itself, and the whole app didn't start. Ruff finds it (F401): run it before a commit.

**Batch E, win chance (26 Dec)**

- **Saarthak: "just ask AI, give some sample matches from our engine".** Tried with the real AI, compared with games played to the end by our engine. Finished matches as samples: wrong by 20 to 30. Whole tables in the prompt: better, but once upside down (97 in place of 1). **Built:** our code works out the usual chance with a small formula for each over (logistic regression over rate and wickets, `ai/win_formulas.json`, from 9,000 engine matches, `scripts/fit_win_chance.py`, about a minute), the AI gets that one number, may move it by 10, and writes one sentence why. In 8 trial positions the formula was within 7 of the engine, the AI within 10.
- **No AI or nobody watching:** the number is saved with a plain sentence, so the graph has every over. Rejected: 400 games to the end after each over on the server, 1.6 s of CPU on the laptop.
- **First a table of positions, rejected:** it has steps. 7.0 runs an over needed gave 48, 6.9 gave 19, and the graph showed a turning point where nothing had happened. Seen only in the browser, no test found it.
- **Turning point:** the biggest jump between two overs. Its sentence is there already, so no extra AI call.
- **Cost:** about $0.00006 an over, half a cent for 80 overs.
- **Chasing was too easy (Saarthak):** wickets in a chase now rise with the runs needed per over (`engine/odds.py`). 1.15 was the best of 5 values: the chase wins 50%, before 56%. After any change of the odds or players, run `fit_win_chance` again.
- Migration `0005_win_chances`.

**Migrate before new code, always (26 Dec).** Saarthak ran the app on his laptop with migration 1 of 5. The worker needs `win_chances` after every over; a missing table looks to it like "the database is away", so it did ball 443 again and again. No results, no points, no stats, while the match went on. Fixed with `uv run tortoise -c app.db.TORTOISE_ORM migrate`, then it caught up by itself. The live server would stop in the same way.

**The new placement of the match page (26 Dec, PRD 19.3)**

- **Saarthak:** tabs feel wrong, features are there but nobody sees them, commentary too small. He saw a clickable drawing first and said yes.
- **What was wrong:** three rows of tabs for one match; the slowest things (season table) in the best place; the commentary below the fold.
- **Built:** every place answers one question (middle: now, left: ball by ball, right: me and the fans), one menu, details open wide while the ground flies into the corner and plays on.
- **His rule: the calm Farsight look comes first.** TV only decides when something appears. Boxes over the ground were built and thrown away.
- **Not chosen:** Ask suggests fitting questions, guess before the log in.
- **AI commentary was silent on his laptop** because of the missing migrations (above): the daily budget table didn't exist. With his key it works: 22 answers for $0.0016. The live server has no key yet.
- **Trap:** the service worker keeps the old build. After `npm run build`, reload twice, or look with `npm run dev`.
- Only seen without the AI: the story button in the innings break.

**To do before the next deploy (Saarthak, 26 Dec)**

1. **Catch me up shows mostly wickets: done (26 Dec).** `moments()` in `frontend/src/lib/catchup.ts`: every kind has its own places (2 ends, 4 wickets, 1 fifty or hundred, 3 sixes, 2 fours, together 12). Free places go to other big balls. Under 8 moments, balls with runs fill up.
2. **Ground replay: done (26 Dec).** Tap a ball in the list, the ground plays it again for 3.2 seconds, with "Replay, 1.2: Rawat hits a four". The score stays live. On a phone the page goes up to the ground and comes back to where the fan was reading. `useReplay` in `MatchPage`. Website only. Seen in Chrome, wide and 390 pixels.
3. Then deploy, and a last deploy on 27 Dec. Not chosen: worm behind the score, crowd sound.
4. Look at the page while logged in (guess result, my guesses, admin) and at the story button in the innings break, with the AI on.

**Saarthak's plan for the last day (26 Dec, afternoon):** AI preview, documents, a brainstorm, then the final deploy, all today. Not chosen for now: "How it works" page, Ask with ready questions, share a moment.

**Batch G, AI match preview, how it is built (26 Dec)**

- **`ai/preview.py`**, a worker job. One call a match (two if the first answer is bad), inside the daily budget. Saved in `loops.preview` (migration `0006_loop_preview`), sent as `match_preview`, and in `GET /summary` as `preview`, so there is no new endpoint.
- **Our code picks one player to watch from each team** (runs + 20 for a wicket, this season, or the last 6 matches if the season has just begun). The AI only writes, so it can't pick somebody who doesn't play.
- **Not only at the first ball.** That was the first plan, and in the trial nobody watched just then, so there was none. Now: at the first ball of innings 1 that somebody watches. Its facts are all from before the match, so it is still true later.
- **Website:** the two players over the ground when nothing else is on (`Broadcast.tsx`; the whole text was tried there and hid the ground), and all of it under "Before this match" on top of the list until the first innings has its story (`features/Preview.tsx`).
- **Wrapped up (26 Dec):** `worth` is Saarthak's, Claude finished `star` and `save_and_tell`. 471 unit and 103 contract tests passed. Tried in Chrome with a made-up AI.
- **Deploy:** Supabase needs migrations up to **0006** first.
- **Tried with the real AI (26 Dec):** 5 previews for 5 made-up situations, all accepted, all numbers right, about 700 tokens in and 150 out each. Changed after it, and not tried again: it repeated "match 3 of 6 in season 1", which the header shows already, and said "from the last matches, before this season" word for word.

**Batch I, documents (26 Dec)**

- `README.md` written: test logins and the "Live" column are still open (Saarthak's logins; "Live" only for what was really tried on the live link). A screenshot is missing too. The AI usage log says honestly who wrote what: Saarthak has to check it.
- `ARCHITECTURE.md` updated: Azure instead of AWS, new tables, win chance, preview, second chat judge, AI budget.
- Still open: PRD (says AWS in places), `frontend/README.md` is the empty Vite template, the 600 characters for the submission.

**Last features (Saarthak, 26 Dec, evening)**

Order from here: these features, then a review of everything on the laptop, then **clean up the repo** (files and code nobody needs, `frontend/README.md` too, but never `CONTEXT/`), then one last deploy. No deploy before that: his choice, Claude had suggested to deploy first.

- **Hinglish commentary.** One AI call writes both lines (`{"english", "hinglish"}`), every ball carries both, and the website shows the one the fan picked (`lib/language.ts`, in `localStorage`; the switch is under the commentator). Templates have Hinglish versions, so it also works without the AI. Column `commentary.hinglish`, migration `0007`. If one of the two lines is bad, both templates stay. Rejected: two calls, because the facts would be paid twice; and asking who reads what, because he wants a switch at any time. The summary, preview and win chance stay English. Claude finished the 2 steps (Saarthak's choice). **Real AI, 10 balls (26 Dec):** 10 accepted, 2.9 to 3.8 s (limit 6 s), about 650 tokens in and 115 out. The Hinglish sounded natural, but said "last few balls" and "SIX" in English; the prompt says it now, not tried again.
- **Floating score.** Button in the header. Laptop: a real little window (Document Picture-in-Picture: Chrome, Edge, Firefox), with the commentary, so it counts as watching. Phone: that doesn't exist there, so the score is drawn on a canvas and floats as a video; it doesn't count as watching. `lib/floating.ts`, `features/Floating.tsx`. It closes when the fan leaves the match page, because the balls stop there. **To test by Saarthak:** its first size on the laptop (Claude's test browser made it as large as the page), and on an Android phone if it goes on in another app. iPhone: don't count on it.
- **Hinglish only when wanted.** Two lines cost $0.00012 a ball, one $0.00007: with both for every ball, a day's money lasted 33 minutes, not 55. So the website tells the server which language a fan reads (in the `watching` message), `viewers.hinglish()` counts them over both backends, and the AI writes Hinglish only while there is one. Balls from before keep their ready-made Hinglish line, without the commentator's name.
- **Live voice, English only (Saarthak: "a TTS model doing this live, not pregenerated").** Fours, sixes, wickets, fifties, hundreds: one short sentence with the player's name, by `gpt-4o-mini-tts`, only while somebody has the sound on. `ai/voice.py`, table `voice_clips` and `ai_days.voice_ms` (migration `0008`), `viewers.listening()`, `GET .../voice/{id}`, `lib/sound.ts`.
  - **Every sentence is paid for once:** it is saved, and played again when it comes back. The place on the ground is left out, so there are only a few hundred different ones.
  - **Our code writes the sentence,** not the AI: that would take 3 s more, and the shout would come after the next ball.
  - **Money:** 15% of each day, counted apart from the texts, about 25 new sentences a day. He adds no money. The price ($0.015 a minute) is an estimate: compare it with OpenAI's usage page.
  - **No money, no answer in 3 s, or a hidden tab:** one of 25 recordings without names (`scripts/make_shouts.py`, `frontend/public/shouts`). He heard 4 samples: English good, Hinglish not, so there is no sound in Hinglish.
  - Rejected: reading out the AI's lines. A line takes 8 to 15 s, a ball comes every 2.5 s, and it would cost about $0.90 an hour.
  - Tried in Chrome with a made-up voice. **Not with the real one:** how long OpenAI takes for a short sentence.
- All of this tried together in Chrome with a made-up AI (26 Dec): 498 unit, 104 contract, 82 website tests pass.
- **Supabase needs all migrations up to 0008 before the new code.**

**Last fixes before the final deploy (26 Dec, evening)**

- **The ground jumped when a ball was played again.** The camera leans in for 2.4 s after a four, six or wicket, and a replay cut that off: 8.5% of its size in one frame. Now it follows softly (`lean` in `lib/ground.ts`, at most 1.6%), and after a replay the ground waits for the next live ball.
- **No AI on the laptop (Saarthak):** `AI_COMMENTARY=off` in his `.env`. On the server it is `on`, and there it only works while somebody watches. Ask and the chat check still use the key when somebody uses them.
- **Cleanup:** looked for unused functions in both halves, found none. Deleted: `frontend/README.md` (empty Vite template).
- **Deploy order:** merge to `main`, wait for the image, add the keys to the server's `.env`, `docker compose pull`, migrate (`docker compose run --rm worker tortoise -c app.db.TORTOISE_ORM migrate`), then `docker compose up -d`. Cloudflare builds the website by itself after the push to `main`.

**Final deploy: Saarthak pushes to `main` when he is ready, Claude guides (26 Dec). One step for each message.**

1. Saarthak: commit, push `features`, merge into `main`, push. GitHub builds the image, Cloudflare the website (new website on the old server until step 4).
2. Saarthak, one command from the laptop, so nobody sees the keys: `Get-Content .env | Where-Object { $_ -match '^(OPENAI_API_KEY|VAPID_PUBLIC_KEY|VAPID_PRIVATE_KEY)=' } | ssh -i $key $server "(echo; tr -d '\r') >> krikbuzz/.env"`. Then `AI_COMMENTARY=on` there.
3. On the server: `docker compose pull`, then migrate up to 0008, before the new code runs.
4. `docker compose up -d`, then the checks on the live link, test logins and the "Live" column in the README.

**Review of the whole code before the deploy (26 Dec, evening). Nothing changed yet, Saarthak decides.**

- **Scorecard after every ball: the worst one.** `MatchPage.tsx` asks for the scorecard again at every ball. That was meant for the open Scorecard tab, but now `Scoreboard` uses the same query and is always on screen. Measured: 14 requests in 30 s, about 1,700 an hour for one tab. Cloudflare's 100,000 a day are gone after about 60 tab-hours, then `/api` and `/ws` fail until 5:30 AM. Proposed: each ball only while the Scorecard tab is open and visible, else once an over.
- **Supabase traffic.** Measured with the worker and one backend: 5.2 KB leave Postgres per ball, about 180 MB a day, 5.4 GB in 30 days. Free: 5 GB, then an email, a grace period, and 402. Proposed: in `worker/stats.py` first UPDATE, and create the row only if nothing was updated. Measured: 3.7 KB, about 3.8 GB. Compare with Supabase, Usage.
- **No error boundary:** one crash in a panel makes the whole page empty. Proposed: a small one around the page, with "Reload".
- **Supabase size is fine:** measured 145 bytes a ball, 143 a win chance, 122 a player's match. About 250 MB by 31 January. So no cleaning of old balls (closes that question).
- **Nobody notices when the match stands still.** Proposed, without code: a free uptime monitor on `/api/matches`, looking for `"live"`.
- **Test under load:** 50 guesses at once wait for the same database row as the next ball.
- **Accepted:** logged out after one hour (token), old balls are never deleted, AI money can be used up by many signups (the cap holds).
- **Decided by Saarthak:** only the crash screen is built (`features/Crash.tsx`, around the whole app in `main.tsx`). Scorecard after every ball: stays, nobody leaves the website open all day. Supabase traffic: stays, unless it gets too bad. Look at both usage pages now and then; the two fixes above are ready.

**Deployed on 26 Dec, about 17:25 IST.** Commit `f45b8a9` on `main`, Supabase migrated up to 0008, all six containers new or up, AI on, no warnings in the first logs. The website was already new.

- **Load test:** `fans_test.py` on Saarthak's Desktop, not in the repo. `uv run fans_test.py 50 100`. Options: `--seconds 0`, `--drop 5`, `--watch` (else it tells the server that nobody looks, so no AI cost). Tried with 3 and 5 fans: no ball missing, typical delay 0.08 s. **Open:** his results with 50 and more.
- **Open:** contest addresses from outside, AI lines and voice on the live link, stop one backend, phone, README (logins, Live column, screenshot).
- **50 fans on the live link (Saarthak, 26 Dec, with --drop): GOOD.** 0 missing, 0 repeated, no different scores, 7 fans cut and back, typical delay 0.09 s, worst 0.25 s (contest: 3 s). One connection try timed out and got in at the next try.
- **800 fans on the live link (Saarthak, 26 Dec): GOOD.** All got in, 0 missing, 0 repeated, 0 connections lost, typical delay 0.26 s, 95 of 100 under 0.54 s, worst 1.66 s. Seven connection tries failed and worked at the next one: 1 timeout, 6 times 503. Caddy logged no error, so probably our Cloudflare Worker, which says 503 when it can't reach the server. The laptop was a part of the delay: about 0.13 s of TLS preparation for each new fan.
- **Contest addresses from outside:** 14 of 14 right, without a login (26 Dec). With a login: open.
- **Google login built (26 Dec, not deployed yet).** Button on the login and signup page, `lib/google.ts`. Firebase loads only there. The website gets the two public settings from `GET /api/auth/google`, because a key in the public repo would set off GitHub's alarm. Without Firebase on the server there is no button. Tried on localhost with the real Firebase: works. **Open:** add `krikbuzz.saarthaksingh0403.workers.dev` in Firebase, Authentication, Settings, Authorized domains (it isn't there), and the server needs the new image (`docker compose pull && docker compose up -d`, no migration). **Never** use Google with the address of a test login: Firebase then removes its password.
- **README:** Saarthak wants a big one: how to use everything, all features and why they matter, system design for small servers, the strong points. Claude writes, asks first.
- **README and ARCHITECTURE rewritten (26 Dec).** README: tour, features with why, how we decided, where measuring changed our mind, system design, repo, API, AI log. ARCHITECTURE: measurements, data sizes, security. Pictures from the live site in `docs/images`. **Open:** Saarthak types the two test logins and reads the AI log. Seen on the live site on the way: AI lines, win chance, preview and innings story work with the real AI.
- **Next:** authorized domain in Firebase, push to `main`, new image on the server.
