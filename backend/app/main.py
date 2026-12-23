"""The web app. Every route is added here.

Run it from backend/:  uv run uvicorn app.main:app --reload
  app.main  = this file
  :app      = the variable called app, below
  --reload  = restart when a file is saved
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.db import close_db, init_db
from app.errors import add_error_handlers, crash_response
from app.ingest.routes import router as ingest_router
from app.logging import request_id, setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    setup_logging()
    await init_db()
    yield
    await close_db()


app = FastAPI(title="Krikbuzz Live", lifespan=lifespan)
add_error_handlers(app)
app.include_router(ingest_router)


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
