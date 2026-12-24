"""The simulator's own small web server, for extra balls from an admin. PRD 9.5.

Run it from backend/:  uv run uvicorn app.simulator.control:app --port 8100

Only our backends call it, inside Docker. The admin calls /simulate on a backend, and the
backend passes the request on to here.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from app.admin.schemas import SimulateBody
from app.errors import add_error_handlers
from app.ingest.routes import check_key
from app.logging import setup_logging
from app.simulator.client import http
from app.simulator.loop import admin_events, run_simulator


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # READ: the same idea as in main.py. The match runs as a task next to this server, in
    # the same process, so both can use the same admin_events queue
    setup_logging()
    task = asyncio.create_task(run_simulator())

    yield

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    await http.aclose()


app = FastAPI(title="Krikbuzz simulator", lifespan=lifespan)
add_error_handlers(app)


@app.post("/internal/bowl", status_code=202, dependencies=[Depends(check_key)])
async def post_bowl(data: SimulateBody):
    # READ: 202 means "accepted, not done yet". We only put it in the queue. The loop is
    # waiting on that queue, so it wakes up and bowls the ball
    admin_events.put_nowait(data.event)
    return {"status": "accepted"}
