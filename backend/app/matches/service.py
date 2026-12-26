"""Reading matches from the database: old scorecards, graphs, results and the season."""

from collections import defaultdict
from dataclasses import fields

from tortoise import Tortoise

from app import models
from app.engine.fixtures import InningsTotal, points_table
from app.engine.types import Ball

MATCH_ID = "demo"
BALL_FIELDS = [field.name for field in fields(Ball) if field.name != "loop_no"]


def to_engine_ball(row: models.Ball, loop_no: int) -> Ball:
    """A saved ball, in the form the engine uses."""
    return Ball(loop_no=loop_no, **{name: getattr(row, name) for name in BALL_FIELDS})


async def find_loop(loop_no: int) -> models.Loop | None:
    """One T20, by the number that fans see."""
    return await models.Loop.get_or_none(match_id=MATCH_ID, loop_no=loop_no)


# ---------- Graphs ----------


async def graphs(loop: models.Loop, innings: int | None) -> dict:
    """The data for the graphs of one T20. PRD 13.3."""
    if loop.first_seq is None:  # its first ball isn't bowled yet
        return {"loopNo": loop.loop_no, "innings": []}

    # READ: by seq, not by loop_id: only (match_id, seq) has an index
    query = models.Ball.filter(match_id=MATCH_ID, seq__gte=loop.first_seq)
    if loop.last_seq is not None:  # None: this T20 is still going on
        query = query.filter(seq__lte=loop.last_seq)
    balls = [ball for ball in await query.order_by("seq") if ball.loop_id == loop.id]

    short_names = {team.id: team.short_name for team in await models.Team.all()}
    names = {player.id: player.name for player in await models.Player.all()}
    first = loop.batting_first_id
    second = loop.team_b_id if first == loop.team_a_id else loop.team_a_id
    parts = []
    for number, team_id in ((1, first), (2, second)):
        rows = [ball for ball in balls if ball.innings == number]
        if rows and innings in (None, number):
            parts.append(
                {"innings": number, "team": short_names[team_id]}
                | innings_graphs(rows)
                | {
                    "partnerships": partnerships(rows),
                    # In the order they came in: dict.fromkeys keeps each one once
                    "batters": [
                        {"id": player_id, "name": names[player_id]}
                        for player_id in dict.fromkeys(
                            one for ball in rows for one in (ball.batter_id, ball.non_striker_id)
                        )
                    ],
                }
            )
    return {"loopNo": loop.loop_no, "innings": parts}


def innings_graphs(balls: list) -> dict:
    """The three graphs of one innings. balls is oldest first."""
    runs: dict[int, int] = defaultdict(int)  # over number -> runs in it
    wickets: dict[int, int] = defaultdict(int)  # over number -> wickets in it
    for ball in balls:
        runs[ball.over] += ball.runs_bat + ball.extras
        wickets[ball.over] += ball.wicket_type is not None

    manhattan, worm, total = [], [], 0
    for over in sorted(runs):
        total += runs[over]
        manhattan.append({"over": over, "runs": runs[over], "wickets": wickets[over]})
        worm.append({"over": over, "total": total})

    wagon_wheel = [
        {"batterId": ball.batter_id, "zone": ball.zone, "runs": ball.runs_bat}
        for ball in balls
        if ball.runs_bat > 0 and ball.zone is not None
    ]
    return {"manhattan": manhattan, "worm": worm, "wagonWheel": wagon_wheel}


def partnerships(balls: list) -> list[dict]:
    """How many runs each pair of batters made together. balls is one innings, oldest first."""
    pairs = []
    for ball in balls:
        # A set, because they change ends after a single: {4, 7} and {7, 4} are the same pair
        pair = {ball.batter_id, ball.non_striker_id}
        if not pairs or set(pairs[-1]["batterIds"]) != pair:
            ids = [ball.batter_id, ball.non_striker_id]
            pairs.append({"batterIds": ids, "runs": 0, "balls": 0, "out": False})
        now = pairs[-1]
        now["runs"] += ball.runs_bat + ball.extras
        now["balls"] += ball.extra_type != "wide"  # a wide is not a ball the batter faced
        now["out"] = ball.wicket_type is not None
    return pairs


# ---------- Summaries ----------


