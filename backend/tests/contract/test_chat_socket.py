"""Sending chat messages through the WebSocket. PRD 16.5."""

import json

import pytest
from websockets.sync.client import connect

from tests.contract.conftest import sql
from tests.contract.test_chat import CHAT, new_fan


@pytest.fixture
def token(api, request):
    """The token of a new fan."""
    name = f"Isha{abs(hash(request.node.name)) % 10**8}"
    return new_fan(api, name)["Authorization"].removeprefix("Bearer ")


@pytest.fixture
def socket(address, game):
    with connect(f"ws://{address}/ws?matchId=demo") as socket:
        yield socket


def wait_for(socket, *types) -> dict:
    """The next message of one of these types. Balls and heartbeats are skipped."""
    while True:
        message = json.loads(socket.recv(timeout=5))
        if message["type"] in types:
            return message


def say(socket, token, text, ref=1) -> dict:
    socket.send(json.dumps({"type": "chat", "ref": ref, "token": token, "text": text}))
    return wait_for(socket, "chat_sent", "chat_error")


def test_a_good_message(api, address, socket, token):
    with connect(f"ws://{address}/ws?matchId=demo") as other_fan:
        wait_for(other_fan, "snapshot")
        reply = say(socket, token, " What a shot! ", ref=7)
        assert (reply["type"], reply["ref"]) == ("chat_sent", 7)
        assert reply["message"]["text"] == "What a shot!"
        assert wait_for(other_fan, "chat") == {"type": "chat"} | reply["message"]
    assert api.get(CHAT).json()["messages"][0] == reply["message"]


def test_without_a_good_token(socket):
    reply = say(socket, "made-up", "Hello")
    assert (reply["status"], reply["code"], reply["ref"]) == (401, "NOT_LOGGED_IN", 1)


def test_abuse_is_not_saved(socket, token):
    before = sql("SELECT count(*) FROM chat_messages")
    reply = say(socket, token, "you 1d10t")
    assert (reply["status"], reply["code"]) == (422, "ABUSIVE_CONTENT")
    assert sql("SELECT count(*) FROM chat_messages") == before


def test_post_and_socket_share_one_limit(api, socket, token):
    headers = {"Authorization": f"Bearer {token}"}
    for number in range(3):
        assert say(socket, token, f"Six! {number}")["type"] == "chat_sent"
    for number in range(2):
        assert api.post(CHAT, json={"text": f"Out! {number}"}, headers=headers).status_code == 201
    assert say(socket, token, "One more")["code"] == "TOO_FAST"
    assert api.post(CHAT, json={"text": "One more"}, headers=headers).status_code == 429


@pytest.mark.parametrize(
    "raw",
    ["hello", "[]", "5", "[" * 9000, '{"type": "chat"}', '{"type": "ball", "ref": 1}', "x" * 30000],
)
def test_nonsense_does_not_end_the_connection(socket, token, raw):
    socket.send(raw)
    assert wait_for(socket, "chat_error")["status"] == 400
    assert say(socket, token, "Still here")["type"] == "chat_sent"
