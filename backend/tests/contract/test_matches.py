"""GET /api/matches and GET /api/matches/:id/balls. PRD 13.2."""

import pytest

from tests.contract.test_basics import error_code

SCORE_FIELDS = {
    "battingTeam", "runs", "wickets", "overs", "runRate", "target", "requiredRate",
}


def the_match(api) -> dict:
    reply = api.get("/api/matches")
    assert reply.status_code == 200, reply.text
    assert len(reply.json()["matches"]) == 1
    return reply.json()["matches"][0]


# ---------- /api/matches ----------


def test_matches_before_the_first_ball(before_first_ball):
    assert before_first_ball.status_code == 200, before_first_ball.text
    assert before_first_ball.json() == {
        "matches": [
            {
                "id": "demo",
                "name": "Krikbuzz Gully League",
                "status": "paused",
                "loopNo": None,
                "teams": [],
                "latestSeq": 0,
                "score": None,
            }
        ]
    }


def test_matches_shows_the_score_now(api, game):
    seq = game.bowl()["ball"]["seq"]
    match = the_match(api)
    inn = game.state.innings[-1]

    assert set(match) == {"id", "name", "status", "loopNo", "teams", "latestSeq", "score"}
    assert (match["id"], match["status"], match["loopNo"]) == ("demo", "live", 1)
    assert match["latestSeq"] == seq
    assert set(match["score"]) == SCORE_FIELDS
    assert (match["score"]["runs"], match["score"]["wickets"]) == (inn.runs, inn.wickets)


def test_matches_has_both_teams(api, game):
    teams = the_match(api)["teams"]
    assert sorted(team["short"] for team in teams) == ["CTC", "GNG"]  # loop 1 is A against B
    for team in teams:
        assert set(team) == {"short", "name"}
        assert team["name"] in game.state.teams.values()


# ---------- /api/matches/:id/balls ----------


def test_balls_after_since(api, game):
    seq = game.bowl("six")["ball"]["seq"]
    reply = api.get("/api/matches/demo/balls", params={"since": seq - 3})
    assert reply.status_code == 200, reply.text
    assert reply.headers["Content-Type"] == "application/json"

    data = reply.json()
    assert set(data) == {"balls", "latestSeq", "truncated"}
    assert [ball["seq"] for ball in data["balls"]] == [seq - 2, seq - 1, seq]  # oldest first
    assert (data["latestSeq"], data["truncated"]) == (seq, False)
    last = data["balls"][-1]
    assert (last["type"], last["runsBat"], last["events"][0]) == ("ball", 6, "six")
    assert last["commentary"]["text"]


def test_balls_without_since_gives_all(api, game):
    data = api.get("/api/matches/demo/balls").json()
    assert [ball["seq"] for ball in data["balls"]] == list(range(1, data["latestSeq"] + 1))


def test_balls_when_nothing_is_new(api, game):
    seq = game.state.last_seq
    data = api.get("/api/matches/demo/balls", params={"since": seq}).json()
    assert data == {"balls": [], "latestSeq": seq, "truncated": False}


def test_balls_of_an_unknown_match(api, game):
    reply = api.get("/api/matches/other/balls")
    assert reply.status_code == 404
    assert error_code(reply) == "MATCH_NOT_FOUND"


@pytest.mark.parametrize("since", ["abc", "-1", "1.5"])
def test_balls_with_a_bad_since(api, since):
    reply = api.get("/api/matches/demo/balls", params={"since": since})
    assert reply.status_code == 400
    assert error_code(reply) == "INVALID_INPUT"
