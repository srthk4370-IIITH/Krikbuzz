"""Ask the match. PRD 13.2.

    POST /api/matches/demo/ask    a fan    { question }    200 { answer, sources, asOfSeq, refused }
"""

from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from app.ai import agent
from app.auth.deps import CurrentUser
from app.errors import AppError
from app.matches.routes import check_match, check_ready
from app.realtime.state import live

router = APIRouter(prefix="/api/matches/{match_id}/ask")


class AskBody(BaseModel):
    # The spaces around it go first, so "   " is empty and gets 400
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ]


@router.post("")
async def ask(match_id: str, body: AskBody, user: CurrentUser):
    check_match(match_id)
    check_ready()
    if live.state is None:  # before the very first ball
        raise AppError(503, "MATCH_PAUSED", "The match hasn't started yet.")
    return await agent.answer(body.question)
