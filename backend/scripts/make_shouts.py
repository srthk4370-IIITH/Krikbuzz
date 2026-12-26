"""Records the commentator's shouts for fours, sixes, wickets and milestones. Run once, by hand.

From backend/, with OPENAI_API_KEY in .env (about 3 cents for all of them):
    uv run python -m scripts.make_shouts some/folder

The website plays them from frontend/public/shouts when the live voice (app/ai/voice.py) has nothing:
no money left today, or no answer in time. They were made smaller, and equally loud, with ffmpeg:
    ffmpeg -i in.mp3 -af loudnorm=I=-16:TP=-1.5 -ac 1 -b:a 64k out.mp3

No names in here: the same shout has to fit every player.
"""

import asyncio
import sys
from pathlib import Path

from app.ai import voice

SHOUTS = {
    "four": [
        "Fouuur! Races away to the rope!",
        "Cracked away! That is four, all the way!",
        "Beautifully timed! Nobody is stopping that! Four!",
        "Boom! One bounce, over the rope! Four more!",
        "Oh, that is glorious! Four runs!",
        "Finds the gap, and it's gone! Fouuur!",
    ],
    "six": [
        "Up, up, and away! That is massive! Siiix! Oh, what a hit!",
        "He's gone big! He's gone huge! Siiix!",
        "Into the night sky! That is out of here! Six!",
        "Oh my word! That has been smashed! Siiix!",
        "High! Handsome! And into the crowd! Six runs!",
        "Clean as a whistle! All the way! Siiix!",
    ],
    "bowled": [
        "Bowled him! The stumps are shattered!",
        "Through the gate! Bowled! Oh, what a ball!",
    ],
    "caught": [
        "In the air! Taken! He's got him! Out!",
        "Up it goes, and it's caught! What a moment!",
        "Straight into the hands! Gone! That's a big wicket!",
    ],
    "lbw": [
        "Huge appeal! Given! L B W! He has to go!",
        "Trapped in front! Up goes the finger! Out!",
    ],
    "runout": [
        "Direct hit! He's short! Run out! Oh, drama!",
        "Chaos in the middle! Run out! He is gone!",
    ],
    "stumped": ["Off come the bails! Stumped! Lightning quick!"],
    "fifty": [
        "And that is fifty! What an innings this is!",
        "Fifty up! Take a bow! Brilliant batting!",
    ],
    "hundred": ["A hundred! A magnificent century! On your feet, everybody!"],
}


async def save(file: Path, kind: str, text: str) -> None:
    file.write_bytes(await voice.record(kind, text))


async def main() -> None:
    folder = Path(sys.argv[1])
    await asyncio.gather(
        *(
            save(folder / f"{kind}-{number}.mp3", kind, text)
            for kind, texts in SHOUTS.items()
            for number, text in enumerate(texts, 1)
        )
    )


asyncio.run(main())
