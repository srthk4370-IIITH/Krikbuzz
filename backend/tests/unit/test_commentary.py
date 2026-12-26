"""The AI commentary, without the real AI. Each step of the two files has its own tests:

    uv run pytest tests/unit/test_commentary.py -q -k step1
"""

import asyncio
import json
import os
import re
from random import Random
from types import SimpleNamespace

import pytest

# app.config needs these two. They are never used here, and never replace real ones
os.environ.setdefault("DATABASE_URL", "postgres://unused")
os.environ.setdefault("INTERNAL_KEY", "unused")

from app.ai import commentary
from app.ai.number_check import numbers_in, unknown_numbers
from app.ai.templates import HINGLISH, LINES
from app.engine.bowl import bowl
from app.engine.rules import apply_ball, start_innings
from app.realtime import listener, viewers
from app.realtime.hub import Client
from app.realtime.window import Window
from scripts.play_match import load_state

FACTS = {
    "ball": {"over": "12.3", "event": "FOUR", "shot": "drive", "region": "cover"},
    "batter": {"name": "Arjun Rawat", "runs": 48, "balls": 31, "strikeRate": 154.84},
    "match": {"score": "104/3", "runRate": 8.32},
}

# ---------- Step 1: numbers_in ----------


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        ("Rawat moves to 48 off 31 balls.", {48, 31}),
        ("The score is 104/3.", {104, 3}),
        ("A run rate of 8.32", {8.32}),
        ("Four! Rawat brings up his FIFTY", {4, 50}),
        ("That is his third six", {3, 6}),
        ("A hat-trick for Menon", {3}),
        ("Rawat defends it.", set()),
        ("One for the highlights, that one.", set()),
        ("Fours and sixes everywhere", set()),
        ("He has done this often, and tenderly", set()),  # not "ten"
    ],
)
def test_step1_numbers_in(text, numbers):
    assert numbers_in(text) == numbers


# ---------- Step 2: unknown_numbers ----------


@pytest.mark.parametrize(
    ("text", "made_up"),
    [
        ("Rawat drives through cover for four, and moves to 48!", set()),
        ("104/3 now, and the rate is 8.32.", set()),
        ("Rawat hits his 7th four of the day!", {7}),
        ("Rawat reaches fifty!", {50}),
        ("Rawat defends it.", set()),
    ],
)
def test_step2_unknown_numbers(text, made_up):
    assert unknown_numbers(text, FACTS) == made_up


# ---------- Step 3: facts_for ----------


def play(event: str | None = None, balls: int = 40):
    """A real innings, then one more ball. Gives the state after it, the ball, and the 6 before."""
    state, rng, bowled = load_state(), Random(4), []
    start_innings(state, 1, 1, 2)
    for number in range(balls + 1):
        ball = bowl(state, rng, event if number == balls else None)
        apply_ball(state, ball)
        bowled.append(ball)
    return state, ball, bowled[-7:-1]


def test_step3_the_ball_and_its_players():
    state, ball, recent = play("four")
    facts = commentary.facts_for(state, ball, recent)
    inn = state.innings[0]
    batter, bowler = inn.batters[ball.batter_id], inn.bowlers[ball.bowler_id]
    assert facts["ball"]["over"] == f"{ball.over - 1}.{ball.ball}"
    assert facts["ball"]["event"] == "FOUR"
    assert facts["batter"]["name"] == state.players[ball.batter_id].name
    assert (facts["batter"]["runs"], facts["batter"]["balls"]) == (batter.runs, batter.balls)
    assert facts["batter"]["position"] == state.players[ball.batter_id].batting_order
    assert facts["bowler"]["name"] == state.players[ball.bowler_id].name
    assert facts["bowler"]["runs"] == bowler.runs


def test_step3_the_match_and_the_balls_before():
    state, ball, recent = play("six")
    facts = commentary.facts_for(state, ball, recent)
    inn = state.innings[0]
    assert facts["match"]["score"] == f"{inn.runs}/{inn.wickets}"
    assert facts["match"]["ballsLeft"] == inn.balls_left
    assert len(facts["previousBalls"]["balls"]) == 6
    assert facts["previousBalls"]["runs"] == sum(b.runs_bat + b.extras for b in recent)
    assert "target" not in facts["match"], "Innings 1 has no target"
    assert "out" not in facts, "Nobody is out"
    json.dumps(facts)  # it has to become JSON for the AI


def test_step3_a_wicket():
    state, ball, recent = play("wicket")
    facts = commentary.facts_for(state, ball, recent)
    assert facts["ball"]["event"].startswith("WICKET")
    assert facts["out"]["name"] == state.players[ball.player_out_id].name
    assert facts["out"]["howOut"] != "not out"


