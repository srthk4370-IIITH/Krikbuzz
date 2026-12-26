"""The commentator's voice, without the real AI: app/ai/voice.py."""

import asyncio
from types import SimpleNamespace

import pytest

from app.ai import voice
from tests.unit.test_commentary import play


@pytest.fixture
def world(monkeypatch):
    """Stand-ins for the table, OpenAI, the money and the fans."""
    world = SimpleNamespace(clips={}, made=[], sent=[], seconds=[], money=True, listening=1, behind=0)

    class Clips:
        @staticmethod
        def filter(text):
            found = SimpleNamespace(id=world.clips[text]) if text in world.clips else None

            async def first():
                return found

            return SimpleNamespace(only=lambda _: SimpleNamespace(first=first))

        @staticmethod
        async def get_or_create(text, defaults):
            world.clips[text] = len(world.clips) + 1
            return SimpleNamespace(id=world.clips[text]), True

    async def record(kind, text):
        world.made.append(text)
        if world.money == "error":
            raise TimeoutError
        return b"x" * 48_000  # 3 seconds

    async def give(value):
        return value

    async def add_voice(seconds):
        world.seconds.append(seconds)

    async def tell(message):
        world.sent.append(message)

    monkeypatch.setattr(voice.models, "VoiceClip", Clips)
    monkeypatch.setattr(voice, "record", record)
    monkeypatch.setattr(voice, "tell_fans", tell)
    monkeypatch.setattr(voice.budget, "may_spend_on_voice", lambda: give(bool(world.money)))
    monkeypatch.setattr(voice.budget, "add_voice", add_voice)
    monkeypatch.setattr(voice.viewers, "listening", lambda: give(world.listening))
    monkeypatch.setattr(voice.settings, "ai_commentary", True)
    monkeypatch.setattr(voice.client, "ai", object())

    def shout(event):
        state, ball, _ = play(event)
        last = SimpleNamespace(last_seq=ball.seq + world.behind)
        monkeypatch.setattr(voice.models.Match, "get", lambda **_: give(last))

        async def go():
            await voice.start_voice(1, state, ball)
            await asyncio.gather(*voice.tasks)

        asyncio.run(go())
        return state, ball

    world.shout = shout
    return world


def test_a_new_sentence_is_made_once(world):
    state, ball = world.shout("six")
    name = state.players[ball.batter_id].name.split()[-1]
    assert len(world.made) == 1 and name in world.made[0]
    assert world.seconds == [3.0]
    assert world.sent == [{"type": "voice", "seq": ball.seq, "clip": 1}]
    world.shout("six")  # the same ball again: the sentence is there
    assert len(world.made) == 1
    assert world.sent[1] == world.sent[0]


@pytest.mark.parametrize("money", [False, "error"])
def test_without_a_clip_the_website_hears_it_at_once(world, money):
    world.money = money
    _, ball = world.shout("four")
    assert world.sent == [{"type": "voice", "seq": ball.seq, "clip": None}]


@pytest.mark.parametrize("change", [{"listening": 0}, {"behind": 2}])
def test_silence(world, change):
    vars(world).update(change)
    world.shout("six")
    assert (world.made, world.sent) == ([], [])


def test_a_wicket_names_who_is_out():
    state, ball, _ = play("wicket")
    kind, text = voice.sentence_for(state, ball)
    assert kind == ball.wicket_type
    assert state.players[ball.player_out_id].name.split()[-1] in text


def test_sentences_are_short():
    for lines in voice.SENTENCES.values():
        assert all(len(line) <= 40 for line in lines)
