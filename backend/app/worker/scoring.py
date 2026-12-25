"""Gives the points for predictions when an over ends. PRD 15.4 and 12.3, job 2.

    Over 14 went for 8 runs. That is in "6-10".
        Asha guessed "6-10"     right           10 points
        Ravi guessed "11+"      one group off    3 points
        Isha guessed "0-5"      one group off    3 points

Then every fan gets a "leaderboard" message: the new top 10, the runs of the over, and the points
for each group. The website knows its own fan's guess, so it can show the result at once.
"""

from app.bus import tell_fans
from app.engine.types import Ball, MatchState
from app.models import Prediction
from app.predictions.service import leaderboard

# Each group and its place in the row. The distance between two places gives the points
BUCKETS = {"0-5": 0, "6-10": 1, "11+": 2}


def bucket_for(runs: int) -> str:
    """The group these runs are in. 5 gives "0-5", 6 gives "6-10"."""
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def points_for(guess: str, actual: str) -> int:
    """10 for the right group, 3 for the one next to it, else 0."""
    dist = abs(BUCKETS[guess] - BUCKETS[actual])
    return [10, 3, 0][dist]


async def score_over(loop_id: int, state: MatchState, ball: Ball) -> None:
    """Called by loop.py after each ball. Does nothing until the over ends."""
    inn = state.innings[ball.innings - 1]
    # READ: current_bowler is None right after the sixth legal ball. An innings can also end in
    # the middle of an over (all out, target reached). Then the runs so far count
    if inn.current_bowler is not None and not inn.complete:
        return

    runs = inn.over_runs[ball.over]  # extras are in there too
    actual = bucket_for(runs)
    points = {guess: points_for(guess, actual) for guess in BUCKETS}
    # Everyone with the same guess gets the same points, so three updates do for any number of
    # fans. Only "pending" rows: if the worker does this ball twice, the second time does nothing
    for guess, earned in points.items():
        await Prediction.filter(
            loop_id=loop_id, innings=ball.innings, over=ball.over, bucket=guess, status="pending"
        ).update(points=earned, status="scored")

    rows = await leaderboard(loop_id, limit=10)
    if rows:
        top = [{key: row[key] for key in ("rank", "name", "points", "exact")} for row in rows]
        await tell_fans(
            {
                "type": "leaderboard",
                "loopNo": state.loop_no,
                "innings": ball.innings,
                "over": ball.over,
                "runs": runs,
                "points": points,
                "top": top,
            }
        )
