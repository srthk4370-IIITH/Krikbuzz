"""The guards in auth/deps.py. One step:  uv run pytest tests/unit/test_deps.py -q -k step1

No database, no Firebase: small stand-ins below. The whole thing together is tested in
tests/contract/test_auth.py.
"""

import asyncio
import os
from types import SimpleNamespace

import pytest

# app.config needs these two. They are never used here, and never replace real ones
os.environ.setdefault("DATABASE_URL", "postgres://unused")
os.environ.setdefault("INTERNAL_KEY", "unused")

from app.auth import deps
from app.chat.moderation import Verdict
from app.errors import AppError

ROHAN = {"uid": "x7Kp", "email": "rohan@example.com", "name": "Rohan"}
ADMIN = {"uid": "a001", "email": "admin@example.com", "name": "Admin", "role": "admin"}


def run(coroutine):
    return asyncio.run(coroutine)


def refused(coroutine) -> tuple[int, str]:
    """The status and code of the AppError it raises."""
    with pytest.raises(AppError) as caught:
        run(coroutine)
    return caught.value.status, caught.value.code


class FakeUser:
    """Stands in for the users table."""

    rows: dict

    @classmethod
    async def get_or_none(cls, id):
        return cls.rows.get(id)

    @classmethod
    async def get_or_create(cls, defaults, id):
        new = id not in cls.rows
        if new:
            cls.rows[id] = SimpleNamespace(id=id, **defaults)
        return cls.rows[id], new


@pytest.fixture(autouse=True)
def stand_ins(monkeypatch):
    async def read_token(token):
        if token != "good-token":
            raise AppError(401, "NOT_LOGGED_IN", "Please log in again.")
        return ROHAN

    async def check(text):
        return Verdict(allowed="idiot" not in text, checked_by="wordlist")

    FakeUser.rows = {}
    monkeypatch.setattr(deps, "User", FakeUser)
    monkeypatch.setattr(deps.firebase, "read_token", read_token)
    monkeypatch.setattr(deps.moderation, "check", check)


# ---------- Step 1: read_claims ----------


def test_step1_guest():
    assert run(deps.read_claims(None)) is None


def test_step1_good_token():
    assert run(deps.read_claims("Bearer good-token")) == ROHAN


@pytest.mark.parametrize("header", ["Bearer made-up", "good-token", "Basic good-token", ""])
def test_step1_bad_header(header):
    assert refused(deps.read_claims(header)) == (401, "NOT_LOGGED_IN")


# ---------- Step 2: find_user ----------


def test_step2_known_user_is_not_changed():
    FakeUser.rows["x7Kp"] = row = SimpleNamespace(id="x7Kp", name="The Wall")
    assert run(deps.find_user(ROHAN)) is row
    assert row.name == "The Wall"


def test_step2_new_user_gets_a_row():
    user = run(deps.find_user(ROHAN))
    assert (user.id, user.email, user.name) == ("x7Kp", "rohan@example.com", "Rohan")
    assert FakeUser.rows == {"x7Kp": user}


@pytest.mark.parametrize("name", ["idiot", "", " ", "R", None])
def test_step2_bad_name_becomes_fan(name):
    claims = {"uid": "x7Kp", "email": "rohan@example.com"}
    if name is not None:  # None: Firebase sent no name at all
        claims["name"] = name
    user = run(deps.find_user(claims))
    assert user.name.startswith("Fan")
    assert len(user.name) == 7 and user.name[3:].isdigit()


def test_step2_long_name_is_cut():
    # The column in our table has room for 40
    assert run(deps.find_user(ROHAN | {"name": "R" * 60})).name == "R" * 40


# ---------- Step 3: optional_user ----------


def test_step3_guest():
    assert run(deps.optional_user(None)) is None


def test_step3_fan():
    assert run(deps.optional_user(ROHAN)).name == "Rohan"


# ---------- Step 4: current_user ----------


def test_step4_guest():
    assert refused(deps.current_user(None)) == (401, "NOT_LOGGED_IN")


def test_step4_fan():
    user = SimpleNamespace(id="x7Kp")
    assert run(deps.current_user(user)) is user


# ---------- Step 5: require_admin ----------


def test_step5_admin():
    user = SimpleNamespace(id="a001")
    assert run(deps.require_admin(user, ADMIN)) is user


@pytest.mark.parametrize("claims", [ROHAN, ROHAN | {"role": "fan"}])
def test_step5_fan(claims):
    assert refused(deps.require_admin(SimpleNamespace(id="x7Kp"), claims)) == (403, "ADMIN_ONLY")
