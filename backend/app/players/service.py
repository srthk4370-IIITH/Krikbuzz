"""Everything about one player: who, their numbers, and their duels. PRD 13.2.

    await player_page(4)      Sameer Bhatt, his season, all his matches together, the last 10,
                              and every bowler he has faced
    career(rows)              adds up rows of player_match_stats. No database, easy to test
"""

from tortoise import Tortoise

from app import models
from app.engine.scorecard import overs_text
from app.matches.service import MATCH_ID

LAST = 10  # matches

# READ: batter against bowler, over every ball we ever bowled. Postgres adds up, so we don't bring
# thousands of balls here. {me} and {other} are column names, written by us below: "batter_id" and
# "bowler_id" when he bats, the other way round when he bowls. $1 and $2 are filled in by Postgres
#
# A normal ball has NULL as extra_type. NULL <> 'wide' would not be true but NULL, and the ball would
# be missing. IS DISTINCT FROM treats NULL like any value. A run out is not the bowler's wicket
DUELS = """
    SELECT players.id, players.name, teams.short_name AS team,
           COUNT(*) FILTER (WHERE extra_type IS DISTINCT FROM 'wide') AS balls,
           SUM(runs_bat) AS runs,
           COUNT(*) FILTER (WHERE wicket_type IS NOT NULL AND wicket_type <> 'runout') AS outs
    FROM balls
    JOIN players ON players.id = balls.{other}
    JOIN teams ON teams.id = players.team_id
    WHERE balls.match_id = $1 AND balls.{me} = $2
    GROUP BY players.id, players.name, teams.short_name
    ORDER BY balls DESC, players.name
"""


def career(rows: list) -> dict:
    """The totals of these matches. rows are player_match_stats, one for each match."""
    return {"batting": batting(rows), "bowling": bowling(rows)}


def batting(rows: list) -> dict | None:
    """None if he never batted in these matches."""
    batted = [row for row in rows if row.batted]
    if not batted:
        return None
    runs = sum(row.runs for row in batted)
    balls = sum(row.balls_faced for row in batted)
    outs = sum(row.is_out for row in batted)
    return {
        "innings": len(batted),
        "runs": runs,
        "highest": max(row.runs for row in batted),
        # Runs for each time he was out. Never out: there is no average
        "average": round(runs / outs, 1) if outs else None,
        "strikeRate": round(runs * 100 / balls, 1) if balls else 0.0,
        "fours": sum(row.fours for row in batted),
        "sixes": sum(row.sixes for row in batted),
        "fifties": sum(row.runs >= 50 for row in batted),
    }


def bowling(rows: list) -> dict | None:
    """None if he never bowled in these matches. READ: the same shape as batting()."""
    bowled = [row for row in rows if row.legal_balls_bowled]
    if not bowled:
        return None
    balls = sum(row.legal_balls_bowled for row in bowled)
    runs = sum(row.runs_conceded for row in bowled)
    # Most wickets, and with equal wickets the fewest runs
    best = max(bowled, key=lambda row: (row.wickets, -row.runs_conceded))
    return {
        "innings": len(bowled),
        "overs": overs_text(balls),
        "wickets": sum(row.wickets for row in bowled),
        "economy": round(runs * 6 / balls, 2),
        "best": f"{best.wickets}/{best.runs_conceded}",
        "dots": sum(row.dots for row in bowled),
    }


async def duels(player_id: int, me: str, other: str) -> list[dict]:
    database = Tortoise.get_connection("default")
    return await database.execute_query_dict(
        DUELS.format(me=me, other=other), [MATCH_ID, player_id]
    )


async def player_page(player_id: int) -> dict | None:
    """None if there is no such player."""
    player = await models.Player.get_or_none(id=player_id)
    if player is None:
        return None
    teams = {team.id: team for team in await models.Team.all()}

    # Without the saved scorecards: they are big, and we don't need them here
    columns = ("id", "loop_no", "season_no", "team_a_id", "team_b_id", "status")
    loops = [
        loop
        for loop in await models.Loop.filter(match_id=MATCH_ID).order_by("-loop_no").values(*columns)
        if player.team_id in (loop["team_a_id"], loop["team_b_id"])
    ]
    rows = {row.loop_id: row for row in await models.PlayerMatchStats.filter(player_id=player_id)}
    season_no = loops[0]["season_no"] if loops else 1
    season = [loop for loop in loops if loop["season_no"] == season_no]

    last = []
    for loop in loops[:LAST]:
        other = loop["team_b_id"] if loop["team_a_id"] == player.team_id else loop["team_a_id"]
        row = rows.get(loop["id"])  # None: he didn't bat or bowl
        last.append(
            {
                "loopNo": loop["loop_no"],
                "against": teams[other].short_name,
                "live": loop["status"] == "live",
                "batted": bool(row and row.batted),
                "runs": row.runs if row else 0,
                "balls": row.balls_faced if row else 0,
                "out": bool(row and row.is_out),
                "wickets": row.wickets if row else 0,
                "conceded": row.runs_conceded if row else 0,
                "overs": overs_text(row.legal_balls_bowled if row else 0),
            }
        )
    return {
        "id": player.id,
        "name": player.name,
        "team": {"short": teams[player.team_id].short_name, "name": teams[player.team_id].name},
        "role": player.role,
        "bats": player.bat_hand,
        "bowls": player.bowl_style,
        "knownFor": player.quirk,
        "seasonNo": season_no,
        "season": {"matches": len(season)}
        | career([rows[loop["id"]] for loop in season if loop["id"] in rows]),
        "career": {"matches": len(loops)} | career(list(rows.values())),
        "lastMatches": last,
        "asBatter": await duels(player_id, me="batter_id", other="bowler_id"),
        "asBowler": await duels(player_id, me="bowler_id", other="batter_id"),
    }
