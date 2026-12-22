# HANDBOOK

Our working memory. Read this first in every session. `docs/PRD.md` says what to build; this file says where we are, what we decided and why, and what we tried.

**Rules for this file:** short entries, newest last in the logs, no secrets or personal details (the repo is public).

---

## 1. Where we are

**Updated:** Tue 22 Dec 2026

| | |
|---|---|
| **Done** | Discussion, PRD, ARCHITECTURE. Backend and frontend initialized with packages, no app code |
| **Now** | Saarthak is proofreading the PRD one last time: sections 0 to 3, 8, 10, 11, 25 |
| **Next** | PRD 25, step 1.1 (Claude: folders, `.env.example`, dev compose), then 1.2 (Saarthak: `types.py`) |
| **Not committed yet** | `backend/`, `frontend/`, `HANDBOOK.md`, edits to `docs/PRD.md` and `CLAUDE.md` |

**Dates:** submit Sun 27 Dec, aim for 8 PM (deadline 11:59 PM IST). Link stays up until 31 Jan 2027. Day-by-day plan: PRD 25.

---

## 2. Project in short

Live cricket match centre with AI, for India AI Open Round 2 (AccioJob). The spec is the HTML page in `CONTEXT/` (git-ignored) and must be followed exactly.

Simulator → Caddy → one backend → **Postgres, then Redis** → both backends → fans. A separate worker reads balls from Postgres for stats, points, commentary and summaries.

**Who writes what:** Saarthak writes the core. Claude guides, reviews, and writes agreed boilerplate. Working rules: `CLAUDE.md`.

---

## 3. Decisions

Full detail is in the PRD. This table keeps the reasons and what we rejected.

| Topic | Decided | Why, and what we rejected |
|---|---|---|
| Backend | FastAPI, Python 3.12, uv, Tortoise ORM | Saarthak's pick |
| Migrations | Tortoise's built-in commands | Aerich removed: Tortoise 1.2 has its own |
| Database | Supabase Postgres, Mumbai, session pooler 5432 | Survives if the VM dies. The 6543 pooler breaks asyncpg prepared statements |
| Auth | Pure Firebase; admin by custom claim, set once by script | No password storage. Roles never change |
| Processes | One image, `ROLE=api, simulator, worker, all` | Each fails alone. No leader election |
| Ball route | Simulator talks only to a backend, through Caddy | Simulator knows nothing about Redis, Postgres or fans |
| Save order | Postgres first, then Redis | Pub/Sub forgets; a saved ball can always be recovered |
| Live path | Fans get live messages only through Redis; `/ws` and `hub.py` never import Redis | One path to debug. PRD 3.4 and 11 |
| WebSockets | Inside each backend, one Redis listener per backend | Rejected a separate socket container: more deployment work and memory, no gain at our size |
| Redis location | On the AWS VM, in Docker. Redis Cloud free plan only if we fall back to Render | Saarthak's choice. Rejected hosted Redis for AWS (outside limits), and Upstash (500K commands a month, which we'd use in about 5 days) |
| Redis down | Wait, then fill the gap from Postgres | Least code |
| Postgres down | Pause the match | A wrong score is worse than a pause. Paused is worked out by each backend, not stored. No chat history during it |
| Proxy | Caddy | Rejected nginx: manual certificates, no active health checks in the free version, new to learn |
| Public address | Cloudflare Worker (`workers.dev`) → DuckDNS name → Caddy | No money for a domain. Rejected Cloudflare Tunnel: a stable address needs an owned domain |
| Hosting | AWS t3.small, Mumbai, on free credit | Half a day at most on 23 Dec, then Render instead |
| Match | `demo` never ends; `seq` never resets; each T20 is a loop; 6 loops a season | Spec wants an endless match |
| `/simulate` | Admin balls are extra, queued, and don't move the schedule | Otherwise the gap between balls could pass the spec's 3 s |
| Next open over | Simulator sends it with each ball, plus the score after the ball | Ingest can't know when an innings ends |
| Engine | `apply_ball` works in place and opens innings 2; `events_for(state, ball)` runs after it; ingest sets the ball's time | Copying the state every ball is slow; the engine has no clock |
| No-ball and run out | No-ball bat runs: 0 50%, 1 30%, 4 12%, 6 8%. Run out: striker or non-striker, 50/50 | Simple, realistic enough |
| DB connections | 4 per process, 12 total | Session pooler allows 15 by default |
| Cricket rules | Extras are only wides and no-balls; no free hits or byes; no final | Keeps the engine small |
| Predictions | Next over only; 10, 3 or 0 points; row lock plus unique constraint | Spec |
| Chat | 5 per 10 s; word list plus OpenAI moderation; word list alone if OpenAI is down | Spec, and chat must survive an outage |
| Commentary | Template on every ball at once; AI line only while someone watches; 2 s limit | $2.70 AI budget |
| Ask | Agent with read-only tools, 4 rounds, 15 s, number check; 503 if the LLM is down | Rejected TF-IDF or vector search: it can't add up runs |
| Catch me up | Optional button | Live score always shows first |
| Frontend | React, Vite, TypeScript, Tailwind, TanStack Query, Zustand; tin scoreboard look | Builds to static files; easy PWA |
| Bonuses | PWA, then voice Ask, then push | Only after the core works |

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

**Local machine notes**
- Run Docker in the Ubuntu terminal, or as `wsl docker ...`. Keep that terminal open: WSL can stop when idle.
- Not tested yet: running a container, and reaching it from Windows at `localhost`.

---

## 5. Open questions

Nothing here blocks the engine.

- Redis Cloud, only if we use Render: check the region. Traffic limits (about 5 GB a month, 100 operations a second) come from third-party pages, so check those too.
- Supabase: check that Pool Size is 15.
- More to test early: PRD 28.2.
