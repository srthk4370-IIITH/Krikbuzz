"""What the AI may look up to answer a fan. PRD 17.2.

A tool is a normal function that returns a dict. The AI reads the descriptions in tool_list.py and
picks one. The loop in agent.py runs it. A fan asks "How is Rawat doing?", and the AI replies:

    please run  get_player  with  {"name": "rawat"}

    run_tool(state, results, "get_player", '{"name": "rawat"}')
      get_player(state, name="rawat")
        find_players(state, "rawat")       [Arjun Rawat]
        player_facts(state, Arjun Rawat)   {"name": "Arjun Rawat", "thisMatch": [59 off 33], ...}

The tools only fetch. Comparing, judging and explaining is the AI's job: it gets the whole
scorecard, not "the top scorer". Two things we do for it, because it is bad at them: adding up
long lists of balls, and calculate.

state is a frozen copy of the match. Everything in one answer is about that moment.
"""

import json
import logging

from app import models
from app.ai.commentary import event_name
from app.ai.number_check import numbers_in
from app.ai.templates import REGIONS
from app.engine.fixtures import fixture
from app.engine.scorecard import batter_view, bowler_view, scorecard
from app.engine.types import MatchState, Player
from app.matches import service
from app.realtime.messages import SHOTS

log = logging.getLogger(__name__)

HELPERS = {2, 6, 100}  # calculate may use these too: a half, balls in an over, per cent


class ToolError(Exception):
    """The AI asked for something we don't have. It gets the message, and can try again."""


def without_ids(data):
    """The same data without the "id" fields, also inside lists and dicts."""
    # READ: 19 is Joseph Kurian's id. If the AI saw it, the number check would let a made-up 19
    # through, because "it's in the data"
    if isinstance(data, dict):
        return {key: without_ids(value) for key, value in data.items() if key != "id"}
    if isinstance(data, list):
        return [without_ids(item) for item in data]
    return data


def find_players(state: MatchState, name: str) -> list[Player]:
    """Everybody this name fits: "rawat", "A. Rawat" and "arjun" all find Arjun Rawat."""
    words = name.lower().replace(".", " ").split()
    found = []
    for player in state.players.values():
        parts = player.name.lower().split()
        # Every word is the beginning of some part. Not "in": "wat" would find Rawat
        if all(any(part.startswith(word) for part in parts) for word in words):
            found.append(player)
    # No words, such as "." : all() of nothing is True, so everybody would fit
    if not words or not found:
        names = ", ".join(player.name for player in state.players.values())
        raise ToolError(f"No player has that name. The players are: {names}")
    return found


async def get_current_match(state: MatchState) -> dict:
    """The match that is on now: both scorecards, and what is needed."""
    card = scorecard(state)
    match = {"matchNo": card.pop("loopNo")} | card
    inn = state.innings[-1]
    if not state.finished:
        match["now"] = {
            "batting": [state.players[i].name for i in (inn.striker, inn.non_striker)],
            "ballsLeft": inn.balls_left,
            "wicketsLeft": 10 - inn.wickets,
        }
        if inn.target is not None:
            # Our sum, because the number check only knows numbers from a tool result
            match["now"]["runsNeeded"] = max(inn.target - inn.runs, 0)
        chance = await win_chance(state)
        if chance:
            match["now"]["winChanceInPerCent"] = chance
    return without_ids(match)


async def win_chance(state: MatchState) -> dict | None:
    """The newest estimate for both teams: {"Terrace Tigers": 64, "Chai Tapri Chargers": 36}."""
    loop = await service.find_loop(state.loop_no)
    row = loop and await models.WinChance.filter(loop_id=loop.id).order_by("-innings", "-over").first()
    if not row:
        return None
    first = state.innings[0]
    return {
        state.teams[first.batting_team]: row.chance,
        state.teams[first.bowling_team]: 100 - row.chance,
    }


async def get_past_match(state: MatchState, match_no: int | None = None) -> dict:
    """One finished match, and the last 5 results."""
    match_no = match_no or state.loop_no - 1
    if match_no == state.loop_no:
        raise ToolError("That match is on now. Use get_current_match")
    loop = await service.find_loop(match_no)
    if loop is None or loop.scorecard is None:
        raise ToolError("There is no finished match with that number")
    recent = await service.history(before=state.loop_no, limit=5)
    return {
        "matchNo": match_no,
        "result": loop.result_text,
        "innings": without_ids(loop.scorecard["innings"]),
        "recentResults": [
            {"matchNo": row["loopNo"], "seasonNo": row["seasonNo"], "result": row["result"]}
            for row in recent["matches"]
        ],
    }


async def get_season(state: MatchState, season_no: int | None = None) -> dict:
    """The points table and the best players of a season."""
    now = fixture(state.loop_no).season_no
    season_no = season_no or now
    if not 1 <= season_no <= now:
        raise ToolError("There is no season with that number")
    return without_ids(await service.season(season_no)) | {"isCurrentSeason": season_no == now}


async def get_player(state: MatchState, name: str) -> dict:
    """Everybody this name fits, at most 3."""
    # Two people may fit, such as two brothers. The AI gets both, and can tell them apart
    return {"players": [await player_facts(state, p) for p in find_players(state, name)[:3]]}


