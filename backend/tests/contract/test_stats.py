"""The match page, scorecards, graphs, old results and the season. PRD 13.3."""

import pytest

from app.engine.fixtures import InningsTotal, points_table
from app.engine.scorecard import scorecard
from tests.contract.conftest import sql
from tests.contract.test_basics import error_code

MATCH = "/api/matches/demo"


@pytest.fixture(scope="module")
def old(game, worker):
    """The state of loop 1 after its end. Loop 2 has begun."""
    if game.state.loop_no == 1:
        while not game.state.finished:
            game.bowl()
        game.next_loop()
    game.bowl()
    worker()
    return game.finished[1]


def test_match(api, game, old):
    match = api.get(MATCH).json()
    assert match["latestSeq"] == game.state.last_seq
    assert len(match["batters"]) == 2
    innings, over = game.state.next_prediction
    assert match["nextPrediction"] == {"innings": innings, "over": over}
    assert match["historyFromSeq"] == 1


def test_scorecard_now_and_old(api, game, old):
    assert api.get(f"{MATCH}/scorecard").json() == scorecard(game.state)
    assert api.get(f"{MATCH}/scorecard", params={"loop": 1}).json() == scorecard(old)


@pytest.mark.parametrize("path", ["scorecard?loop=99", "graphs?loop=99"])
def test_no_such_match(api, old, path):
    reply = api.get(f"{MATCH}/{path}")
    assert (reply.status_code, error_code(reply)) == (404, "NOT_FOUND")


def test_graphs(api, old):
    data = api.get(f"{MATCH}/graphs", params={"loop": 1}).json()
    assert data["loopNo"] == 1
    for part, inn in zip(data["innings"], old.innings, strict=True):
        assert {row["over"]: row["runs"] for row in part["manhattan"]} == inn.over_runs
        assert sum(row["wickets"] for row in part["manhattan"]) == inn.wickets
        assert part["worm"][-1]["total"] == inn.runs
    only = api.get(f"{MATCH}/graphs", params={"loop": 1, "innings": 2}).json()
    assert only["innings"] == data["innings"][1:]
    assert api.get(f"{MATCH}/graphs").json()["loopNo"] == 2


def test_summary(api, old):
    """No AI in the tests, so we save one ourselves."""
    empty = api.get(f"{MATCH}/summary", params={"loop": 1})
    assert empty.json() == {"loopNo": 1, "preview": None, "summaries": []}
    sql(
        "INSERT INTO innings_summaries (loop_id, innings, text, highlights, source, created_at) "
        "SELECT id, 1, 'Rawat did it.', '[{\"kind\": \"best_over\"}]', 'ai', now() "
        "FROM loops WHERE loop_no = 1"
    )
    one = {"innings": 1, "text": "Rawat did it.", "highlights": [{"kind": "best_over"}]}
    assert api.get(f"{MATCH}/summary", params={"loop": 1}).json()["summaries"] == [one]
    assert api.get(f"{MATCH}/summary", params={"loop": 1, "innings": 2}).json()["summaries"] == []
    assert api.get(f"{MATCH}/summary", params={"loop": 99}).status_code == 404


def test_voice(api, old):
    sql("INSERT INTO voice_clips (id, text, audio, created_at) VALUES (17, 'Siiix!', 'mp3', now())")
    reply = api.get(f"{MATCH}/voice/17")
    assert (reply.content, reply.headers["content-type"]) == (b"mp3", "audio/mpeg")
    assert api.get(f"{MATCH}/voice/18").status_code == 404


def test_history(api, old):
    data = api.get(f"{MATCH}/history").json()
    assert data["nextBefore"] is None
    assert [row["loopNo"] for row in data["matches"]] == [1]  # not the live one
    assert data["matches"][0]["result"] == old.result
    assert [score["runs"] for score in data["matches"][0]["scores"]] == [
        inn.runs for inn in old.innings
    ]
    assert api.get(f"{MATCH}/history", params={"before": 1}).json()["matches"] == []


def test_season(api, game, old):
    data = api.get("/api/season").json()
    assert data["seasonNo"] == 1

    totals = [
        InningsTotal(inn.batting_team, inn.bowling_team, inn.runs, inn.wickets, inn.legal_balls)
        for inn in old.innings
    ]
    expected = points_table([tuple(totals)])
    assert [row["points"] for row in data["table"]] == [row.points for row in expected]
    assert [row["netRunRate"] for row in data["table"]] == [
        round(row.net_run_rate, 3) for row in expected
    ]
    assert [row["name"] for row in data["table"]] == [
        game.state.teams[row.team_id] for row in expected
    ]

    runs, wickets = {}, {}  # both T20s
    for inn in [*old.innings, *game.state.innings]:
        for card in inn.batters.values():
            runs[card.player_id] = runs.get(card.player_id, 0) + card.runs
        for card in inn.bowlers.values():
            wickets[card.player_id] = wickets.get(card.player_id, 0) + card.wickets
    assert [row["runs"] for row in data["topRuns"]] == sorted(runs.values(), reverse=True)[:5]
    for row in data["topRuns"]:
        assert row["runs"] == runs[row["id"]]
    for row in data["topWickets"]:
        assert row["wickets"] == wickets[row["id"]] > 0

    later = api.get("/api/season", params={"season": 2})
    assert (later.status_code, error_code(later)) == (404, "NOT_FOUND")
