"""The page of one player.

    GET /api/players/4        everyone     who, season, career, last matches, duels    404 if unknown
"""

from typing import Annotated

from fastapi import APIRouter, Path

from app.cache import remember
from app.errors import AppError
from app.players import service

router = APIRouter(prefix="/api/players")


@router.get("/{player_id}")
async def get_player(player_id: Annotated[int, Path(ge=1, le=1000)]):
    async def load():
        page = await service.player_page(player_id)
        if page is None:
            raise AppError(404, "NOT_FOUND", "There is no such player.")
        return page

    return await remember(("player", player_id), load, 10)
