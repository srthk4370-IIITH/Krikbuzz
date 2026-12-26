"""Did the AI make up a number? PRD 17.3. Commentary, Ask and the summary all use it.

The finished file is used like this. We gave the AI these facts:

    facts = {"batter": {"runs": 48, "balls": 31}, "match": {"score": "104/3"}}

    unknown_numbers("Rawat moves to 48 off 31!", facts)      set()    all fine
    unknown_numbers("Rawat hits his 7th four!", facts)       {7, 4}   made up: we drop the line

What happens inside, for "Rawat hits his 7th four!":

    unknown_numbers(text, facts)
      1. numbers_in(text)                 {7, 4}
      2. numbers_in(the facts as text)    {48, 31, 104, 3}
      3. in the first, not in the second  {7, 4}

What it can't see: a real number given to the wrong player, or a wrong word, such as
"boundary" for a single. Say so if somebody asks.
"""

import json
import re

# READ: "one" is missing on purpose: "that one", "one for the highlights". It is hardly ever a
# number. "second" and "third" are here, because "his third six" is a claim too
WORDS = {
    "duck": 0, "twice": 2, "two": 2, "second": 2, "three": 3, "third": 3, "hat-trick": 3,
    "four": 4, "fourth": 4, "five": 5, "fifth": 5, "six": 6, "sixth": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "half-century": 50, "hundred": 100, "century": 100,
    # Hinglish. "do" (2) is missing: it is an English word too. "das" (10) is also a surname. The
    # AI is told to write numbers as digits, so these are for what slips through
    "teen": 3, "chaar": 4, "chauka": 4, "chauke": 4, "chowka": 4, "paanch": 5, "chhe": 6,
    "chhakka": 6, "chhakke": 6, "chakka": 6, "chakke": 6, "saat": 7, "aath": 8, "pachaas": 50,
    "ardhshatak": 50, "shatak": 100,
}


def numbers_in(text: str) -> set[float]:
    """Every number in a text, written as digits or as a word."""
    text = text.lower()
    digits = re.findall(r"\d+(?:\.\d+)?", text)  # "8.32" is one number, "104/3" is two
    found = {round(float(d), 2) for d in digits}
    for word, number in WORDS.items():
        if re.search(rf"\b{word}\b", text):  # \b is the edge of a word: "often" isn't "ten"
            found.add(number)
    return found


def unknown_numbers(text: str, facts: dict) -> set[float]:
    """The numbers in the AI's text that are not in the facts. Empty means: all fine."""
    return numbers_in(text) - numbers_in(json.dumps(facts))
