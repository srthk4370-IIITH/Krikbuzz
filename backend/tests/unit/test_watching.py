"""Fans who don't look at the page don't count: realtime/hub.py and realtime/routes.py.

uv run pytest tests/unit/test_watching.py -q -k step1
"""

import asyncio
import json

import pytest
from fastapi import WebSocketDisconnect

from app.realtime import routes
from app.realtime.hub import Hub

OFF = '{"type": "watching", "on": false}'
ON = '{"type": "watching", "on": true}'
CHAT = '{"type": "chat", "ref": 1}'


@pytest.mark.parametrize(
    ("text", "on"),
    [
        (ON, (True, False, False)),
        (OFF, (False, False, False)),
        ('{"type": "watching", "on": true, "hinglish": true}', (True, True, False)),
        ('{"type": "watching", "on": true, "sound": true}', (True, False, True)),
        (CHAT, None),
        ('{"type": "watching"}', None),
        ('{"type": "watching", "on": 0}', None),
        ("[]", None),
        ("hello", None),
        ("[" * 100, None),
        (OFF + " " * 100, None),
    ],
)
def test_read_watching(text, on):
    assert routes.read_watching(text) == on


def test_step1_only_active_fans_count():
    hub = Hub()
    assert hub.watching() == 0
    asha, rohan = hub.connect("snapshot", []), hub.connect("snapshot", [])
    assert hub.watching() == 2, "A new fan counts, also if they never tell us anything"
    asha.active = False
    assert hub.watching() == 1
    assert len(hub.clients) == 2, "Asha still gets every ball"
    hub.disconnect(rohan)
    assert hub.watching() == 0


def test_hinglish_and_sound_count_only_who_is_there():
    hub = Hub()
    asha, _rohan = hub.connect("snapshot", []), hub.connect("snapshot", [])
    assert (hub.hinglish(), hub.listening()) == (0, 0)
    asha.hinglish = asha.sound = True
    assert (hub.hinglish(), hub.listening()) == (1, 1)
    asha.active = False
    assert (hub.hinglish(), hub.listening()) == (0, 0)


def talk(monkeypatch, *texts) -> tuple:
    """A fan sends these texts and leaves. Gives the fan, and what reached the chat."""
    client, chat, waiting = Hub().connect("snapshot", []), [], list(texts)

    class Socket:
        async def receive_text(self):
            if not waiting:
                raise WebSocketDisconnect
            return waiting.pop(0)

    async def answer(text):
        chat.append(text)
        return {"type": "chat_sent"}

    monkeypatch.setattr(routes, "answer", answer)
    asyncio.run(routes.receive_all(Socket(), client))
    return client, chat


def test_step2_the_fan_is_remembered(monkeypatch):
    assert talk(monkeypatch, OFF)[0].active is False
    assert talk(monkeypatch, OFF, ON)[0].active is True
    assert talk(monkeypatch, ON.replace("}", ', "hinglish": true}'))[0].hinglish is True


def test_step2_it_gets_no_answer_and_chat_goes_on(monkeypatch):
    client, chat = talk(monkeypatch, CHAT, OFF, CHAT)
    assert chat == [CHAT, CHAT], "Only chat goes to answer(), and the loop must not end"
    client.queue.get_nowait()  # the snapshot
    replies = [json.loads(client.queue.get_nowait()) for _ in range(client.queue.qsize())]
    assert replies == [{"type": "chat_sent"}] * 2
