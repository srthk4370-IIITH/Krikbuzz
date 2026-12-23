"""Addresses only the simulator uses. PRD 10 and 13.4. The logic is in service.py."""

import asyncio
import logging
from secrets import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from tortoise.exceptions import DBConnectionError, OperationalError

from app.config import settings
from app.errors import AppError
from app.ingest import service
from app.ingest.schemas import BallIn, LoopIn

log = logging.getLogger(__name__)


async def check_key(x_internal_key: Annotated[str, Header()] = "") -> None:
    """Runs before every route here. FastAPI fills this in from the X-Internal-Key header."""
    # compare_digest takes the same time however wrong the key is, so timing gives no hints
    if not compare_digest(x_internal_key.encode(), settings.internal_key.encode()):
        raise AppError(401, "WRONG_INTERNAL_KEY", "This address is for internal use.")


# A router is a group of routes. main.py adds the whole group to the app.
router = APIRouter(prefix="/internal", dependencies=[Depends(check_key)])


@router.post("/balls")
async def post_ball(data: BallIn):
    # The simulator only sees the status code, so each one means one thing to do:
    #   200 go on, 409 reload the match, 503 send the same ball again.
    # It gives up after 3 seconds, so we stop at 2 and answer.
    try:
        async with asyncio.timeout(2):
            status = await service.save_ball(data)
    except service.WrongSeq as error:
        return JSONResponse({"expected": error.expected}, status_code=409)
    except (OSError, TimeoutError, DBConnectionError, OperationalError) as error:
        log.warning("Ball not saved", extra={"seq": data.ball.seq}, exc_info=error)
        raise AppError(503, "MATCH_PAUSED", "The match is paused.") from error
    return {"status": status}


@router.get("/state")
async def get_state(match_id: str = "demo"):
    return await service.get_state(match_id)


@router.post("/loops")
async def post_loop(data: LoopIn):
    return await service.create_loop(data)
