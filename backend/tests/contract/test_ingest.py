"""The simulator's addresses. PRD 10 and 13.4."""

from tests.contract.conftest import KEY, sql
from tests.contract.test_basics import error_code


def test_needs_the_internal_key(api, game):
    for headers in ({}, {"X-Internal-Key": "wrong"}):
        assert api.get("/internal/state", headers=headers).status_code == 401
        assert api.post("/internal/balls", json={}, headers=headers).status_code == 401
        assert api.post("/internal/loops", json={}, headers=headers).status_code == 401


def test_the_same_ball_twice_makes_one_row(game):
    body = game.next_body()
    assert game.send(body).json() == {"status": "saved"}
    assert game.send(body).json() == {"status": "duplicate"}
    seq = body["ball"]["seq"]
    assert sql(f"SELECT count(*) FROM balls WHERE seq = {seq}")[0]["count"] == 1


def test_a_skipped_ball_is_refused(game):
    body = game.bowl()
    expected = body["ball"]["seq"] + 1
    body["ball"]["seq"] += 5
    reply = game.send(body)
    assert reply.status_code == 409
    assert reply.json() == {"expected": expected}


def test_bad_input_is_400_not_422(api):
    reply = api.post("/internal/balls", json={"matchId": "demo"}, headers=KEY)
    assert reply.status_code == 400
    assert error_code(reply) == "INVALID_INPUT"


def test_asking_for_the_same_loop_twice(api, game):
    body = {"matchId": "demo", "loopNo": 1}
    first = api.post("/internal/loops", json=body, headers=KEY).json()
    assert api.post("/internal/loops", json=body, headers=KEY).json() == first
