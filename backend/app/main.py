"""The web app. Every route is added here.

Run it from backend/:  uv run uvicorn app.main:app --reload
  app.main  = this file
  :app      = the variable called app, below
  --reload  = restart when a file is saved
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.admin.routes import router as admin_router
from app.admin.routes import simulator
from app.ai.routes import router as ask_router
from app.auth.routes import router as auth_router
from app.bus import bus
from app.chat import rate_limit
from app.chat.routes import router as chat_router
from app.db import close_db, init_db
from app.errors import add_error_handlers, crash_response
from app.ingest.routes import router as ingest_router
from app.logging import request_id, setup_logging
from app.matches.routes import router as matches_router
from app.matches.routes import season_router
from app.players.routes import router as players_router
from app.predictions.routes import router as predictions_router
from app.push.routes import router as push_router
from app.realtime import viewers
from app.realtime.listener import run_listener, watch_status
from app.realtime.routes import router as realtime_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    setup_logging()
    await init_db()
    # These run next to the requests for as long as the app is up. Keep them in a variable:
    # Python may throw away a task that nothing refers to
    jobs = (run_listener(), watch_status(), viewers.report())
    tasks = [asyncio.create_task(job) for job in jobs]

    yield

    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await bus.close()
    await rate_limit.close()
    await viewers.close()
    await simulator.aclose()
    await close_db()


app = FastAPI(title="Krikbuzz Live", lifespan=lifespan)
add_error_handlers(app)
app.include_router(admin_router)
app.include_router(ask_router)
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(ingest_router)
app.include_router(matches_router)
app.include_router(season_router)
app.include_router(players_router)
app.include_router(predictions_router)
app.include_router(push_router)
app.include_router(realtime_router)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    number = uuid4().hex
    request_id.set(number)
    try:
        response = await call_next(request)
    except Exception as e:  # noqa: BLE001 - any crash must still get our error shape
        response = crash_response(e)
    response.headers["X-Request-Id"] = number
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-Id", "Retry-After"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok"}
