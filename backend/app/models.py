"""Every database table. PRD 7.3.

Balls are the truth: every other cricket table can be rebuilt from them.
Nothing is ever deleted, so foreign keys use RESTRICT, not the default CASCADE.
"""

from tortoise import fields
from tortoise.models import Model


def link(model: str, **options):
    """A foreign key with our defaults. The column is called <name>_id."""
    return fields.ForeignKeyField(
        f"models.{model}", related_name=False, on_delete=fields.RESTRICT, **options
    )


# ---------- Teams and matches ----------


class Team(Model):
    id = fields.SmallIntField(primary_key=True)
    name = fields.CharField(max_length=60, unique=True)
    short_name = fields.CharField(max_length=4)

    class Meta:
        table = "teams"


class Player(Model):
    id = fields.SmallIntField(primary_key=True)
    team = link("Team")
    name = fields.CharField(max_length=60)
    role = fields.CharField(max_length=12)  # batter, bowler, allrounder, keeper
    batting_order = fields.SmallIntField()  # 1 to 11
    bat_hand = fields.CharField(max_length=5)  # right, left
    bowl_style = fields.CharField(max_length=20, null=True)
    bat_skill = fields.SmallIntField()  # 0 to 100
    bowl_skill = fields.SmallIntField()
    quirk = fields.CharField(max_length=160)

    class Meta:
        table = "players"


class Match(Model):
    """One row, "demo". It never ends; each T20 inside it is a Loop."""

    id = fields.CharField(primary_key=True, max_length=32)
    name = fields.CharField(max_length=80)
    # A plain number, not a foreign key: loops already points here, and Tortoise
    # can't create two tables that point at each other
    current_loop_id = fields.IntField(null=True)
    last_seq = fields.IntField(default=0)  # 0 before the first ball
    next_innings = fields.SmallIntField(null=True)  # the over open for predictions
    next_over = fields.SmallIntField(null=True)

    class Meta:
        table = "matches"


class Loop(Model):
    """One complete T20."""

    id = fields.IntField(primary_key=True)
    match = link("Match")
    loop_no = fields.IntField()
    season_no = fields.IntField()
    match_in_season = fields.IntField()  # 1 to 6, from Fixture.match_no
    team_a = link("Team")
    team_b = link("Team")
    batting_first = link("Team")
    rng_seed = fields.BigIntField()
    first_seq = fields.IntField(null=True)
    last_seq = fields.IntField(null=True)  # set when finished
    status = fields.CharField(max_length=10, default="live")  # live, finished
    winner = link("Team", null=True)  # null for a tie
    result_text = fields.CharField(max_length=120, null=True)
    scorecard = fields.JSONField(null=True)  # saved once, at the end
    preview = fields.JSONField(null=True)  # by the AI, at the start: ai/preview.py
    started_at = fields.DatetimeField(auto_now_add=True)
    ended_at = fields.DatetimeField(null=True)

    class Meta:
        table = "loops"
        unique_together = (("match", "loop_no"),)


# ---------- Balls ----------


class Ball(Model):
    """The ordered log. Same fields as engine.types.Ball, plus the time."""

    id = fields.BigIntField(primary_key=True)
    match = link("Match")
    seq = fields.IntField()
    loop = link("Loop")
    innings = fields.SmallIntField()
    over = fields.SmallIntField()  # 1 to 20
    ball = fields.SmallIntField()  # 1 to 6; a wide repeats the number
    batter = link("Player")
    non_striker = link("Player")
    bowler = link("Player")
    runs_bat = fields.SmallIntField()
    extras = fields.SmallIntField()
    extra_type = fields.CharField(max_length=6, null=True)  # wide, noball
    wicket_type = fields.CharField(max_length=8, null=True)
    player_out = link("Player", null=True)
    fielder = link("Player", null=True)
    shot = fields.SmallIntField(null=True)  # 1 to 8
    zone = fields.SmallIntField(null=True)  # 1 to 8
    bowled_at = fields.DatetimeField()  # set by ingest

    class Meta:
        table = "balls"
        unique_together = (("match", "seq"),)


class Commentary(Model):
    """AI lines only. Template lines are rebuilt from the ball."""

    id = fields.BigIntField(primary_key=True)
    match = link("Match")
    seq = fields.IntField()
    text = fields.CharField(max_length=400)  # in English
    hinglish = fields.CharField(max_length=400, null=True)
    voice = fields.CharField(max_length=5)  # calm, loud
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "commentary"
        unique_together = (("match", "seq"),)


# ---------- Written by the worker ----------


class InningsStats(Model):
    id = fields.IntField(primary_key=True)
    loop = link("Loop")
    innings = fields.SmallIntField()
    batting_team = link("Team")
    runs = fields.SmallIntField(default=0)
    wickets = fields.SmallIntField(default=0)
    legal_balls = fields.SmallIntField(default=0)
    wides = fields.SmallIntField(default=0)
    noballs = fields.SmallIntField(default=0)
    target = fields.SmallIntField(null=True)
    last_seq = fields.IntField(default=0)

    class Meta:
        table = "innings_stats"
        unique_together = (("loop", "innings"),)


