"""The chat, through the API and the WebSocket. PRD 13.2 and 16."""

import json

import pytest
from websockets.sync.client import connect

from tests.contract.conftest import sql
from tests.contract.test_auth import bearer
from tests.contract.test_basics import error_code

CHAT = "/api/matches/demo/chat"


def new_fan(api, name: str) -> dict:
    body = {"email": f"{name}@chat.example.com", "password": "secret123", "name": name}
    return bearer(api.post("/api/auth/signup", json=body).json()["token"])


@pytest.fixture
def ravi(api, request):
    """A new fan for every test, so nobody has used up their 5 messages."""
    return new_fan(api, f"Ravi{abs(hash(request.node.name)) % 10**8}")


def test_everyone_gets_the_message(api, address, game, ravi):
    with connect(f"ws://{address}/ws?matchId=demo") as socket:
        json.loads(socket.recv(timeout=5))  # the snapshot
        reply = api.post(CHAT, json={"text": " What a shot! "}, headers=ravi)
        assert reply.status_code == 201
        message = reply.json()["message"]
        assert set(message) == {"id", "user", "text", "at"}
        assert message["text"] == "What a shot!"
        while (live := json.loads(socket.recv(timeout=5)))["type"] != "chat":
            pass
    assert live == {"type": "chat"} | message
    assert api.get(CHAT).json()["messages"][0] == message  # guests may read


def test_a_guest_can_not_write(api):
    reply = api.post(CHAT, json={"text": "Hello"})
    assert (reply.status_code, error_code(reply)) == (401, "NOT_LOGGED_IN")


@pytest.mark.parametrize("body", [{}, {"text": ""}, {"text": "x" * 301}, {"text": 5}])
def test_bad_input(api, ravi, body):
    reply = api.post(CHAT, json=body, headers=ravi)
    assert (reply.status_code, error_code(reply)) == (400, "INVALID_INPUT")


def test_abuse_is_not_saved(api, ravi):
    before = sql("SELECT count(*) FROM chat_messages")
    reply = api.post(CHAT, json={"text": "you 1d10t"}, headers=ravi)
    assert (reply.status_code, error_code(reply)) == (422, "ABUSIVE_CONTENT")
    assert sql("SELECT count(*) FROM chat_messages") == before


def test_the_sixth_message_is_too_fast(api, ravi):
    for number in range(5):
        assert api.post(CHAT, json={"text": f"Six! {number}"}, headers=ravi).status_code == 201
    reply = api.post(CHAT, json={"text": "Six again!"}, headers=ravi)
    assert (reply.status_code, error_code(reply)) == (429, "TOO_FAST")
    assert 1 <= int(reply.headers["Retry-After"]) <= 10


def test_banned(api, ravi):
    user_id = api.get("/api/me", headers=ravi).json()["user"]["id"]
    sql(f"UPDATE users SET chat_banned_at = now() WHERE id = '{user_id}'")
    reply = api.post(CHAT, json={"text": "Hello"}, headers=ravi)
    assert (reply.status_code, error_code(reply)) == (403, "CHAT_BANNED")


def test_older_messages(api, ravi):
    for number in range(3):
        api.post(CHAT, json={"text": f"Page {number}"}, headers=ravi)
    everything = api.get(CHAT, params={"limit": 100}).json()
    assert everything["nextBefore"] is None

    seen, before = [], None
    while True:
        params = {"limit": 2} | ({"before": before} if before else {})
        page = api.get(CHAT, params=params).json()
        seen += page["messages"]
        before = page["nextBefore"]
        if before is None:
            break
    assert seen == everything["messages"]
    assert api.get(CHAT, params={"limit": 101}).status_code == 400