def test_step3_the_chase():
    state, rng = load_state(), Random(4)
    start_innings(state, 1, 1, 2)
    while len(state.innings) == 1:
        ball = bowl(state, rng)
        apply_ball(state, ball)
    # The last ball of innings 1. The newest innings is number 2 already, but it isn't this ball's
    facts = commentary.facts_for(state, ball, [])
    assert facts["match"]["innings"] == 1
    assert facts["match"]["score"] == f"{state.innings[0].runs}/{state.innings[0].wickets}"

    ball = bowl(state, rng, "one")
    apply_ball(state, ball)
    facts = commentary.facts_for(state, ball, [])
    chase = state.innings[1]
    assert facts["match"]["target"] == chase.target
    assert facts["match"]["runsNeeded"] == chase.target - chase.runs


# ---------- Step 4: messages_for ----------


def test_step4_messages_for():
    rules, facts = commentary.messages_for(FACTS, "loud", True)
    assert rules["role"] == "system"
    assert commentary.STYLES["loud"] in rules["content"]
    assert commentary.NAMES["loud"] in rules["content"]
    assert commentary.LENGTHS["loud"] in rules["content"]
    assert "{name}" not in rules["content"], "Every gap is filled"
    assert '{"english": "...", "hinglish": "..."}' in rules["content"]
    assert "hinglish" not in commentary.messages_for(FACTS, "loud", False)[0]["content"].lower()
    assert facts["role"] == "user"
    assert json.loads(facts["content"]) == FACTS


# ---------- Step 5: accept ----------


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("  Rawat drives for four!\n", "Rawat drives for four!"),
        ('"Rawat drives for four!"', "Rawat drives for four!"),
        ("Rawat drives.\n\nFour!", "Rawat drives. Four!"),
        ("Rawat hits his 7th four!", None),
        ("", None),
        (None, None),
        ("Rawat " * 67, None),
    ],
)
def test_step5_accept(text, line):
    assert commentary.accept(text, FACTS) == line


BOTH = {"english": "Rawat drives for four!", "hinglish": "Rawat ka chauka!"}


def test_both_lines():
    assert commentary.accept_both(json.dumps(BOTH), FACTS) == tuple(BOTH.values())


@pytest.mark.parametrize(
    "reply",
    [
        None,
        "Rawat drives for four!",
        "[]",
        json.dumps({"english": "Rawat drives for four!"}),
        json.dumps(BOTH | {"hinglish": ""}),
        json.dumps(BOTH | {"hinglish": "Rawat ka 7th chauka!"}),  # a made-up number
        json.dumps(BOTH | {"english": "His 7th four!"}),
        json.dumps(BOTH | {"hinglish": 5}),
    ],
)
def test_both_lines_or_none(reply):
    assert commentary.accept_both(reply, FACTS) is None


# ---------- Step 6: write_line ----------


@pytest.fixture
def world(monkeypatch):
    """Stand-ins for OpenAI, the database and the fans. Remembers what was saved and sent."""
    world = SimpleNamespace(reply=json.dumps(BOTH), saved=[], sent=[], asked=0)

    async def ask(messages, seconds, **options):
        world.asked += 1
        if isinstance(world.reply, Exception):
            raise world.reply
        return SimpleNamespace(content=world.reply)

    async def save(**values):
        world.saved.append(values)
        return None, True

    async def tell(message):
        assert world.saved, "Save it first, then tell the fans"
        world.sent.append(message)

    monkeypatch.setattr(commentary.client, "ask", ask)
    monkeypatch.setattr(commentary.models.Commentary, "get_or_create", save)
    monkeypatch.setattr(commentary, "tell_fans", tell)
    return world


def test_step6_both_lines_are_saved_and_sent(world):
    asyncio.run(commentary.write_line(812, FACTS, "loud", True))
    lines = {"text": BOTH["english"], "hinglish": BOTH["hinglish"]}
    defaults = lines | {"voice": "loud"}
    assert world.saved == [{"match_id": "demo", "seq": 812, "defaults": defaults}]
    assert world.sent == [
        {"type": "commentary", "seq": 812, "voice": "loud", "source": "ai", "hinglishSource": "ai"}
        | lines
    ]


def test_step6_only_english(world):
    world.reply = "Rawat drives for four!"
    asyncio.run(commentary.write_line(812, FACTS, "loud", False))
    assert world.saved[0]["defaults"] == {"text": world.reply, "hinglish": None, "voice": "loud"}
    # No "hinglish" in the message: the template that came with the ball has to stay
    assert world.sent == [
        {"type": "commentary", "seq": 812, "text": world.reply, "voice": "loud", "source": "ai"}
    ]


@pytest.mark.parametrize("hinglish", [True, False])
@pytest.mark.parametrize("reply", ["His 7th four!", "", TimeoutError(), ValueError("a bug")])
def test_step6_otherwise_nothing_happens(world, reply, hinglish):
    world.reply = reply
    asyncio.run(commentary.write_line(812, FACTS, "loud", hinglish))  # must not raise
    assert (world.saved, world.sent) == ([], [])


