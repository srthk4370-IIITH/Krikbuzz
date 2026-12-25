"""Who will win: app/ai/win_chance.py.

uv run pytest tests/unit/test_win_chance.py -q -k step1
"""

import asyncio
import json
from random import Random
from types import SimpleNamespace

import pytest

from app.ai import win_chance as win
from app.engine.bowl import bowl
from app.engine.rules import apply_ball, start_innings
from tests.unit.test_commentary import load_state

FACTS = {"usualChance": 60, "score": "104/3", "overs": "12.0", "batting": "Terrace Tigers"}


def reply(chance, why="They have 104/3 on the board.") -> str:
    return json.dumps({"chance": chance, "why": why})


def test_step1_a_good_reply():
    assert win.accept(reply(64), FACTS) == (64, "They have 104/3 on the board.")
    assert win.accept(reply(63.6, " Two  spaces. "), FACTS | {"x": 2}) == (64, "Two spaces.")


@pytest.mark.parametrize(
    ("usual", "said", "chance"),
    [(60, 97, 70), (60, 3, 50), (60, 70, 70), (3, 0, 1), (98, 100, 99), (0, 0, 1)],
)
def test_step1_it_stays_near_our_number(usual, said, chance):
    assert win.accept(reply(said), FACTS | {"usualChance": usual})[0] == chance


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "I think 60",
        "[]",
        '{"chance": 60}',
        '{"why": "Fine."}',
        reply("high"),
        reply(60, ""),
        reply(60, "They need 77 more."),  # a made-up number
        reply(60, "x" * 300),
        '{"chance": 60, "why": 5}',
    ],
)
def test_step1_a_bad_reply(bad):
    assert win.accept(bad, FACTS) is None


def test_step2_saved_and_sent(monkeypatch):
    saved, sent = [], []

    async def get_or_create(**values):
        saved.append(values)

    async def tell_fans(message):
        assert saved, "Save first: a fan who opens the page now asks the table"
        sent.append(message)

    monkeypatch.setattr(win.models.WinChance, "get_or_create", get_or_create)
    monkeypatch.setattr(win, "tell_fans", tell_fans)
    asyncio.run(win.save_and_tell(9, 57, 2, 14, 31, "Wickets fell."))
    assert saved == [
        {"loop_id": 9, "innings": 2, "over": 14, "defaults": {"chance": 31, "why": "Wickets fell."}}
    ]
    assert sent == [
        {
            "type": "win_chance", "loopNo": 57, "innings": 2, "over": 14, "chance": 31,
            "why": "Wickets fell.",
        }
    ]


@pytest.fixture
def match(monkeypatch):
    """Plays a whole match through the worker's job. match.saved is what fans got."""
    match = SimpleNamespace(saved=[], asked=0, watched=False, answer=reply(50, "It is close."))

    async def save_and_tell(loop_id, loop_no, innings, over, chance, why):
        match.saved.append((innings, over, chance, why))

    async def ai_may_help(ball):
        return match.watched

    async def ask(messages, seconds, **options):
        match.asked += 1
        if isinstance(match.answer, Exception):
            raise match.answer
        return SimpleNamespace(content=match.answer)

    def run():
        async def go():
            state, rng = load_state(), Random(3)
            start_innings(state, 1, 1, 2)
            while not state.finished:
                ball = bowl(state, rng)
                apply_ball(state, ball)
                await win.start_win_chance(9, state, ball)
                await asyncio.gather(*set(win.tasks))
            return state

        return asyncio.run(go())

    monkeypatch.setattr(win, "save_and_tell", save_and_tell)
    monkeypatch.setattr(win, "ai_may_help", ai_may_help)
    monkeypatch.setattr(win.client, "ask", ask)
    match.run = run
    return match


def test_step3_without_the_ai_every_over_has_a_number(match):
    state = match.run()
    overs = [(innings, over) for innings, over, *_ in match.saved]
    assert len(overs) == len(set(overs)) >= 25
    assert match.asked == 0
    assert "after" in match.saved[0][3]
    assert match.saved[-1][2] in (0, 50, 100)
    assert match.saved[-1][3] == f"{state.result}."


def test_step3_with_the_ai(match):
    match.watched = True
    match.run()
    assert match.asked == len(match.saved) - 1, "Not for the end: we know who won"
    assert match.saved[4][3] == "It is close."


@pytest.mark.parametrize("answer", ["nonsense", TimeoutError(), ValueError("a bug")])
def test_a_bad_answer(match, answer):
    match.watched, match.answer = True, answer
    match.run()
    if isinstance(answer, ValueError):
        assert len(match.saved) == 1  # logged, and the worker goes on
    else:
        assert "after" in match.saved[4][3]


def chance(over: str, rate: float, wickets: int, monkeypatch) -> int:
    monkeypatch.setattr(win, "position", lambda state: (over, rate, wickets))
    return win.usual_chance(None)


def test_the_formulas_make_sense(monkeypatch):
    """For the team that batted first: a hard chase is good, and so are wickets in it."""
    assert len(win.FORMULAS) == 39  # after over 20 of innings 2 the match is over
    assert chance("2-15", 4, 1, monkeypatch) < 10
    assert chance("2-15", 14, 6, monkeypatch) > 90
    for over in win.FORMULAS:
        few, many = (chance(over, rate, 3, monkeypatch) for rate in (6, 10))
        assert few < many, "More runs in innings 1, or more needed in innings 2"


def test_no_steps(monkeypatch):
    """7.05 or 6.95 runs an over needed is the same match."""
    a, b = (chance("2-7", rate, 2, monkeypatch) for rate in (7.05, 6.95))
    assert abs(a - b) <= 3
