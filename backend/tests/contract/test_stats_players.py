"""The page of a player, with a real Postgres.  uv run pytest tests/contract/test_stats_players.py -q"""

from tests.contract.conftest import sql
from tests.contract.test_basics import error_code
from tests.contract.test_stats import MATCH, old  # noqa: F401 - old is a fixture


def test_step5_duels_and_numbers(api, game, old):  # noqa: F811
    states = [old, game.state]
    top = max(old.innings[0].batters.values(), key=lambda card: card.runs).player_id
    page = api.get(f"/api/players/{top}").json()
    cards = [inn.batters[top] for state in states for inn in state.innings if top in inn.batters]

    career = page["career"]["batting"]
    assert career["runs"] == sum(card.runs for card in cards)
    assert career["innings"] == len(cards)
    # The same numbers a second way: every ball he faced was against one of these bowlers
    assert sum(row["runs"] for row in page["asBatter"]) == career["runs"]
    assert sum(row["balls"] for row in page["asBatter"]) == sum(card.balls for card in cards)
    runouts = sql(
        f"SELECT count(*) FROM balls WHERE batter_id = {top} AND wicket_type = 'runout'"
    )[0][0]
    wickets = sql(
        f"SELECT count(*) FROM balls WHERE batter_id = {top} AND wicket_type IS NOT NULL"
    )[0][0]
    assert sum(row["outs"] for row in page["asBatter"]) == wickets - runouts
    assert page["lastMatches"][-1]["loopNo"] == 1

    bowler = max(old.innings[0].bowlers.values(), key=lambda card: card.wickets).player_id
    page = api.get(f"/api/players/{bowler}").json()
    assert sum(row["outs"] for row in page["asBowler"]) == page["career"]["bowling"]["wickets"]


def test_nobody(api, old):  # noqa: F811
    reply = api.get("/api/players/999")
    assert (reply.status_code, error_code(reply)) == (404, "NOT_FOUND")
    assert api.get("/api/players/x").status_code == 400


def test_graphs_have_partnerships(api, old):  # noqa: F811
    data = api.get(f"{MATCH}/graphs", params={"loop": 1}).json()
    for part, inn in zip(data["innings"], old.innings, strict=True):
        assert sum(pair["runs"] for pair in part["partnerships"]) == inn.runs
        assert {one["id"] for one in part["batters"]} == set(inn.batters)