class PlayerMatchStats(Model):
    id = fields.IntField(primary_key=True)
    loop = link("Loop")
    player = link("Player")
    team = link("Team")
    # Batting
    batted = fields.BooleanField(default=False)
    runs = fields.SmallIntField(default=0)
    balls_faced = fields.SmallIntField(default=0)
    fours = fields.SmallIntField(default=0)
    sixes = fields.SmallIntField(default=0)
    is_out = fields.BooleanField(default=False)
    how_out = fields.TextField(default="")
    # Bowling
    legal_balls_bowled = fields.SmallIntField(default=0)
    runs_conceded = fields.SmallIntField(default=0)
    wickets = fields.SmallIntField(default=0)
    wides = fields.SmallIntField(default=0)
    noballs = fields.SmallIntField(default=0)
    dots = fields.SmallIntField(default=0)
    last_seq = fields.IntField(default=0)  # makes repeated updates harmless

    class Meta:
        table = "player_match_stats"
        unique_together = (("loop", "player"),)


class InningsSummary(Model):
    id = fields.IntField(primary_key=True)
    loop = link("Loop")
    innings = fields.SmallIntField()
    text = fields.TextField()
    highlights = fields.JSONField()
    source = fields.CharField(max_length=8)  # ai, template
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "innings_summaries"
        unique_together = (("loop", "innings"),)


class WinChance(Model):
    """The AI's estimate after one over: ai/win_chance.py."""

    id = fields.IntField(primary_key=True)
    loop = link("Loop")
    innings = fields.SmallIntField()
    over = fields.SmallIntField()
    chance = fields.SmallIntField()  # per cent, for the team that batted first
    why = fields.CharField(max_length=300)

    class Meta:
        table = "win_chances"
        unique_together = (("loop", "innings", "over"),)


class WorkerState(Model):
    """The worker's cursor: the last ball it fully processed."""

    name = fields.CharField(primary_key=True, max_length=20)  # main
    last_seq = fields.IntField(default=0)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "worker_state"


class AiDay(Model):
    """How many tokens the AI used on one day, over all processes. ai/budget.py."""

    day = fields.CharField(primary_key=True, max_length=10)  # "2026-12-28", a day in India
    tokens_in = fields.BigIntField(default=0)
    tokens_out = fields.BigIntField(default=0)
    voice_ms = fields.BigIntField(default=0)  # how long the voice has spoken

    class Meta:
        table = "ai_days"


class VoiceClip(Model):
    """A sentence the commentator has shouted, to use it again. ai/voice.py."""

    id = fields.IntField(primary_key=True)
    text = fields.CharField(max_length=200, unique=True)
    audio = fields.BinaryField()  # mp3
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "voice_clips"


# ---------- Fans ----------


class User(Model):
    """No role column: the role lives in the Firebase token."""

    id = fields.CharField(primary_key=True, max_length=128)  # Firebase uid
    email = fields.CharField(max_length=255, unique=True)
    name = fields.CharField(max_length=40)
    chat_banned_at = fields.DatetimeField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "users"


class Prediction(Model):
    id = fields.BigIntField(primary_key=True)
    user = link("User")
    loop = link("Loop")
    innings = fields.SmallIntField()
    over = fields.SmallIntField()
    bucket = fields.CharField(max_length=4)  # 0-5, 6-10, 11+
    status = fields.CharField(max_length=8, default="pending")  # pending, scored, void
    points = fields.SmallIntField(null=True)  # 10, 3, 0
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "predictions"
        unique_together = (("user", "loop", "innings", "over"),)
        indexes = (("loop_id", "innings", "over"),)


class ChatMessage(Model):
    id = fields.BigIntField(primary_key=True)
    match = link("Match")
    user = link("User")
    user_name = fields.CharField(max_length=40)  # the name used at the time
    text = fields.CharField(max_length=300)
    status = fields.CharField(max_length=8, default="visible")  # visible, deleted
    checked_by = fields.CharField(max_length=8)  # ai, wordlist
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "chat_messages"
        indexes = (("match_id", "id"),)


class PushSubscription(Model):
    """One browser that wants wicket alerts. A fan can have a phone and a laptop. PRD 19.14."""

    id = fields.BigIntField(primary_key=True)
    user = link("User")
    endpoint = fields.CharField(max_length=1000, unique=True)  # the browser's address at Google etc.
    p256dh = fields.CharField(max_length=100)  # its public key: only this browser can read it
    auth = fields.CharField(max_length=50)  # a secret we share with it
    loop_no = fields.IntField()  # the T20 it wants. When that one ends, the alerts end too
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "push_subscriptions"
        indexes = (("loop_no",),)
