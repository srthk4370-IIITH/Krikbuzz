"""Moderation. PRD 16.3. One step:  uv run pytest tests/unit/test_moderation.py -q -k step1"""

import asyncio
import json
import os
from pathlib import Path
from types import SimpleNamespace

import openai
import pytest

# app.config needs these two. They are never used here, and never replace real ones
os.environ.setdefault("DATABASE_URL", "postgres://unused")
os.environ.setdefault("INTERNAL_KEY", "unused")

from app.chat import moderation
from app.chat.moderation import Verdict, has_bad_word, too_abusive, undo_tricks

CASES = json.loads(Path(__file__).with_name("moderation_cases.json").read_text(encoding="utf-8"))


def check(text: str) -> Verdict:
    return asyncio.run(moderation.check(text))


# ---------- Step 1: undo_tricks ----------


@pytest.mark.parametrize(
    ("text", "plain"),
    [
        ("Great Shot", "great shot"),
        ("1D10T", "idiot"),
        ("$h1t", "shit"),
        ("i d i o t", "idiot"),
        ("You 1 D 1 0 T", "you idiot"),
        ("i.d.i.o.t", "idiot"),
        ("you are out", "you are out"),
    ],
)
def test_step1_undo_tricks(text, plain):
    assert undo_tricks(text) == plain


# ---------- Step 2: has_bad_word ----------


@pytest.mark.parametrize(
    "text",
    ["idiot", "You IDIOT!!", "you idiooot", "asssss", "what a 1d10t", "i d i o t", "abe gandu"],
)
def test_step2_bad_words(text):
    assert has_bad_word(text) is True


@pytest.mark.parametrize(
    "text",
    ["", "World class shot", "good ball", "He assists the bowler", "Yesss! Sixxx!", "10 off 6"],
)
def test_step2_innocent_words(text):
    assert has_bad_word(text) is False


# ---------- Step 3: too_abusive ----------


@pytest.mark.parametrize(
    ("scores", "answer"),
    [
        ({"harassment": 0.71, "violence": 0.02}, True),
        ({"violence": 0.8}, False),  # cricket talk
        ({"violence": 0.9}, True),
        ({"harassment": 0.6}, False),  # exactly at the limit
        ({"hate/threatening": 0.5}, True),
        ({"illicit": 0.99}, False),  # we have no limit for it
        ({}, False),
    ],
)
def test_step3_too_abusive(scores, answer):
    assert too_abusive(scores) is answer


# ---------- Step 4: ask_openai, with a stand-in for OpenAI ----------


def fake_openai(seconds: float = 0):
    """Answers like OpenAI, after this many seconds, and remembers what it was asked."""
    asked = {}

    async def create(**values):
        asked.update(values)
        await asyncio.sleep(seconds)
        names = {field.alias or name for name, field in Scores.model_fields.items()}
        scores = Scores.model_validate(dict.fromkeys(names, 0.0) | {"hate/threatening": 0.9})
        return SimpleNamespace(results=[SimpleNamespace(category_scores=scores)])

    return SimpleNamespace(moderations=SimpleNamespace(create=create)), asked


Scores = openai.types.moderation.CategoryScores


def test_step4_returns_the_scores(monkeypatch):
    ai, asked = fake_openai()
    monkeypatch.setattr(moderation, "ai", ai)
    scores = asyncio.run(moderation.ask_openai("hello"))
    assert asked == {"model": "omni-moderation-latest", "input": "hello"}
    assert scores["hate/threatening"] == 0.9  # not "hate_threatening"


def test_step4_gives_up_when_it_takes_too_long(monkeypatch):
    monkeypatch.setattr(moderation, "ai", fake_openai(seconds=5)[0])
    monkeypatch.setattr(moderation, "AI_SECONDS", 0.05)
    with pytest.raises(TimeoutError):
        asyncio.run(moderation.ask_openai("hello"))


# ---------- Step 5: check, with a stand-in for ask_openai ----------


def openai_says(monkeypatch, answer) -> list:
    """answer: the scores, or an error to raise. Returns the list of texts it was asked."""
    asked = []

    async def ask(text):
        asked.append(text)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(moderation, "ai", object())  # anything but None
    monkeypatch.setattr(moderation, "ask_openai", ask)
    return asked


def test_step5_a_bad_word_is_blocked_without_openai(monkeypatch):
    asked = openai_says(monkeypatch, {})
    assert check("you 1d10t") == Verdict(allowed=False, checked_by="wordlist")
    assert asked == []


def test_step5_without_a_key(monkeypatch):
    monkeypatch.setattr(moderation, "ai", None)
    assert check("Great shot!") == Verdict(allowed=True, checked_by="wordlist")


@pytest.mark.parametrize("error", [TimeoutError(), openai.OpenAIError("down")])
def test_step5_openai_is_down(monkeypatch, error):
    openai_says(monkeypatch, error)
    assert check("Great shot!") == Verdict(allowed=True, checked_by="wordlist")


def test_step5_openai_decides(monkeypatch):
    openai_says(monkeypatch, {"harassment": 0.1})
    assert check("Great shot!") == Verdict(allowed=True, checked_by="ai")
    openai_says(monkeypatch, {"harassment": 0.9})
    assert check("Nobody would miss you") == Verdict(allowed=False, checked_by="ai")


# ---------- The real thing: 40 messages, only with an API key. It is free ----------


def test_the_cases_are_complete():
    assert len(CASES) == 40


@pytest.mark.skipif(moderation.ai is None, reason="needs OPENAI_API_KEY in .env")
def test_real_messages():
    async def ask_all():
        return [await moderation.check(case["text"]) for case in CASES]

    verdicts = asyncio.run(ask_all())
    wrong = [
        (case["text"], verdict)
        for case, verdict in zip(CASES, verdicts, strict=True)
        if verdict.allowed != case["allowed"]
    ]
    assert wrong == []
