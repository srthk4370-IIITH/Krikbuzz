"""Ask the match: the tools that read the database, and the address. PRD 17.2.

    uv run pytest tests/contract/test_tools.py -q -k step3

It plays a whole match first, so even one step takes a while.
"""

import asyncio
import json

import pytest

from app.ai import tools
from app.db import close_db, init_db
from tests.contract.test_basics import error_code
from tests.contract.test_stats import old  # noqa: F401 - match 1 is over, and match 2 is on

URL = "/api/matches/demo/ask"
FAN = {"Authorization": "Bearer google-token"}


@pytest.fixture
def tool(game, old):  # noqa: F811
    """Calls a tool as the AI would: tool("get_balls", innings=1)."""

    def call(name, /, **arguments):
        async def job():
            await init_db()
            try:
                return await tools.run_tool(game.state, [], name, json.dumps(arguments))
            finally:
                await close_db()

        result = asyncio.run(job())
        assert '"id"' not in json.dumps(result), "Use without_ids"
        return result

    return call


def test_step3_get_past_match(tool, old):  # noqa: F811
    for match in (tool("get_past_match"), tool("get_past_match", match_no=1)):
        assert (match["matchNo"], match["result"]) == (1, old.result)
        assert [i["score"]["runs"] for i in match["innings"]] == [i.runs for i in old.innings]
        assert [row["matchNo"] for row in match["recentResults"]] == [1]
    assert "get_current_match" in tool("get_past_match", match_no=2)["error"]
    assert "error" in tool("get_past_match", match_no=99)


def test_step4_get_season(tool):
    season = tool("get_season")
    assert season == tool("get_season", season_no=1)
    assert (season["seasonNo"], season["isCurrentSeason"]) == (1, True)
    assert len(season["table"]) == 3
    assert season["topRuns"]
    assert "error" in tool("get_season", season_no=2)
    assert "error" in tool("get_season", season_no=-1)


def test_step5_get_player(tool, game, old):  # noqa: F811
    # Somebody who has batted in both matches
    card = game.state.innings[0].batters[game.state.innings[0].striker]
    player = game.state.players[card.player_id]
    before = [i.batters[player.id] for i in old.innings if player.id in i.batters]
    [facts] = tool("get_player", name=player.name)["players"]
    assert facts["name"] == player.name
    assert facts["thisMatch"][0]["batting"]["runs"] == card.runs
    assert facts["seasonTotalWithThisMatch"]["runs"] == card.runs + sum(c.runs for c in before)
    numbers = [row["matchNo"] for row in facts["lastMatches"]]
    assert numbers == sorted(numbers, reverse=True), "The newest match first"
    assert numbers[0] == 2
    assert "error" in tool("get_player", name="Kohli")


def test_step6_get_balls(tool, game, old):  # noqa: F811
    inn = old.innings[0]
    balls = tool("get_balls", innings=1, match_no=1)
    assert balls["total"]["runs"] == inn.runs
    assert balls["total"]["wickets"] == inn.wickets
    assert balls["total"]["sixes"] == sum(card.sixes for card in inn.batters.values())
    assert len(balls["balls"]) == balls["total"]["balls"]

    over = tool("get_balls", innings=1, match_no=1, from_over=5, to_over=5)
    assert over["total"]["runs"] == inn.over_runs[5]
    assert [row["over"] for row in over["perOver"]] == [5]

    card = max(inn.batters.values(), key=lambda card: card.runs)
    name = old.players[card.player_id].name
    assert tool("get_balls", innings=1, match_no=1, batter=name)["total"]["runsOffTheBat"] == (
        card.runs
    )
    bowler = max(inn.bowlers.values(), key=lambda card: card.runs)
    name = old.players[bowler.player_id].name
    assert tool("get_balls", innings=1, match_no=1, bowler=name)["total"]["runs"] == bowler.runs

    now = tool("get_balls", innings=1)
    assert now["total"]["runs"] == game.state.innings[0].runs
    assert "error" in tool("get_balls", innings=2), "Not bowled yet"
    assert "error" in tool("get_balls", innings=1, match_no=99)


def test_step6_nothing_after_the_frozen_ball(tool, game):
    """The match went on while the AI was thinking. The answer is still about one moment."""
    game.bowl()
    before = tool("get_balls", innings=1)["total"]["balls"]
    game.state.last_seq -= 1
    try:
        assert tool("get_balls", innings=1)["total"]["balls"] == before - 1
    finally:
        game.state.last_seq += 1


def test_the_address(api, game):
    assert api.post(URL, json={"question": "Who leads?"}).status_code == 401
    for question in ("", "   ", "a" * 301, 7):
        reply = api.post(URL, json={"question": question}, headers=FAN)
        assert (reply.status_code, error_code(reply)) == (400, "INVALID_INPUT")
    other = api.post("/api/matches/other/ask", json={"question": "Who leads?"}, headers=FAN)
    assert other.status_code == 404
    # No OpenAI key in the tests
    reply = api.post(URL, json={"question": "Who leads?"}, headers=FAN)
    assert (reply.status_code, error_code(reply)) == (503, "AI_UNAVAILABLE")