# ---------- Step 7: start_commentary ----------


@pytest.fixture
def job(monkeypatch):
    """Runs start_commentary for one ball, and gives the lines it started."""
    job = SimpleNamespace(on=True, ai=object(), newest=0, watching=1, counted=0, money=True, hinglish=0)
    state, ball, recent = play("four")

    async def get(**_):
        return SimpleNamespace(last_seq=ball.seq + job.newest)

    async def total():
        job.counted += 1
        return job.watching

    async def may_spend(share):
        assert share == commentary.budget.COMMENTARY
        return job.money

    async def balls_before(loop_id, ball):
        return recent

    def run():
        started = []

        async def write_line(seq, facts, voice, hinglish):
            started.append((seq, facts, voice, hinglish))

        async def go():
            monkeypatch.setattr(commentary.settings, "ai_commentary", job.on)
            monkeypatch.setattr(commentary.client, "ai", job.ai)
            monkeypatch.setattr(commentary, "write_line", write_line)
            await commentary.start_commentary(1, state, ball)
            assert not started, "The worker must not wait for the AI: use create_task"
            waiting = set(commentary.tasks)
            await asyncio.gather(*waiting)
            await asyncio.sleep(0)
            assert not commentary.tasks, "A finished task has to leave the set"

        asyncio.run(go())
        return started

    monkeypatch.setattr(commentary.models.Match, "get", get)
    async def hinglish():
        return job.hinglish

    monkeypatch.setattr(commentary.viewers, "total", total)
    monkeypatch.setattr(commentary.viewers, "hinglish", hinglish)
    monkeypatch.setattr(commentary.budget, "may_spend", may_spend)
    monkeypatch.setattr(commentary, "recent_balls", balls_before)
    job.run, job.ball = run, ball
    return job


def test_step7_a_line_is_started(job):
    [(seq, facts, voice, hinglish)] = job.run()
    assert (seq, voice, hinglish) == (job.ball.seq, "loud", False)
    assert facts["ball"]["event"] == "FOUR"


@pytest.mark.parametrize(
    "change", [{"on": False}, {"ai": None}, {"watching": 0}, {"newest": 3}, {"money": False}]
)
def test_step7_no_line(job, change):
    vars(job).update(change)
    assert job.run() == []


def test_step7_hinglish_only_if_a_fan_reads_it(job):
    job.hinglish = 1
    assert job.run()[0][3] is True


def test_step7_two_balls_behind_is_still_live(job):
    job.newest = 2
    assert len(job.run()) == 1


# ---------- The other files: the window and the viewer count ----------


def ball_text(seq: int) -> str:
    return json.dumps({"seq": seq, "commentary": {"text": "template", "source": "template"}})


def test_every_template_has_a_hinglish_one():
    assert HINGLISH.keys() == LINES.keys()
    for kind, lines in HINGLISH.items():
        # No name or place that the English ones don't know, or format() would fail
        known = set(re.findall(r"{\w+}", " ".join(LINES[kind]) + "{batter}{bowler}{region}"))
        assert set(re.findall(r"{\w+}", " ".join(lines))) <= known


def test_window_replaces_the_line_of_the_right_ball():
    window = Window(3)
    ai = {"text": "AI", "source": "ai", "voice": "loud"}
    window.replace_commentary(500, ai)  # nothing in it yet
    for seq in range(500, 504):  # 500 drops out: there is only room for 3
        window.add(seq, ball_text(seq))
    for seq in (502, 500, 504):  # 500 is gone, 504 isn't here yet
        window.replace_commentary(seq, ai)
    texts, _ = window.after(0)
    lines = {ball["seq"]: ball["commentary"]["text"] for ball in map(json.loads, texts)}
    assert lines == {501: "template", 502: "AI", 503: "template"}


def test_listener_puts_the_line_in_the_window_and_passes_it_on(monkeypatch):
    window, sent = Window(3), []
    window.add(812, ball_text(812))
    monkeypatch.setattr(listener.live, "window", window)
    monkeypatch.setattr(listener.hub, "broadcast", sent.append)
    line = {"text": "AI", "hinglish": "AI bhi", "hinglishSource": "ai", "source": "ai", "voice": "loud"}
    message = {"type": "commentary", "seq": 812} | line
    asyncio.run(listener.handle(message))
    assert json.loads(window.after(0)[0][0])["commentary"] == line
    assert json.loads(sent[0]) == message


def test_viewers_without_redis(monkeypatch):
    monkeypatch.setattr(viewers, "client", None)
    monkeypatch.setattr(viewers.hub, "clients", {Client(), Client(), Client(active=False)})
    assert asyncio.run(viewers.total()) == 2
    assert asyncio.run(viewers.hinglish()) == 0
