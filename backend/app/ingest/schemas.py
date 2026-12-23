"""What the simulator sends. FastAPI checks each request against these. PRD 9.4."""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.engine.types import Ball


class CamelModel(BaseModel):
    """match_id in Python, matchId in JSON."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Score(CamelModel):
    runs: int
    wickets: int


class BallIn(CamelModel):
    match_id: str
    ball: Ball  # the engine's own type, so the fields are listed only once
    check_score: Score  # the simulator's score after this ball
    next_innings: int | None  # the over now open for predictions
    next_over: int | None


class LoopIn(CamelModel):
    match_id: str
    loop_no: int
