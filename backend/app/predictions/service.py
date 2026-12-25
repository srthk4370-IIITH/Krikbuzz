"""Placing a guess, and the leaderboard. PRD 15.3 and 15.5.

    await place("x7Kp", 1, 14, "6-10")      Rohan guesses: innings 1, over 14, 6 to 10 runs
    await leaderboard(loop_id=57)           [{"rank": 1, "name": "Asha", "points": 33, ...}, ...]

Points are given later, by the worker, when the over has ended: worker/scoring.py.
"""

from tortoise import Tortoise
from tortoise.exceptions import IntegrityError
from tortoise.functions import Count
from tortoise.transactions import in_transaction

from app.errors import AppError
from app.models import Loop, Match, Prediction

MATCH_ID = "demo"
BUCKETS = ("0-5", "6-10", "11+")
ENOUGH = 3  # guesses. "100% said 6-10" is silly if that is only you

# READ: one row per fan, best first. Only this T20, and only overs that have ended.
#   FILTER (...)    count only the rows where this is true: the exact hits
#   ROW_NUMBER()    1 for the first row, 2 for the second: the rank. Equal points: more exact
#                   hits wins, then whoever made their last guess earlier
#   $1, $2, $3      filled in by Postgres itself, so no text from outside becomes SQL
# The last line gives the top rows, and also your own row if you are number 312
LEADERBOARD = """
    WITH totals AS (
        SELECT user_id,
               SUM(points) AS points,
               COUNT(*) FILTER (WHERE points = 10) AS exact,
               MAX(created_at) AS last_at
        FROM predictions
        WHERE loop_id = $1 AND status = 'scored'
        GROUP BY user_id
    ), ranks AS (
        SELECT *, ROW_NUMBER() OVER (ORDER BY points DESC, exact DESC, last_at, user_id) AS rank
        FROM totals
    )
    SELECT rank, user_id, name, points, exact
    FROM ranks JOIN users ON users.id = user_id
    WHERE rank <= $2 OR user_id = $3
    ORDER BY rank
"""


async def place(user_id: str, innings: int, over: int, bucket: str) -> Prediction:
    """Save one guess. 409 if this over can't be guessed, or if you did already."""
    # READ: a guess and a ball can arrive at the same moment, on two different backends. Ingest
    # locks the match row while it saves a ball. We lock the same row, so one waits for the
    # other: the guess is saved completely before the over starts, or it sees that it is late
    try:
        async with in_transaction():
            match = await Match.select_for_update().get(id=MATCH_ID)

            if match.next_over is None:
                raise AppError(409, "OVER_LOCKED", "No over is open right now.")
            asked, is_open = (innings, over), (match.next_innings, match.next_over)
            if asked < is_open:
                raise AppError(409, "OVER_LOCKED", f"Over {over} has already started.")
            if asked > is_open:
                raise AppError(409, "OVER_NOT_OPEN", f"Over {over} isn't open yet.")

            return await Prediction.create(
                user_id=user_id,
                loop_id=match.current_loop_id,
                innings=innings,
                over=over,
                bucket=bucket,
            )
    except IntegrityError:
        # READ: the table allows one row per fan and over, and Postgres refused the second. We
        # don't look first if there is one: two clicks at once would both see nothing
        raise AppError(
            409, "ALREADY_PREDICTED", f"You already have a guess for over {over}."
        ) from None


def percentages(counts: dict[str, int]) -> dict[str, int] | None:
    """{"0-5": 1, "6-10": 3} gives {"0-5": 25, "6-10": 75, "11+": 0}. None: too few guesses."""
    total = sum(counts.values())
    if total < ENOUGH:
        return None
    return {bucket: round(counts.get(bucket, 0) * 100 / total) for bucket in BUCKETS}


async def crowd(user_id: str) -> dict:
    """What everybody guessed for the open over. Only for a fan who has guessed: nobody can copy."""
    match = await Match.get(id=MATCH_ID)
    over = {"innings": match.next_innings, "over": match.next_over}
    guesses = Prediction.filter(loop_id=match.current_loop_id, **over)
    if match.next_over is None or not await guesses.filter(user_id=user_id).exists():
        return over | {"crowd": None}
    rows = await guesses.annotate(number=Count("id")).group_by("bucket").values("bucket", "number")
    return over | {"crowd": percentages({row["bucket"]: row["number"] for row in rows})}


async def leaderboard(loop_id: int, limit: int = 50, user_id: str = "") -> list[dict]:
    """The best fans of one T20, best first. Also user_id's own row, wherever it is."""
    database = Tortoise.get_connection("default")
    return await database.execute_query_dict(LEADERBOARD, [loop_id, limit, user_id])


async def current_loop() -> Loop | None:
    """The T20 that is on now. None before the very first one."""
    match = await Match.get(id=MATCH_ID)
    return await Loop.get_or_none(id=match.current_loop_id)


async def last_winner(loop: Loop) -> dict | None:
    """Who won the T20 before this one. None if nobody had a point."""
    before = await Loop.get_or_none(match_id=MATCH_ID, loop_no=loop.loop_no - 1)
    if before is None:
        return None
    rows = await leaderboard(before.id, limit=1)
    if not rows or rows[0]["points"] == 0:
        return None
    return {"name": rows[0]["name"], "points": rows[0]["points"]}
