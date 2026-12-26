"""Signup, login and "who am I". PRD 13.2 and 14. Firebase is a stand-in, see fake_app.py."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.contract.conftest import sql
from tests.contract.test_basics import error_code

ROHAN = {"email": "Rohan@Example.com", "password": "secret123", "name": "  Rohan "}


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def rohan(api):
    """What signup answered for Rohan."""
    reply = api.post("/api/auth/signup", json=ROHAN | {"role": "admin"})
    assert reply.status_code == 201, reply.text
    return reply.json()


def test_signup(rohan):
    assert set(rohan) == {"token", "user"}
    user = dict(rohan["user"])
    assert user.pop("id")
    # The spaces are gone, and the "role": "admin" he sent is ignored
    assert user == {"email": "rohan@example.com", "name": "Rohan", "role": "fan"}


def test_signup_with_a_taken_email(api, rohan):
    reply = api.post("/api/auth/signup", json=ROHAN)
    assert reply.status_code == 409
    assert error_code(reply) == "EMAIL_TAKEN"


@pytest.mark.parametrize(
    "wrong",
    [{"email": "rohan"}, {"password": "12345"}, {"name": " R "}, {"name": "x" * 41}],
)
def test_signup_with_bad_input(api, wrong):
    reply = api.post("/api/auth/signup", json=ROHAN | {"email": "new@example.com"} | wrong)
    assert reply.status_code == 400
    assert error_code(reply) == "INVALID_INPUT"


def test_signup_with_an_abusive_name(api):
    body = {"email": "abuse@example.com", "password": "secret123", "name": "1d10t"}
    reply = api.post("/api/auth/signup", json=body)
    assert reply.status_code == 422
    assert error_code(reply) == "ABUSIVE_CONTENT"
    # And no account was made: the same email still works with a normal name
    assert api.post("/api/auth/signup", json=body | {"name": "Isha"}).status_code == 201


def test_login(api, rohan):
    reply = api.post("/api/auth/login", json={k: ROHAN[k] for k in ("email", "password")})
    assert reply.status_code == 200
    assert reply.json()["user"] == rohan["user"]


def test_login_does_not_say_what_was_wrong(api, rohan):
    password = api.post(
        "/api/auth/login", json={"email": "rohan@example.com", "password": "wrong"}
    )
    email = api.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": "secret123"}
    )
    assert password.status_code == email.status_code == 401
    assert error_code(password) == "WRONG_CREDENTIALS"
    assert password.json() == email.json()


def test_me(api, rohan):
    reply = api.get("/api/me", headers=bearer(rohan["token"]))
    assert reply.status_code == 200
    assert reply.json() == {"user": rohan["user"]}


@pytest.mark.parametrize("headers", [{}, bearer("made-up"), {"Authorization": "admin-token"}])
def test_me_without_a_good_token(api, headers):
    reply = api.get("/api/me", headers=headers)
    assert reply.status_code == 401
    assert error_code(reply) == "NOT_LOGGED_IN"


def test_me_as_admin(api):
    assert api.get("/api/me", headers=bearer("admin-token")).json()["user"]["role"] == "admin"


def test_google_user_gets_a_row_only_once(api):
    # The website sends several requests at the same moment, right after the login
    with ThreadPoolExecutor(8) as pool:
        replies = list(
            pool.map(lambda _: api.get("/api/me", headers=bearer("google-token")), range(8))
        )
    assert [reply.status_code for reply in replies] == [200] * 8
    assert replies[0].json()["user"]["name"] == "Meera"
    assert len(sql("SELECT id FROM users WHERE id = 'uid-google'")) == 1


def test_google_user_with_an_abusive_name(api):
    name = api.get("/api/me", headers=bearer("rude-token")).json()["user"]["name"]
    assert name.startswith("Fan") and len(name) == 7


def test_google_settings_without_firebase(api):
    """The website then hides the Google button."""
    assert api.get("/api/auth/google").json() == {"apiKey": None, "projectId": None}
