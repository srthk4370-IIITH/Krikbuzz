"""What only an admin may do. PRD 9.5 and 13.2.

    POST /api/matches/demo/simulate   { "event": "wicket" }   202: an extra ball is coming

The ball itself is made by the simulator, a separate process. We only pass the wish on. The ball
then comes to everyone in the usual way: saved by ingest, and sent through Redis.
"""

import logging

import httpx
from fastapi import APIRouter

from app.admin.schemas import SimulateBody
from app.auth.deps import AdminUser
from app.config import settings
from app.errors import AppError
from app.matches.routes import check_match

log = logging.getLogger(__name__)

router = APIRouter()

# READ: one client for everything, so it keeps its connection open. After 3 seconds without an
# answer it raises an error
simulator = httpx.AsyncClient(
    base_url=settings.simulator_control_url,
    headers={"X-Internal-Key": settings.internal_key},
    timeout=3,
)


@router.post("/api/matches/{match_id}/simulate", status_code=202)
async def simulate(match_id: str, user: AdminUser, body: SimulateBody | None = None):
    # READ: "body or ..." because the spec allows a request without any body: a random ball
    check_match(match_id)
    await ask_for_ball((body or SimulateBody()).event)
    return {"status": "accepted"}


async def ask_for_ball(event: str | None) -> None:
    """Tell the simulator to bowl one extra ball now. 503 if it doesn't answer."""
    unavailable = AppError(503, "SIMULATOR_UNAVAILABLE", "The simulator is not answering.")
    try:
        reply = await simulator.post("/internal/bowl", json={"event": event})
    except httpx.TransportError as error:
        log.error("Simulator not reachable", extra={"why": repr(error)})
        raise unavailable from None
    if reply.status_code != 202:
        log.error("Simulator refused", extra={"status": reply.status_code})
        raise unavailable