async def player_facts(state: MatchState, player: Player) -> dict:
    """One player: who, this match, the season, and the last matches."""
    this_match = []
    for inn in state.innings:
        if player.id in inn.batters:
            this_match.append({"batting": batter_view(state, inn, inn.batters[player.id])})
        if player.id in inn.bowlers:
            this_match.append({"bowling": bowler_view(state, inn.bowlers[player.id])})

    # The last 12 matches are two seasons, so this season is always in them
    loops = await models.Loop.filter(match_id="demo", loop_no__gt=state.loop_no - 12)
    numbers = {loop.id: loop.loop_no for loop in loops}
    season_no = fixture(state.loop_no).season_no
    in_season = {loop.id for loop in loops if loop.season_no == season_no}
    rows = await models.PlayerMatchStats.filter(player_id=player.id, loop_id__in=list(numbers))
    rows.sort(key=lambda row: numbers[row.loop_id], reverse=True)
    season = [row for row in rows if row.loop_id in in_season]

    return {
        "name": player.name,
        "team": state.teams[player.team_id],
        "role": player.role,
        "bats": player.bat_hand,
        "bowls": player.bowl_style,
        "knownFor": player.quirk,
        "thisMatch": without_ids(this_match) or "has not batted or bowled in this match",
        "seasonTotalWithThisMatch": {
            "matches": len(season),
            "runs": sum(row.runs for row in season),
            "ballsFaced": sum(row.balls_faced for row in season),
            "fours": sum(row.fours for row in season),
            "sixes": sum(row.sixes for row in season),
            "wickets": sum(row.wickets for row in season),
            "runsConceded": sum(row.runs_conceded for row in season),
        },
        "lastMatches": [
            {
                "matchNo": numbers[row.loop_id],
                "runs": row.runs,
                "ballsFaced": row.balls_faced,
                "howOut": row.how_out or ("not out" if row.batted else "did not bat"),
                "wickets": row.wickets,
                "runsConceded": row.runs_conceded,
            }
            for row in rows[:6]
        ],
    }


async def get_balls(
    state: MatchState,
    innings: int,
    from_over: int | None = None,
    to_over: int | None = None,
    batter: str | None = None,
    bowler: str | None = None,
    match_no: int | None = None,
) -> dict:
    """The real balls of an innings, or a part of it, with their totals."""
    loop = await service.find_loop(match_no or state.loop_no)
    if loop is None or loop.first_seq is None:
        raise ToolError("There is no match with that number")
    query = models.Ball.filter(
        match_id="demo",
        seq__gte=loop.first_seq,
        # Never after the frozen moment: new balls arrive while the AI is thinking
        seq__lte=min(loop.last_seq or state.last_seq, state.last_seq),
        innings=innings,
        over__gte=from_over or 1,
        over__lte=to_over or 20,
    )
    if batter:
        query = query.filter(batter_id__in=[p.id for p in find_players(state, batter)])
    if bowler:
        query = query.filter(bowler_id__in=[p.id for p in find_players(state, bowler)])
    balls = await query.order_by("seq")
    if not balls:
        raise ToolError("No balls like that have been bowled")

    return {
        "innings": innings,
        "total": {  # counted here, because the AI miscounts long lists
            "balls": len(balls),
            "runs": sum(ball.runs_bat + ball.extras for ball in balls),
            "runsOffTheBat": sum(ball.runs_bat for ball in balls),
            "wickets": sum(ball.wicket_type is not None for ball in balls),
            "fours": sum(ball.runs_bat == 4 for ball in balls),
            "sixes": sum(ball.runs_bat == 6 for ball in balls),
            "dots": sum(ball.runs_bat + ball.extras == 0 for ball in balls),
        },
        "perOver": service.innings_graphs(balls)["manhattan"],
        "balls": [ball_text(state, ball) for ball in balls],
    }


def ball_text(state: MatchState, ball: models.Ball) -> str:
    """One ball in one short line: every word costs money, and there can be 130 of them."""
    names = [state.players[i].name for i in (ball.bowler_id, ball.batter_id)]
    parts = [f"over {ball.over} ball {ball.ball}: {names[0]} to {names[1]}", event_name(ball)]
    if ball.player_out_id and ball.player_out_id != ball.batter_id:
        parts.append(f"{state.players[ball.player_out_id].name} is out")
    parts += [SHOTS.get(ball.shot), REGIONS.get(ball.zone)]
    return ", ".join(part for part in parts if part)


async def calculate(results: list[dict], operation: str, a: float, b: float) -> dict:
    """One sum, with numbers the AI got from other tools."""
    # Otherwise it could make up 500, add 0, and get a 500 that passes the number check
    known = numbers_in(json.dumps(results)) | HELPERS
    if not {round(abs(a), 2), round(abs(b), 2)} <= known:
        raise ToolError("Use only numbers from earlier tool results. Look them up first")
    if operation == "divide" and b == 0:
        raise ToolError("You can't divide by zero")
    answers = {
        "add": lambda: a + b,
        "subtract": lambda: a - b,
        "multiply": lambda: a * b,
        "divide": lambda: a / b,
    }
    return {"operation": operation, "a": a, "b": b, "result": round(answers[operation](), 2)}


FUNCTIONS = {
    "get_current_match": get_current_match,
    "get_past_match": get_past_match,
    "get_season": get_season,
    "get_player": get_player,
    "get_balls": get_balls,
}


async def run_tool(state: MatchState, results: list[dict], name: str, arguments: str) -> dict:
    """Do what the AI asked for. A mistake of the AI becomes {"error": ...}, never a crash."""
    try:
        options = json.loads(arguments)
        if name == "calculate":
            return await calculate(results, **options)
        return await FUNCTIONS[name](state, **options)
    except ToolError as error:
        return {"error": str(error)}
    except (ValueError, TypeError, KeyError) as error:
        log.warning("Bad tool call", extra={"tool": name, "why": repr(error)})
        return {"error": "Wrong tool name or arguments"}
