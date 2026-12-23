"""Decides whether a chat message or a name is allowed. PRD 16.3.

The finished file is used like this:

    verdict = await check("Great shot by Rawat!")    Verdict(allowed=True, checked_by="ai")
    verdict = await check("you 1d10t")               Verdict(allowed=False, checked_by="wordlist")

What happens inside, for "you 1d10t":

    check("you 1d10t")
      1. has_bad_word("you 1d10t")
           undo_tricks("you 1d10t")   gives "you idiot"
           is "you" in WORDS?   no
           is "idiot" in WORDS? yes, so the answer is True
      2. a bad word was found: blocked. OpenAI isn't even asked

And for "nobody would miss you if you were gone", which has no bad word in it:

    check(...)
      1. has_bad_word(...)   gives False
      2. ask_openai(...)     gives {"harassment": 0.71, "violence": 0.02, ...}
      3. too_abusive(...)    harassment may be at most 0.6, so the answer is True: blocked
"""

import asyncio
import logging
import re
import string
from dataclasses import dataclass
from pathlib import Path

import openai

from app.config import settings

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Verdict:
    """The answer of check()."""

    allowed: bool
    checked_by: str  # "ai" or "wordlist": who decided. Saved with every chat message


def load_words() -> set[str]:
    """Every word in wordlist.txt, without the empty lines and the # comments."""
    lines = Path(__file__).with_name("wordlist.txt").read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.startswith("#")}


WORDS = load_words()  # {"idiot", "ass", "gandu", ...}

# What people type instead of a letter: "@" for "a", "1" for "i"
SWAPS = str.maketrans("@013$", "aoies")

# OpenAI gives each category a score from 0 (harmless) to 1 (certainly abusive).
# Above these numbers we block. Violence is high, because "kill it" is cricket talk
LIMITS = {
    "hate": 0.4,
    "hate/threatening": 0.4,
    "harassment/threatening": 0.4,
    "sexual/minors": 0.4,
    "harassment": 0.6,
    "sexual": 0.6,
    "self-harm": 0.6,
    "violence": 0.85,
}

AI_SECONDS = 2  # a fan is waiting for their message to appear

# None without a key in .env. Then only the word list decides.
# max_retries=0: the package would try again by itself, and our 2 seconds would be gone
ai = (
    openai.AsyncOpenAI(api_key=settings.openai_api_key, max_retries=0)
    if settings.openai_api_key
    else None
)


def undo_tricks(text: str) -> str:
    """Write the text in plain letters: "You 1D10T" becomes "you idiot"."""
    text = text.lower()
    text = text.translate(SWAPS)
    # Single letters with a space, dot, dash or star between them: "i d i o t", "i.d.i.o.t".
    # The outer sub finds the whole row, the inner one removes what is between the letters
    return re.sub(r"\b\w(?:[ .\-*]\w)+\b", lambda m: re.sub(r"[ .\-*]", "", m.group()), text)


def has_bad_word(text: str) -> bool:
    """Is one of the words of this text in WORDS?"""
    # We compare whole words: "class" contains "ass", but is harmless
    text = undo_tricks(text)
    for word in text.split():
        word = word.strip(string.punctuation)
        # Rows of 3 or more of one letter, shortened to one and to two, because we don't know
        # which was meant: "idiooot" is "idiot", but "asssss" is "ass"
        one = re.sub(r"(.)\1{2,}", r"\1", word)
        two = re.sub(r"(.)\1{2,}", r"\1\1", word)

        if one in WORDS or two in WORDS:
            return True
    return False


def too_abusive(scores: dict[str, float]) -> bool:
    """Is one of the scores above its limit?"""
    for cat, lim in LIMITS.items():
        if scores.get(cat, 0) > lim:
            return True
    return False


async def ask_openai(text: str) -> dict[str, float]:
    """OpenAI's scores for this text. Raises an error if there is no answer in 2 seconds."""
    async with asyncio.timeout(AI_SECONDS):
        reply = await ai.moderations.create(model="omni-moderation-latest", input=text)
    # by_alias gives OpenAI's own names, as in LIMITS: "hate/threatening", not "hate_threatening"
    return reply.results[0].category_scores.model_dump(by_alias=True)


async def check(text: str) -> Verdict:
    """The one function other files use."""
    if has_bad_word(text):
        return Verdict(allowed=False, checked_by="wordlist")
    if ai is None:
        return Verdict(allowed=True, checked_by="wordlist")
    try:
        scores = await ask_openai(text)
    except (openai.OpenAIError, TimeoutError) as error:
        # Not the fan's fault, and the word list has checked it: the chat goes on.
        # Never log the text itself, it is private
        log.warning("Moderation without AI", extra={"why": repr(error)})
        return Verdict(allowed=True, checked_by="wordlist")
    return Verdict(allowed=not too_abusive(scores), checked_by="ai")
