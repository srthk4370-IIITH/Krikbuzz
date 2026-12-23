"""What happens when an innings or a T20 ends. PRD 12.3, jobs 3 and 4.

    innings 1 ends, all out in over 17    guesses for over 18 become "void": it is never bowled
    the T20 ends                          its result, winner and full scorecard are saved
"""

from datetime import UTC, datetime

from app.engine.scorecard import scorecard
from app.engine.types import Ball, MatchState
from app.models import Loop, Prediction


def winner_id(state: MatchState) -> int | None:
    """The team that won a finished T20. None for a tie."""
    inn = state.innings[1]
    if inn.runs >= inn.target:
        return inn.batting_team
    if inn.runs == inn.target - 1:
        return None
    return inn.bowling_team


async def finish(loop_id: int, state: MatchState, ball: Ball) -> None:
    """Called by loop.py after each ball. Does nothing until the innings ends."""
    if not state.innings[ball.innings - 1].complete:
        return

    # Overs that are never bowled. The current over has its points already: scoring.py ran first
    await Prediction.filter(
        loop_id=loop_id, innings=ball.innings, over__gt=ball.over, status="pending"
    ).update(status="void", points=0)

    if state.finished:
        # READ: one UPDATE, so all of it is saved or none of it. status="live" makes a repeat
        # harmless: the second time there is no such row, and ended_at stays as it was
        await Loop.filter(id=loop_id, status="live").update(
            status="finished",
            result_text=state.result,
            winner_id=winner_id(state),
            scorecard=scorecard(state),
            last_seq=ball.seq,
            ended_at=datetime.now(UTC),
        )
