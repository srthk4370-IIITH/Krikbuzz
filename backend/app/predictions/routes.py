"""The prediction game. PRD 13.2, 13.3 and 15.

    POST /api/matches/demo/predictions      a fan    { innings, over, bucket }    201
    GET  /api/matches/demo/predictions/me   a fan    my guesses in this T20
    GET  .../demo/predictions/crowd         a fan    what everybody guessed, after my own guess
    GET  /api/matches/demo/leaderboard      anyone   the top 50, and my own rank if logged in
"""

from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.auth.deps import CurrentUser, OptionalUser
from app.errors import AppError
from app.matches.routes import check_match
from app.models import Prediction
from app.predictions import service
from app.realtime.state import live

router = APIRouter(prefix="/api/matches/{match_id}")


class PredictionBody(BaseModel):
    innings: Literal[1, 2]
    over: Annotated[int, Field(ge=1, le=20)]
    bucket: Literal["0-5", "6-10", "11+"]


def prediction_part(row: Prediction) -> dict:
    """A guess, as the website gets it. points is None until the over has ended."""
    return {
        "innings": row.innings,
        "over": row.over,
        "bucket": row.bucket,
        "status": row.status,
        "points": row.points,
    }


@router.post("/predictions", status_code=201)
async def predict(match_id: str, body: PredictionBody, user: CurrentUser):
    check_match(match_id)
    if live.status != "live":
        raise AppError(503, "MATCH_PAUSED", "The match is paused. Please try again soon.")
    row = await service.place(user.id, body.innings, body.over, body.bucket)
    return {"prediction": prediction_part(row)}


@router.get("/predictions/me")
async def my_predictions(match_id: str, user: CurrentUser):
    check_match(match_id)
    loop = await service.current_loop()
    if loop is None:
        return {"loopNo": None, "predictions": []}
    rows = await Prediction.filter(user_id=user.id, loop_id=loop.id).order_by("-innings", "-over")
    return {"loopNo": loop.loop_no, "predictions": [prediction_part(row) for row in rows]}


@router.get("/predictions/crowd")
async def get_crowd(match_id: str, user: CurrentUser):
    check_match(match_id)
    return await service.crowd(user.id)


@router.get("/leaderboard")
async def get_leaderboard(match_id: str, user: OptionalUser):
    check_match(match_id)
    reply = {"loopNo": None, "leaderboard": [], "me": None, "lastWinner": None}
    loop = await service.current_loop()
    if loop is None:
        return reply

    my_id = user.id if user else ""
    for row in await service.leaderboard(loop.id, limit=50, user_id=my_id):
        if row["rank"] <= 50:
            reply["leaderboard"].append(
                {
                    "rank": row["rank"],
                    "userId": row["user_id"],
                    "name": row["name"],
                    "points": row["points"],
                    "exact": row["exact"],
                }
            )
        if row["user_id"] == my_id:
            reply["me"] = {"rank": row["rank"], "points": row["points"]}
    return reply | {"loopNo": loop.loop_no, "lastWinner": await service.last_winner(loop)}
