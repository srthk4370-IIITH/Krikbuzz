"""Reading matches from the database."""

from dataclasses import fields

from app import models
from app.engine.types import Ball

BALL_FIELDS = [field.name for field in fields(Ball) if field.name != "loop_no"]


def to_engine_ball(row: models.Ball, loop_no: int) -> Ball:
    """A saved ball, in the form the engine uses."""
    return Ball(loop_no=loop_no, **{name: getattr(row, name) for name in BALL_FIELDS})