async def summaries(loop: models.Loop, innings: int | None) -> dict:
    """What the AI wrote about this T20. Empty if nobody was watching when an innings ended."""
    query = models.InningsSummary.filter(loop_id=loop.id)
    if innings is not None:
        query = query.filter(innings=innings)
    return {
        "loopNo": loop.loop_no,
        "preview": loop.preview,  # null if nobody was watching at the start
        "summaries": [
            {"innings": row.innings, "text": row.text, "highlights": row.highlights}
            for row in await query.order_by("innings")
        ],
    }


async def win_chances(loop: models.Loop) -> dict:
    """The AI's estimates of one T20, in order. chance is for the first of the two teams."""
    short_names = {team.id: team.short_name for team in await models.Team.all()}
    first = loop.batting_first_id
    second = loop.team_b_id if first == loop.team_a_id else loop.team_a_id
    rows = await models.WinChance.filter(loop_id=loop.id).order_by("innings", "over")
    return {
        "loopNo": loop.loop_no,
        "teams": [short_names[first], short_names[second]],
        "points": [
            {"innings": row.innings, "over": row.over, "chance": row.chance, "why": row.why}
            for row in rows
        ],
    }


async def voice_clip(clip_id: int) -> bytes | None:
    """The mp3 of one shout."""
    clip = await models.VoiceClip.get_or_none(id=clip_id)
    return clip and bytes(clip.audio)


# ---------- Finished T20s ----------


async def history(before: int | None, limit: int) -> dict:
    """Finished T20s older than number before, newest first."""
    query = models.Loop.filter(match_id=MATCH_ID, status="finished")
    if before is not None:
        query = query.filter(loop_no__lt=before)
    rows = await query.order_by("-loop_no").limit(limit + 1)  # one extra: are there more?
    page = rows[:limit]
    return {
        "matches": [
            {
                "loopNo": loop.loop_no,
                "seasonNo": loop.season_no,
                "matchNo": loop.match_in_season,
                "result": loop.result_text,
                "scores": [innings["score"] for innings in loop.scorecard["innings"]],
                "endedAt": loop.ended_at.isoformat(),
            }
            for loop in page
        ],
        "nextBefore": page[-1].loop_no if len(rows) > limit else None,
    }


# ---------- The season ----------

# READ: the sums over all T20s of a season. The live one counts too, so the list moves while you
# watch. {0} is "runs" or "wickets", written by us below, never by a fan
LEADERS = """
    SELECT players.id, players.name, teams.short_name AS team, SUM(stats.{0}) AS {0}
    FROM player_match_stats AS stats
    JOIN loops ON loops.id = stats.loop_id
    JOIN players ON players.id = stats.player_id
    JOIN teams ON teams.id = players.team_id
    WHERE loops.match_id = $1 AND loops.season_no = $2
    GROUP BY players.id, players.name, teams.short_name
    HAVING SUM(stats.{0}) > 0
    ORDER BY {0} DESC, players.name
    LIMIT 5
"""


async def season(season_no: int) -> dict:
    """The points table and the best players of one season."""
    database = Tortoise.get_connection("default")
    return {
        "seasonNo": season_no,
        "table": await season_table(season_no),
        "topRuns": await database.execute_query_dict(
            LEADERS.format("runs"), [MATCH_ID, season_no]
        ),
        "topWickets": await database.execute_query_dict(
            LEADERS.format("wickets"), [MATCH_ID, season_no]
        ),
    }


async def season_table(season_no: int) -> list[dict]:
    """The points table, best team first. Only finished T20s count."""
    loops = await models.Loop.filter(match_id=MATCH_ID, season_no=season_no, status="finished")
    stats = await models.InningsStats.filter(loop_id__in=[loop.id for loop in loops])
    saved = {(row.loop_id, row.innings): row for row in stats}  # (57, 1) -> its first innings

    matches = []
    for loop in loops:
        first, second = saved[loop.id, 1], saved[loop.id, 2]
        matches.append((innings_total(first, second), innings_total(second, first)))

    teams = {team.id: team for team in await models.Team.all()}
    return [
        {
            "team": teams[row.team_id].short_name,
            "name": teams[row.team_id].name,
            "played": row.played,
            "won": row.won,
            "lost": row.lost,
            "tied": row.tied,
            "points": row.points,
            "netRunRate": round(row.net_run_rate, 3),
        }
        for row in points_table(matches)
    ]


def innings_total(batting, bowling) -> InningsTotal:
    """One saved innings, in the form points_table wants. Both are innings_stats rows."""
    return InningsTotal(
        batting_team=batting.batting_team_id,
        bowling_team=bowling.batting_team_id,
        runs=batting.runs,
        wickets=batting.wickets,
        legal_balls=batting.legal_balls,
    )
