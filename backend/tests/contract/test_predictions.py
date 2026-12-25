"""The prediction game, with the real worker. PRD 13.2 and 15."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.contract.conftest import sql
from tests.contract.test_auth import bearer
from tests.contract.test_basics import error_code

PREDICTIONS = "/api/matches/demo/predictions"
LEADERBOARD = "/api/matches/demo/leaderboard"
BUCKETS = ["0-5", "6-10", "11+"]


@pytest.fixture(scope="module")
def fans(api):
    """Three logged-in fans: their Authorization headers."""
    headers = []
    for name in ("Asha", "Ravi", "Isha"):
        body = {"email": f"{name}@fans.example.com", "password": "secret123", "name": name}
        headers.append(bearer(api.post("/api/auth/signup", json=body).json()["token"]))
    return headers


def guess(api, game, fan, bucket="6-10", overs_later=0):
    """Guess the over that is open now, or a later (or earlier) one."""
    innings, over = game.state.next_prediction
    body = {"innings": innings, "over": over + overs_later, "bucket": bucket}
    return api.post(PREDICTIONS, json=body, headers=fan)


def bowl_until_over_ends(game) -> dict:
    while True:
        ball = game.bowl()["ball"]
        inn = game.state.innings[ball["innings"] - 1]
        if inn.current_bowler is None or inn.complete:
            return ball


def test_a_guest_can_not_guess(api, game):
    game.bowl()  # so that the match is live, and an over is open
    reply = guess(api, game, {})
    assert reply.status_code == 401
    assert error_code(reply) == "NOT_LOGGED_IN"


def test_place(api, game, fans):
    game.bowl()
    innings, over = game.state.next_prediction
    reply = guess(api, game, fans[0])
    assert reply.status_code == 201
    expected = {"innings": innings, "over": over, "bucket": "6-10", "status": "pending"}
    assert reply.json() == {"prediction": expected | {"points": None}}

    again = guess(api, game, fans[0], bucket="11+")
    assert again.status_code == 409
    assert error_code(again) == "ALREADY_PREDICTED"


def test_the_crowd_after_your_own_guess(api, game, fans):
    bowl_until_over_ends(game)
    game.bowl()  # the next over has begun, so the one after it is open: no guesses yet

    def crowd(fan):
        return api.get("/api/matches/demo/predictions/crowd", headers=fan).json()["crowd"]

    assert crowd(fans[0]) is None, "Nobody sees the others before their own guess"
    for fan, bucket in zip(fans, ("6-10", "6-10", "11+"), strict=True):
        assert guess(api, game, fan, bucket).status_code == 201
    assert crowd(fans[0]) == {"0-5": 0, "6-10": 67, "11+": 33}
    assert api.get("/api/matches/demo/predictions/crowd").status_code == 401
    bowl_until_over_ends(game)
    game.bowl()  # the next test needs an open over without guesses


def test_only_the_next_over(api, game, fans):
    game.bowl()
    started = guess(api, game, fans[1], overs_later=-1)
    assert (started.status_code, error_code(started)) == (409, "OVER_LOCKED")
    later = guess(api, game, fans[1], overs_later=1)
    assert (later.status_code, error_code(later)) == (409, "OVER_NOT_OPEN")


@pytest.mark.parametrize("wrong", [{"bucket": "7"}, {"over": 21}, {"over": 0}, {"innings": 3}])
def test_bad_input(api, game, fans, wrong):
    body = {"innings": 1, "over": 5, "bucket": "0-5"} | wrong
    reply = api.post(PREDICTIONS, json=body, headers=fans[0])
    assert (reply.status_code, error_code(reply)) == (400, "INVALID_INPUT")


def test_eight_clicks_at_once_make_one_guess(api, game, fans):
    game.bowl()
    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(lambda _: guess(api, game, fans[2]), range(8)))
    assert sorted(reply.status_code for reply in replies) == [201] + [409] * 7


def test_points_and_leaderboard(api, game, worker, fans):
    # Finish this over, so that the next one is open and nobody has guessed it
    bowl_until_over_ends(game)
    game.bowl()
    innings, over = game.state.next_prediction
    for fan, bucket in zip(fans, BUCKETS, strict=True):
        assert guess(api, game, fan, bucket).status_code == 201

    while bowl_until_over_ends(game)["over"] != over:
        pass
    worker()

    runs = game.state.innings[innings - 1].over_runs[over]
    right = 0 if runs <= 5 else 1 if runs <= 10 else 2
    for number, fan in enumerate(fans):
        mine = api.get(f"{PREDICTIONS}/me", headers=fan).json()["predictions"]
        this = next(row for row in mine if (row["innings"], row["over"]) == (innings, over))
        assert this["status"] == "scored"
        assert this["points"] == [10, 3, 0][abs(number - right)]

    board = api.get(LEADERBOARD, headers=fans[0]).json()
    assert set(board) == {"loopNo", "leaderboard", "me", "lastWinner"}
    assert [row["rank"] for row in board["leaderboard"]] == [1, 2, 3]
    points = [row["points"] for row in board["leaderboard"]]
    assert points == sorted(points, reverse=True)
    asha = next(row for row in board["leaderboard"] if row["name"] == "Asha")
    assert board["me"] == {"rank": asha["rank"], "points": asha["points"]}
    assert api.get(LEADERBOARD).json()["me"] is None  # a guest


def test_end_of_the_match(api, game, worker, fans):
    winner = None
    while not game.state.finished:
        # One fan guesses every over, so there is a guess for an over that is never bowled,
        # if an innings ends early
        if game.state.next_prediction:
            guess(api, game, fans[0])
        game.bowl()
    worker()

    loop = sql("SELECT * FROM loops WHERE loop_no = 1")[0]
    assert loop["status"] == "finished"
    assert loop["result_text"] == game.state.result
    assert loop["last_seq"] == game.state.last_seq
    assert loop["ended_at"] is not None
    assert (loop["winner_id"] is None) == (loop["result_text"] == "Match tied")
    if loop["winner_id"]:
        assert loop["result_text"].startswith(game.state.teams[loop["winner_id"]])
    assert game.state.result in loop["scorecard"]

    # Nobody waits forever, and "void" is exactly the overs that were never bowled
    for row in sql("SELECT * FROM predictions"):
        bowled = row["over"] in game.state.innings[row["innings"] - 1].over_runs
        assert row["status"] == ("scored" if bowled else "void")

    winner = api.get(LEADERBOARD).json()["leaderboard"][0]
    game.next_loop()
    game.bowl()
    board = api.get(LEADERBOARD).json()
    assert board["loopNo"] == 2
    assert board["leaderboard"] == []
    assert board["lastWinner"] == {"name": winner["name"], "points": winner["points"]}
