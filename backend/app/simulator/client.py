"""Talks to the backend for the simulator. PRD 9.2 and 9.4.

The problem this file solves: a reply can get lost. We send ball 812 and hear nothing. Was
it saved or not? We can't know. So we send the very same ball again, until we hear "saved".
That is safe, because ingest saves each seq only once.

Ready for you to use:
  http              sends requests. The address and our key are already set
  watchdog.beat()   "I'm still alive". 10 seconds without it and the process exits
"""

import asyncio
import logging
from dataclasses import asdict

import httpx

from app.config import settings
from app.engine.types import Ball, MatchState
from app.watchdog import Watchdog

log = logging.getLogger(__name__)

MATCH_ID = "demo"
RETRY_AFTER = 1  # seconds

# READ: one client for everything. It keeps its connection open, so each ball doesn't have
# to connect again. After 3 seconds without an answer it raises an error
http = httpx.AsyncClient(
    base_url=settings.ingest_url,
    headers={"X-Internal-Key": settings.internal_key},
    timeout=3,
)
watchdog = Watchdog("simulator")


class OutOfStep(Exception):
    """The backend expected another seq (409). Our copy of the match is wrong: reload it."""


async def get_state() -> dict:
    """The match so far: lastSeq, teams, players, loop (or None) and balls."""
    reply = await http.get("/internal/state")
    reply.raise_for_status()  # httpx doesn't raise for a 500 by itself
    return reply.json()


async def create_loop(loop_no: int) -> dict:
    """Start this loop, or get it if it exists already. Returns its settings."""
    reply = await http.post("/internal/loops", json={"matchId": MATCH_ID, "loopNo": loop_no})
    reply.raise_for_status()
    return reply.json()


def ball_body(ball: Ball, state: MatchState) -> dict:
    """What we send for one ball: BallIn in ingest/schemas.py. state is AFTER this ball."""
    # Not innings[-1]: after the last ball of innings 1, that is already innings 2, with 0/0
    inn = state.innings[ball.innings - 1]
    next_innings, next_over = state.next_prediction or (None, None)
    return {
        "matchId": MATCH_ID,
        "ball": asdict(ball),
        "checkScore": {"runs": inn.runs, "wickets": inn.wickets},
        "nextInnings": next_innings,
        "nextOver": next_over,
    }


async def send_until_saved(ball: Ball, state: MatchState) -> None:
    """Returns once the ball is saved. Raises OutOfStep on a 409. Never skips a ball."""
    body = ball_body(ball, state)
    while True:
        # Waiting for the backend is not being frozen, so the watchdog mustn't kill us for it
        watchdog.beat()
        try:
            answer = await http.post("/internal/balls", json=body)
        except httpx.TransportError as e:  # no answer at all: refused, cut off or too slow
            log.warning("No answer, trying again", extra={"seq": ball.seq, "why": repr(e)})
        else:
            if answer.status_code == 200:  # "saved" or "duplicate": the ball is safe
                return
            if answer.status_code == 409:
                raise OutOfStep(answer.text)
            log.warning(  # such as 503, Postgres is down. The same ball goes again
                "Not saved, trying again",
                extra={"seq": ball.seq, "status": answer.status_code},
            )
        await asyncio.sleep(RETRY_AFTER)
