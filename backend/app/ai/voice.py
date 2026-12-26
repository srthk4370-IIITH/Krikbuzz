"""The commentator's voice, live: a short shout with the player's name at every big moment.

What happens when Arjun Rawat hits a six:

    start_voice         the worker calls it after every ball. A big moment, and somebody has the sound
                        on? Then:
      sentence_for        "Siiix! Rawat, what a hit!"
      find_or_make        said before? Take it from the table voice_clips. Else make it, if there is
                          money left for the voice today
      tell_fans           {"type": "voice", "seq": 812, "clip": 17}

The website plays GET /api/matches/demo/voice/17. With "clip": null it plays a recording from its own
files instead: frontend/src/lib/sound.ts.

Why the text is ours and not the AI's: writing takes the AI 2 or 3 seconds, and then the shout would
come after the next ball. And our sentences come back, so each one is paid for only once.
"""

import asyncio
import logging

import openai

from app import models
from app.ai import budget, client
from app.bus import tell_fans
from app.config import settings
from app.engine.rules import events_for
from app.engine.types import Ball, MatchState
from app.realtime import viewers

log = logging.getLogger(__name__)

AI_SECONDS = 3  # later than that, the next ball has the stage
BYTES_PER_SECOND = 16_000  # OpenAI's mp3 has 128 kbit
tasks: set[asyncio.Task] = set()  # the shouts being made right now

HOW = (
    "An Indian cricket commentator at the most dramatic moment of a T20. Indian English accent. "
    "Explosive, breathless, voice rising to a shout, stretching the key word, pure joy. Very fast."
)

# Short, and without the place on the ground: fewer different sentences, so soon most are there
SENTENCES = {
    "bowled": ["Bowled him! {name} is gone!"],
    "caught": ["Caught! {name} has to go!"],
    "lbw": ["L B W! {name} is out!"],
    "stumped": ["Stumped! {name} is gone!"],
    "runout": ["Run out! {name} is short!"],
    "hundred": ["A hundred! {name}, take a bow!"],
    "fifty": ["Fifty for {name}! Brilliant!"],
    "six": ["Siiix! {name}, what a hit!", "Siiix! {name} sends it miles!"],
    "four": ["Fouuur! Lovely from {name}!", "Fouuur! {name} finds the rope!"],
}


def sentence_for(state: MatchState, ball: Ball) -> tuple[str, str] | None:
    """(what happened, the sentence). None if nothing big happened."""
    events = events_for(state, ball)
    # A milestone is rarer than the six that made it, so it comes first
    kind = ball.wicket_type or next(
        (one for one in ("hundred", "fifty", "six", "four") if one in events), None
    )
    if kind is None:
        return None
    name = state.players[ball.player_out_id or ball.batter_id].name.split()[-1]
    # seq picks one, so a repeat of this ball says the same
    return kind, SENTENCES[kind][ball.seq % len(SENTENCES[kind])].format(name=name)


async def record(kind: str, text: str) -> bytes:
    """An mp3 of this text. Raises openai.OpenAIError if there is none."""
    reply = await client.ai.audio.speech.create(
        model=settings.openai_voice_model,
        voice="ash" if kind in ("four", "six", "fifty", "hundred") else "verse",
        instructions=HOW,
        input=text,
        response_format="mp3",
    )
    return reply.content


async def find_or_make(kind: str, text: str) -> int | None:
    """The number of the clip with this sentence. None if we don't have it and can't make it."""
    clip = await models.VoiceClip.filter(text=text).only("id").first()  # not the sound: it is big
    if clip:
        return clip.id
    if not settings.ai_commentary or client.ai is None or not await budget.may_spend_on_voice():
        return None
    async with asyncio.timeout(AI_SECONDS):
        audio = await record(kind, text)
    # OpenAI doesn't tell us the tokens here, so we count the seconds that somebody speaks
    await budget.add_voice(len(audio) / BYTES_PER_SECOND)
    clip, _ = await models.VoiceClip.get_or_create(text=text, defaults={"audio": audio})
    return clip.id


async def say(seq: int, kind: str, text: str) -> None:
    """Runs on its own, next to the worker."""
    clip = None
    try:
        clip = await find_or_make(kind, text)
    except (openai.OpenAIError, TimeoutError) as error:
        log.warning("No voice", extra={"seq": seq, "why": repr(error)})
    except Exception:
        log.exception("Voice failed", extra={"seq": seq})
    # Always, also without a clip: then the website doesn't wait, and plays a recording
    await tell_fans({"type": "voice", "seq": seq, "clip": clip})


async def start_voice(loop_id: int, state: MatchState, ball: Ball) -> None:
    """The worker's job: shout about this ball, if it is a big one and somebody listens."""
    big = sentence_for(state, ball)
    if big is None or await viewers.listening() == 0:
        return
    match = await models.Match.get(id="demo")
    if match.last_seq - ball.seq > 1:  # too late to shout
        return
    task = asyncio.create_task(say(ball.seq, *big))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
