"""The WebSocket. PRD 11.3 and 11.5."""

import json
import time

import pytest
from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect


def read(socket) -> dict:
    return json.loads(socket.recv(timeout=5))


def test_a_new_fan_gets_the_score_then_live_balls(address, game):
    with connect(f"ws://{address}/ws?matchId=demo") as socket:
        snapshot = read(socket)
        assert (snapshot["type"], snapshot["missed"]) == ("snapshot", 0)
        assert snapshot["latestSeq"] == game.state.last_seq

        seq = game.bowl("four")["ball"]["seq"]
        ball = read(socket)
        assert (ball["type"], ball["seq"], ball["runsBat"]) == ("ball", seq, 4)


def test_a_returning_fan_gets_every_missed_ball_in_order(address, game):
    since = game.state.last_seq
    for _ in range(3):
        game.bowl()
    with connect(f"ws://{address}/ws?matchId=demo&since={since}") as socket:
        assert read(socket)["missed"] == 3
        game.bowl()  # a live one, after the missed ones
        assert [read(socket)["seq"] for _ in range(4)] == list(range(since + 1, since + 5))


@pytest.mark.parametrize("query", ["", "matchId=other", "matchId=demo&since=abc"])
def test_a_bad_address_is_refused(address, game, query):
    with pytest.raises(InvalidStatus), connect(f"ws://{address}/ws?{query}"):
        pass


def test_a_fan_who_looks_away_is_not_counted(address, api, game):
    def viewers() -> int:
        return api.get("/api/matches/demo").json()["viewers"]

    with connect(f"ws://{address}/ws?matchId=demo") as socket:
        assert read(socket)["type"] == "snapshot"
        before = viewers()
        for on, count in ((False, before - 1), (True, before)):
            socket.send(json.dumps({"type": "watching", "on": on}))
            for _ in range(50):
                if viewers() == count:
                    break
                time.sleep(0.05)
            assert viewers() == count
        game.bowl()  # and they still get every ball
        assert read(socket)["type"] == "ball"
