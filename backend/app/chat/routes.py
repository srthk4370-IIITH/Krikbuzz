"""The fan chat. PRD 13.2, 13.3 and 16.

    POST /api/matches/demo/chat               a fan    { text }    201 { message }
    GET  /api/matches/demo/chat?before=991    anyone   50 messages older than number 991

Our website sends through the WebSocket (socket.py), and uses the POST only when that is closed. The
contest's tests use the POST.
"""

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.auth.deps import CurrentUser
from app.chat import service
from app.matches.routes import check_match

router = APIRouter(prefix="/api/matches/{match_id}/chat")


class ChatBody(BaseModel):
    # Only against giant requests. The real limit, 300, is checked in service.py, after the
    # spaces are gone
    text: Annotated[str, Field(max_length=5000)]


@router.post("", status_code=201)
async def send_message(match_id: str, body: ChatBody, user: CurrentUser):
    check_match(match_id)
    return {"message": await service.send(user, body.text)}


@router.get("")
async def get_messages(
    match_id: str,
    before: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    check_match(match_id)
    return await service.history(before, limit)
